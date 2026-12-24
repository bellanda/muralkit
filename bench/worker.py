"""One measurement in a fresh process, JSON on stdout: peak RSS and cold start stay per case.

Only the standard library is imported at the top, so `cold` can time `import muralkit`.
"""

import pickle
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter, process_time
from typing import Final

WARMUP_ROUNDS: Final = 2
MILLIS: Final = 1000
STAGES: Final = ("layout_ms", "photos_ms", "parse_ms", "draw_ms", "encode_ms")


def peak_rss_mb() -> float:
    # VmHWM, not ru_maxrss: the latter survives exec and would report the parent's peak.
    status = Path("/proc/self/status").read_text()
    return int(status.split("VmHWM:")[1].split()[0]) / 1024


def timed_render(inputs: tuple) -> tuple:
    from muralkit import render_mural

    started = perf_counter()
    mural = render_mural(*inputs)
    return (perf_counter() - started) * MILLIS, mural


def measure(inputs: tuple, rounds: int, threads: int) -> dict:
    import numpy as np

    with ThreadPoolExecutor(threads) as pool:
        list(pool.map(timed_render, [inputs] * max(WARMUP_ROUNDS, threads)))
        cpu_started, wall_started = process_time(), perf_counter()
        results = list(pool.map(timed_render, [inputs] * rounds))
        elapsed = perf_counter() - wall_started
        cpu_ms = (process_time() - cpu_started) * MILLIS / rounds
    walls = [wall for wall, _ in results]
    murals = [mural for _, mural in results]
    if murals[0].unreadable_slots:
        raise ValueError(f"unreadable photos in slots {murals[0].unreadable_slots}")
    stages = {s: float(np.mean([getattr(m.timings, s) for m in murals])) for s in STAGES}
    return {
        "wall_p50_ms": float(np.percentile(walls, 50)),
        "wall_p95_ms": float(np.percentile(walls, 95)),
        "cpu_ms": cpu_ms,
        **stages,
        "murals_per_s": rounds / elapsed,
        "output_kb": len(murals[0].data) / 1024,
        "size_px": f"{murals[0].width}x{murals[0].height}",
        "peak_rss_mb": peak_rss_mb(),
    }


def cold_start(input_path: Path) -> dict:
    started = perf_counter()
    import cv2
    import muralkit  # noqa: F401

    import_ms = (perf_counter() - started) * MILLIS
    cv2.setNumThreads(1)
    inputs = pickle.loads(input_path.read_bytes())
    render_ms, _ = timed_render(inputs)
    return {"import_ms": import_ms, "first_render_ms": render_ms, "peak_rss_mb": peak_rss_mb()}


def run_case(input_path: Path, rounds: int, threads: int) -> dict:
    import cv2

    cv2.setNumThreads(1)
    return measure(pickle.loads(input_path.read_bytes()), rounds, threads)


def main(mode: str, input_path: str, *numbers: str) -> None:
    path = Path(input_path)
    result = cold_start(path) if mode == "cold" else run_case(path, *map(int, numbers))
    import orjson

    sys.stdout.buffer.write(orjson.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:])
