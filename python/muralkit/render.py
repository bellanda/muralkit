"""Document + canvas + theme -> JPEG ready for the Meta upload."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from math import ceil
from time import perf_counter
from typing import Final

import cv2
import numpy as np

from muralkit._native import Pixels, RenderedImage
from muralkit.canvas import MAX_FILE_BYTES, MAX_SIDE_PX, Canvas
from muralkit.document import Document, PhotoSlot, SlotFit
from muralkit.engine import base_css, shared_renderer, transparent_pixel
from muralkit.photos import UnreadablePhotoError, encode_jpeg, fit_logo, fit_photo
from muralkit.theme import LIGHT, Theme

# Tried in order when a dense HD mural passes the 5 MB limit.
JPEG_QUALITIES: Final = (86, 76, 64, 50)
MILLIS_PER_SECOND: Final = 1000
NO_BREAK_SPACE: Final = "\u00a0"
# Pairs that a line break must not separate: a line never starts with a separator, nor ends in "R$".
GLUED_PAIRS: Final = (
    (" ·", f"{NO_BREAK_SPACE}·"),
    (" —", f"{NO_BREAK_SPACE}—"),
    (" –", f"{NO_BREAK_SPACE}–"),
    ("R$ ", f"R${NO_BREAK_SPACE}"),
)


class MuralTooLargeError(ValueError):
    """The content passes a limit of the Meta APIs or does not fit the format: split it."""


@dataclass(frozen=True)
class MuralTimings:
    """Wall-clock milliseconds of each stage."""

    layout_ms: float
    photos_ms: float
    parse_ms: float
    draw_ms: float
    encode_ms: float

    @property
    def total_ms(self) -> float:
        return self.layout_ms + self.photos_ms + self.parse_ms + self.draw_ms + self.encode_ms


@dataclass(frozen=True)
class Mural:
    """`unreadable_slots` are the pictures that could not be decoded and show the placeholder;
    each carries the very `photo` bytes it was given, so the app can tell which one to fix."""

    data: bytes
    width: int
    height: int
    timings: MuralTimings
    unreadable_slots: tuple[PhotoSlot, ...] = ()


def glue_pairs(html: str) -> str:
    """Done here, not while the document is written, so that `Document.html` keeps the text as the
    app gave it and an app can assert on it."""
    for loose, glued in GLUED_PAIRS:
        html = html.replace(loose, glued)
    return html


def slot_pixels(slot: PhotoSlot, scale: float) -> Pixels | None:
    """`None` when the file is unreadable: one bad photo must not cost the customer the answer."""
    width, height = round(slot.width * scale), round(slot.height * scale)
    try:
        if slot.fit is SlotFit.LOGO:
            return fit_logo(slot.photo, width, height)
        return fit_photo(slot.photo, width, height, slot.focus)
    except UnreadablePhotoError:
        return None


def prepare_slots(slots: tuple[PhotoSlot, ...], scale: float, workers: int) -> list[Pixels | None]:
    scales = [scale] * len(slots)
    if workers <= 1:
        return list(map(slot_pixels, slots, scales))
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(slot_pixels, slots, scales))


def draw_document(
    document: Document, canvas: Canvas, theme: Theme, pixels: dict[str, Pixels]
) -> RenderedImage:
    return shared_renderer().render(
        document.html,
        theme.css_variables() + base_css(),
        pixels,
        width=round(canvas.width * canvas.scale),
        height=None if canvas.height is None else round(canvas.height * canvas.scale),
        scale=canvas.scale,
    )


def assert_same_format(document: Document, canvas: Canvas) -> None:
    built_for = document.canvas
    if (canvas.width, canvas.height) != (built_for.width, built_for.height):
        raise ValueError(
            f"document laid out for {built_for.width}x{built_for.height or 'any'}, "
            f"asked to render on {canvas.width}x{canvas.height or 'any'}"
        )


def fit_canvas(document: Document, canvas: Canvas, theme: Theme) -> Canvas:
    """Measure the layout before reading a photo: content that cannot be sent is refused here,
    without decoding or allocating anything, and an HD scale is lowered to what fits."""
    blank = {slot.name: transparent_pixel() for slot in document.slots}
    css = theme.css_variables() + base_css()
    measured = shared_renderer().measure_height(document.html, css, blank, width=canvas.width)
    height, limit = ceil(measured), canvas.height or MAX_SIDE_PX
    if height > limit:
        raise MuralTooLargeError(
            f"content takes {height} px of height, the limit is {limit} px per side"
        )
    return canvas.fitted_to(canvas.height or height)


def encode_within_limits(image: RenderedImage) -> bytes:
    rgba = np.frombuffer(image.rgba, dtype=np.uint8).reshape(image.height, image.width, 4)
    bgr = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)
    for quality in JPEG_QUALITIES:
        jpeg = encode_jpeg(bgr, quality)
        if len(jpeg) <= MAX_FILE_BYTES:
            return jpeg
    raise MuralTooLargeError(f"mural has {len(jpeg)} bytes, the limit is {MAX_FILE_BYTES}")


def elapsed_ms(started: float) -> float:
    return (perf_counter() - started) * MILLIS_PER_SECOND


def render_mural(
    document: Document,
    canvas: Canvas | None = None,
    theme: Theme = LIGHT,
    *,
    photo_workers: int = 1,
) -> Mural:
    """Blocking and CPU-bound: call it from a worker thread in an async app.

    `canvas` defaults to the one the document was laid out for; pass `document.canvas.hd()` for
    more pixels. `photo_workers` above 1 trades CPU spread for latency; keep 1 where a limiter
    already bounds image work.
    """
    canvas = canvas or document.canvas
    assert_same_format(document, canvas)
    document = replace(document, html=glue_pairs(document.html))
    started = perf_counter()
    canvas = fit_canvas(document, canvas, theme)
    layout_ms = elapsed_ms(started)

    started = perf_counter()
    prepared = prepare_slots(document.slots, canvas.scale, photo_workers)
    photos_ms = elapsed_ms(started)

    slots = list(zip(document.slots, prepared, strict=True))
    # A see-through pixel lets the "no photo" placeholder under the picture show.
    pixels = {slot.name: picture or transparent_pixel() for slot, picture in slots}
    image = draw_document(document, canvas, theme, pixels)
    started = perf_counter()
    jpeg = encode_within_limits(image)
    encode_ms = elapsed_ms(started)
    stages = image.timings
    return Mural(
        data=jpeg,
        width=image.width,
        height=image.height,
        timings=MuralTimings(layout_ms, photos_ms, stages.parse_ms, stages.draw_ms, encode_ms),
        unreadable_slots=tuple(slot for slot, picture in slots if picture is None),
    )
