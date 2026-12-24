"""Speed, memory and size of typical murals: JSON file plus a markdown table.

uv run --no-sync python bench/run.py [--out bench/results/host] [--cases <provider.py>]
"""

import argparse
import hashlib
import importlib.util
import os
import pickle
import platform
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter
from types import ModuleType
from typing import Final

import cv2
import muralkit
import orjson
from case import Case
from muralkit import photo_thumbnail

BENCH: Final = Path(__file__).parent
DEFAULT_OUT: Final = BENCH / "results" / "host"
DEFAULT_CASES: Final = BENCH / "cases.py"
COLD_ROUNDS: Final = 5
THUMBNAIL_SAMPLES: Final = 12
THUMBNAIL_REPEATS: Final = 3
COLD_CASE: Final = "single-grid8-thumb-t1"
COLUMNS: Final = (
    ("p50 ms", "wall_p50_ms", ".0f"),
    ("p95 ms", "wall_p95_ms", ".0f"),
    ("CPU ms", "cpu_ms", ".0f"),
    ("layout", "layout_ms", ".1f"),
    ("photos", "photos_ms", ".1f"),
    ("parse", "parse_ms", ".1f"),
    ("draw", "draw_ms", ".1f"),
    ("encode", "encode_ms", ".1f"),
    ("murals/s", "murals_per_s", ".1f"),
    ("KB", "output_kb", ".0f"),
    ("px", "size_px", ""),
    ("peak MB", "peak_rss_mb", ".0f"),
)


def package_fingerprint() -> str:
    """The package is edited while it is benchmarked; a run that straddles an edit is void."""
    files = sorted(Path(muralkit.__file__).parent.rglob("*"))
    content = (f.read_bytes() for f in files if f.is_file() and f.suffix != ".pyc")
    return hashlib.sha256(b"".join(content)).hexdigest()[:12]


def environment() -> dict:
    cpu_max = Path("/sys/fs/cgroup/cpu.max")
    memory_max = Path("/sys/fs/cgroup/memory.max")
    return {
        "python": platform.python_version(),
        "affinity_cpus": len(os.sched_getaffinity(0)),
        "rayon_num_threads": os.environ.get("RAYON_NUM_THREADS"),
        "cgroup_cpu_max": cpu_max.read_text().strip() if cpu_max.exists() else None,
        "cgroup_memory_max": memory_max.read_text().strip() if memory_max.exists() else None,
        "load_average": os.getloadavg(),
        "package": package_fingerprint(),
    }


def load_provider(path: Path) -> ModuleType:
    """By path, so a provider with data of its own can live outside the repository."""
    spec = importlib.util.spec_from_file_location("case_provider", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"not a Python module: {str(path)!r}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_input(provider: ModuleType, case: Case, folder: Path) -> None:
    """Inputs are built by the parent so that no AVIF decode inflates a thumbnail case's peak."""
    path = folder / f"{case.name}.pickle"
    path.write_bytes(pickle.dumps(provider.build_document(case)))


def spawn_worker(*args: str) -> dict:
    """A failed worker (an OOM kill under the container limit) is a result, not a crash."""
    command = [sys.executable, str(BENCH / "worker.py"), *args]
    done = subprocess.run(command, capture_output=True, check=False)
    if done.returncode == 0:
        return orjson.loads(done.stdout)
    tail = done.stderr.decode(errors="replace")[-400:]
    return {"error": f"worker exit {done.returncode}: {tail}"}


def run_case(case: Case, inputs: Path) -> dict:
    sys.stderr.write(f"running {case.name}\n")
    path = inputs / f"{case.name}.pickle"
    measured = spawn_worker("case", str(path), str(case.rounds), str(case.threads))
    return {"name": case.name, **asdict(case), "rounds": case.rounds, **measured}


def thumbnail_cost(provider: ModuleType) -> dict:
    photos = provider.thumbnail_sources(THUMBNAIL_SAMPLES)
    walls, sizes = [], []
    for photo in photos * THUMBNAIL_REPEATS:
        started = perf_counter()
        sizes.append(len(photo_thumbnail(photo)) / 1024)
        walls.append((perf_counter() - started) * 1000)
    source_kb = sum(map(len, photos)) / len(photos) / 1024
    return {"p50_ms": median(walls), "mean_kb": median(sizes), "source_avif_kb": source_kb}


def cold_start_cost(inputs: Path) -> dict:
    path = str(inputs / f"{COLD_CASE}.pickle")
    rounds = [spawn_worker("cold", path) for _ in range(COLD_ROUNDS)]
    return {key: median(r[key] for r in rounds) for key in rounds[0]}


def table_row(result: dict) -> str:
    if "error" in result:
        return f"| {result['name']} | {result['error'].splitlines()[0]} |"
    cells = " | ".join(format(result[key], spec) for _, key, spec in COLUMNS)
    return f"| {result['name']} | {result['rounds']} | {cells} |"


def markdown(report: dict) -> str:
    titles = " | ".join(title for title, _, _ in COLUMNS)
    head = f"| case | n | {titles} |\n|---|{'---:|' * (len(COLUMNS) + 1)}"
    rows = "\n".join(table_row(result) for result in report["cases"])
    thumb, cold = report["thumbnail"], report["cold_start"]
    changed = "\nWARNING: the package changed during the run, rerun it.\n"
    return (
        f"{head}\n{rows}\n\n"
        f"Thumbnail from one AVIF: p50 {thumb['p50_ms']:.1f} ms, {thumb['mean_kb']:.0f} KB "
        f"(source {thumb['source_avif_kb']:.0f} KB)\n"
        f"Cold start (fresh process): import {cold['import_ms']:.0f} ms, first render "
        f"{cold['first_render_ms']:.0f} ms, peak {cold['peak_rss_mb']:.0f} MB\n"
        f"{changed if report['package_changed_during_run'] else ''}"
    )


def main(out: Path, cases_path: Path) -> None:
    cv2.setNumThreads(1)
    started = perf_counter()
    before = environment()
    inputs = out / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    provider = load_provider(cases_path)
    for case in provider.CASES:
        write_input(provider, case, inputs)
    report = {
        "environment": before,
        "cases": [run_case(case, inputs) for case in provider.CASES],
        "thumbnail": thumbnail_cost(provider),
        "cold_start": cold_start_cost(inputs),
        "load_average_end": os.getloadavg(),
        "package_changed_during_run": package_fingerprint() != before["package"],
        "total_s": perf_counter() - started,
    }
    (out / "results.json").write_bytes(orjson.dumps(report, option=orjson.OPT_INDENT_2))
    table = markdown(report)
    (out / "results.md").write_text(table)
    sys.stdout.write(f"{table}\nTotal {report['total_s']:.0f} s, JSON in {out / 'results.json'}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="results folder")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help="case provider module")
    arguments = parser.parse_args()
    main(arguments.out, arguments.cases)
