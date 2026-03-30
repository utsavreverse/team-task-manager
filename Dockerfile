# Use python 14 as the base image
FROM python:3.14-slim

# Set environment variables for python and uv :
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1

# Copy the uv binary from Astral's official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Create a non-root user for better security
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

# Set working directory inside the container
WORKDIR /app

# Ensure the app directory is owned by the non-root user
RUN chown appuser:appuser /app

# Switch to non-root user BEFORE installing dependencies
USER appuser

# Copy dependency definition files first (for Docker layer caching)
COPY --chown=appuser:appuser pyproject.toml uv.lock ./

# Install only dependencies (not the project itself yet)
RUN uv sync --frozen --no-install-project

# Copy the rest of the application source code
COPY --chown=appuser:appuser . .

# Install the project itself into the virtual environment
RUN uv sync --frozen

# Ensure the virtual environment's binaries are used by default
ENV PATH="/app/.venv/bin:$PATH"

# Expose the application port
EXPOSE 8000

# Start the FastAPI app using uvicorn (production-ready ASGI server)
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]