#!/usr/bin/env bash
# Runs run.py inside a container shaped like a small web worker: 4 CPUs, then 1 CPU.
# Usage: bench/container.sh [case provider, relative to the repository root]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="muralkit-bench:local"
CASES="${1:-bench/cases.py}"
MEMORY="860m"
CPU_COUNTS=(4 1)
WHEELS="$ROOT/bench/results/wheels"

cd "$ROOT"
mkdir -p "$WHEELS"
rm -f "$WHEELS"/muralkit-*.whl
PYO3_PYTHON="$ROOT/.venv/bin/python" uv run --no-sync maturin build --release --out "$WHEELS"

# Same library versions as the host venv, so the two runs differ only in the machine shape.
REQUIREMENTS="$(.venv/bin/python -c '
from importlib.metadata import version
names = ("numpy", "opencv-python-headless", "psutil", "orjson")
print(" ".join(f"{name}=={version(name)}" for name in names))')"
docker build -t "$IMAGE" -f bench/Dockerfile --build-arg REQUIREMENTS="$REQUIREMENTS" "$WHEELS"

for cpus in "${CPU_COUNTS[@]}"; do
  out="$ROOT/bench/results/container-cpus$cpus"
  mkdir -p "$out"
  printf '\n## container: --cpus %s --memory %s\n\n' "$cpus" "$MEMORY"
  # memory-swap equal to memory: going over the limit must fail, not swap silently.
  docker run --rm --name "muralkit-bench-cpus$cpus" --network none \
    --cpus "$cpus" --memory "$MEMORY" --memory-swap "$MEMORY" \
    --user "$(id -u):$(id -g)" \
    -e RAYON_NUM_THREADS="$cpus" -e PYTHONDONTWRITEBYTECODE=1 \
    -v "$ROOT:/repo:ro" \
    -v "$out:/results" \
    "$IMAGE" python /repo/bench/run.py --out /results --cases "/repo/$CASES"
done
