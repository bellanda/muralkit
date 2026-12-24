//! Python bindings over the `takumi` layout and raster engine.
//!
//! The Python side builds HTML/CSS and hands over photos as raw pixels; parsing, layout and drawing
//! run here with the GIL released, so one process renders murals on many threads. The JPEG is made
//! in Python by OpenCV: libjpeg-turbo took 12 ms where the engine's own encoder took 37 ms
//! (1080x2508, 4:4:4, measured 2026-12-24).

mod timings;

use std::collections::HashMap;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;
use std::sync::Arc;

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyRuntimeError;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use takumi::{
    from_html, measure,
    prelude::{
        Bitmap, Cache, CacheOptions, FontOverride, FontResource, Fonts, FromHtmlOptions, ImageSource, RenderOptions,
        Viewport,
    },
    render,
    uncovered_characters,
    // The stable API only takes raw pixels inside a node, not in the shared `images` map.
    // The crate version is pinned with `=`, so this path cannot move under us.
    unstable::base::resources::image_buffer::ImageBuffer,
};

use crate::timings::RenderTimings;
use crate::timings::elapsed_ms;

/// A photo already decoded, cropped and resized: opaque or straight-alpha RGBA.
///
/// Cloning shares the pixels, so the caller keeps one `Pixels` per photo across renders.
#[pyclass(frozen, module = "muralkit._native")]
struct Pixels
{
    source: ImageSource,
    #[pyo3(get)]
    width: u32,
    #[pyo3(get)]
    height: u32,
}

#[pymethods]
impl Pixels
{
    #[new]
    #[pyo3(signature = (rgba, width, height, *, opaque = true))]
    fn new(py: Python<'_>, rgba: PyBuffer<u8>, width: u32, height: u32, opaque: bool) -> PyResult<Self>
    {
        let received = rgba.len_bytes();
        let data = rgba.to_vec(py)?;
        let image = py
            .detach(|| match opaque
            {
                true => ImageBuffer::from_premultiplied_rgba(data, width, height),
                false => ImageBuffer::from_rgba_bytes(data, width, height),
            })
            .ok_or_else(|| {
                PyValueError::new_err(format!(
                    "invalid pixels: received {received} bytes, expected {width}x{height}x4"
                ))
            })?;
        Ok(Self {
            source: ImageSource::from(image),
            width,
            height,
        })
    }
}

/// The drawn mural and what each stage of it cost.
#[pyclass(frozen, module = "muralkit._native")]
struct RenderedImage
{
    bitmap: Bitmap,
    #[pyo3(get)]
    timings: RenderTimings,
}

#[pymethods]
impl RenderedImage
{
    /// RGBA rows, top to bottom, with premultiplied alpha.
    #[getter]
    fn rgba<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes>
    {
        PyBytes::new(py, self.bitmap.as_raw())
    }

    #[getter]
    fn width(&self) -> u32
    {
        self.bitmap.width()
    }

    #[getter]
    fn height(&self) -> u32
    {
        self.bitmap.height()
    }
}

/// Holds the registered fonts and the glyph cache. Build one per process and share it.
#[pyclass(frozen, module = "muralkit._native")]
struct Renderer
{
    fonts: Fonts,
    cache: Cache,
}

#[pymethods]
impl Renderer
{
    /// `fonts` pairs a family name with a font file (TTF, OTF or WOFF2).
    #[new]
    fn new(fonts: Vec<(String, Vec<u8>)>, cache_max_bytes: u64) -> PyResult<Self>
    {
        let mut registry = Fonts::default();
        for (family, file) in fonts
        {
            let font = FontResource::new(file).override_info(FontOverride {
                family_name: Some(Arc::from(family.as_str())),
                ..FontOverride::default()
            });
            registry
                .register(font)
                .map_err(|error| PyValueError::new_err(format!("font {family:?}: {error}")))?;
        }
        Ok(Self {
            fonts: registry,
            cache: CacheOptions::builder().max_bytes(cache_max_bytes).build(),
        })
    }

