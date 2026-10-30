# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"
COPY src/ ./src/
COPY migrations/ ./migrations/
COPY alembic.ini .
RUN useradd -m -u 1000 harmos && chown -R harmos:harmos /app
USER harmos
EXPOSE 8002
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD curl -f http://127.0.0.1:8002/healthz || exit 1
CMD ["python", "-m", "uvicorn", "harmos.main:app", "--host", "0.0.0.0", "--port", "8002"]