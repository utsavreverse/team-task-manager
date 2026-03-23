FROM python:3.14-slim

# Install uv directly from the official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Create a non-root user and group
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

# Copy dependency files and install (Layer Caching)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# Copy application source code
COPY . .

# Install the project
RUN uv sync --frozen

# Change ownership of the app directory to the non-root user
RUN chown -R appuser:appuser /app

# Ensure the virtual environment is used
ENV PATH="/app/.venv/bin:$PATH"

# Switch to the non-root user
USER appuser

EXPOSE 5000

# Start FastAPI application
# Note: Consider moving alembic out of here for multi-container deployments
CMD sh -c "alembic upgrade head && fastapi run src/main.py --port 5000 --host 0.0.0.0"