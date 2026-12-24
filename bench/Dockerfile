# Small web worker for the benchmark. Build context: bench/results/wheels.
FROM python:3.13-slim
ARG REQUIREMENTS
RUN pip install --no-cache-dir ${REQUIREMENTS}
COPY muralkit-*.whl /wheels/
RUN pip install --no-cache-dir --no-deps /wheels/*.whl
