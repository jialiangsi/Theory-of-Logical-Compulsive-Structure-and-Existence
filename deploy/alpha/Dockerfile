FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /workspace

COPY pyproject.toml /workspace/pyproject.toml
COPY src /workspace/src
COPY tests /workspace/tests
COPY migrations /workspace/migrations
COPY schemas /workspace/schemas
COPY examples /workspace/examples

RUN python -m pip install --no-cache-dir -e ".[test,postgres]" \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin lcse

USER 10001:10001

ENV PYTHONPATH=/workspace/src:/workspace/tests/nextgen

CMD ["sh", "-lc", "python -m pytest -q -p no:cacheprovider tests/nextgen/test_postgres_*.py"]
