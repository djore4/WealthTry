FROM python:3.12-slim
WORKDIR /app
ENV EDGELAB_ROOT=/app EDGELAB_DATA=/data PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY src src
COPY config config
COPY scripts scripts
RUN pip install --no-cache-dir ".[live]"
CMD ["edgelab", "collect"]
HEALTHCHECK --interval=60s --start-period=180s CMD ["python", "scripts/healthcheck.py"]