    /// Lay out `html` and draw it. `height=None` grows the canvas to fit the content.
    #[pyo3(signature = (html, css, images, *, width, height, scale))]
    #[allow(clippy::too_many_arguments)]
    fn render(
        &self,
        py: Python<'_>,
        html: &str,
        css: &str,
        images: HashMap<String, PyRef<'_, Pixels>>,
        width: u32,
        height: Option<u32>,
        scale: f32,
    ) -> PyResult<RenderedImage>
    {
        let images = shared_sources(&images);
        let viewport = Viewport::new((width, height)).with_device_pixel_ratio(scale);
        run_detached(py, || self.draw(html, css, images, viewport))
    }

    /// Height in pixels that `html` takes at `width`: layout only, nothing is drawn or allocated.
    #[pyo3(signature = (html, css, images, *, width))]
    fn measure_height(
        &self,
        py: Python<'_>,
        html: &str,
        css: &str,
        images: HashMap<String, PyRef<'_, Pixels>>,
        width: u32,
    ) -> PyResult<f32>
    {
        let images = shared_sources(&images);
        run_detached(py, || {
            let options = self.options(html, css, images, Viewport::new((width, None)))?;
            measure(options)
                .map(|root| root.height)
                .map_err(|error| format!("layout failed: {error}"))
        })
    }

    /// Characters no registered font draws: they would show up as empty boxes on the mural.
    fn missing_characters(&self, py: Python<'_>, html: &str, css: &str, width: u32) -> PyResult<Vec<char>>
    {
        run_detached(py, || {
            let options = self.options(html, css, HashMap::new(), Viewport::new((width, None)))?;
            uncovered_characters(options).map_err(|error| format!("layout failed: {error}"))
        })
    }
}

impl Renderer
{
    fn options(
        &self,
        html: &str,
        css: &str,
        images: HashMap<Arc<str>, ImageSource>,
        viewport: Viewport,
    ) -> Result<RenderOptions<'_>, String>
    {
        let node = from_html(html, FromHtmlOptions::default()).map_err(|error| format!("invalid html: {error}"))?;
        Ok(RenderOptions::builder()
            .viewport(viewport)
            .fonts(&self.fonts)
            .node(node)
            .images(images)
            .stylesheet(self.cache.parse_stylesheet(vec![css.to_owned()]))
            .cache(self.cache.clone())
            .build())
    }

    fn draw(
        &self,
        html: &str,
        css: &str,
        images: HashMap<Arc<str>, ImageSource>,
        viewport: Viewport,
    ) -> Result<RenderedImage, String>
    {
        let (options, parse_ms) = elapsed_ms(|| self.options(html, css, images, viewport));
        let options = options?;
        let (bitmap, draw_ms) = elapsed_ms(|| render(options));
        let bitmap = bitmap.map_err(|error| format!("render failed: {error}"))?;
        Ok(RenderedImage {
            bitmap,
            timings: RenderTimings { parse_ms, draw_ms },
        })
    }
}

/// Run engine work without the GIL. A panic becomes a `RuntimeError`: PyO3's own `PanicException`
/// is not an `Exception`, so it would escape the handlers of the app that asked for the mural.
fn run_detached<T: Send>(py: Python<'_>, work: impl FnOnce() -> Result<T, String> + Send) -> PyResult<T>
{
    py.detach(|| catch_unwind(AssertUnwindSafe(work)).unwrap_or_else(|_| Err("engine panicked".to_owned())))
        .map_err(PyRuntimeError::new_err)
}

fn shared_sources(images: &HashMap<String, PyRef<'_, Pixels>>) -> HashMap<Arc<str>, ImageSource>
{
    images
        .iter()
        .map(|(name, pixels)| (Arc::from(name.as_str()), pixels.source.clone()))
        .collect()
}

#[pymodule]
fn _native(module: &Bound<'_, PyModule>) -> PyResult<()>
{
    module.add_class::<Pixels>()?;
    module.add_class::<RenderedImage>()?;
    module.add_class::<RenderTimings>()?;
    module.add_class::<Renderer>()
}
