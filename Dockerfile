FROM python:3.12-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml ./
COPY src/ ./src/

RUN uv sync --no-dev

# Run migrations then start server
COPY alembic.ini ./
COPY migrations/ ./migrations/

CMD ["sh", "-c", "uv run alembic upgrade head && uv run uvicorn ai_boats.main:app --host 0.0.0.0 --port 8000"]
