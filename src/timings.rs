//! Wall-clock cost of each native stage, reported with every mural so slow renders explain themselves.

use std::time::Instant;

use pyo3::prelude::*;

const MILLIS_PER_SECOND: f64 = 1000.0;

#[pyclass(frozen, get_all, module = "muralkit._native")]
#[derive(Clone, Copy)]
pub struct RenderTimings
{
    pub parse_ms: f64,
    pub draw_ms: f64,
}

pub fn elapsed_ms<T>(stage: impl FnOnce() -> T) -> (T, f64)
{
    let started = Instant::now();
    let output = stage();
    (output, started.elapsed().as_secs_f64() * MILLIS_PER_SECOND)
}
