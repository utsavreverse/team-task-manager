FROM python:3.14-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# Install dependencies using uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# Copy application source code
COPY . .

# Install the project
RUN uv sync --frozen

# Ensure the virtual environment is used
ENV PATH="/app/.venv/bin:$PATH"

# Expose the requested port
EXPOSE 5000

# Start FastAPI application on port 5000
CMD sh -c "alembic upgrade head && fastapi run src/main.py --port 5000 --host 0.0.0.0"
