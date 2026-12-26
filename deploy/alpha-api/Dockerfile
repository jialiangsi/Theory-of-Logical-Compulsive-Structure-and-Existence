FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /workspace
COPY pyproject.toml /workspace/pyproject.toml
COPY src /workspace/src

RUN python -m pip install --no-cache-dir -e ".[api,auth,postgres]" \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin lcse

USER 10001:10001
ENV PYTHONPATH=/workspace/src:/opt/lcse-provider
EXPOSE 8000
CMD ["python", "-m", "lcse_nextgen.alpha_server"]
