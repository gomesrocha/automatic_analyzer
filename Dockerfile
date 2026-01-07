# Multi-stage build for ADO Sync Analyzer V2
FROM python:3.11-slim AS builder

# Install system dependencies for building llama-cpp-python and other native dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    curl \
    gcc \
    g++ \
    git \
    pkg-config \
    libssl-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN pip install uv

# Set working directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml ./
COPY uv.lock* ./
COPY README.md ./

# Install dependencies with optimizations for llama-cpp-python
ENV CMAKE_ARGS="-DLLAMA_BLAS=ON -DLLAMA_BLAS_VENDOR=OpenBLAS"
ENV FORCE_CMAKE=1

RUN if [ -f "uv.lock" ]; then \
    uv sync --frozen --no-dev; \
    else \
    uv sync --no-dev; \
    fi

# Production stage
FROM python:3.11-slim AS production

# Install system dependencies for runtime
RUN apt-get update && apt-get install -y \
    curl \
    libgomp1 \
    libopenblas0 \
    netcat-openbsd \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user with specific UID/GID for better volume mounting
RUN groupadd -r -g 1000 appuser && useradd -r -u 1000 -g appuser appuser

# Set working directory
WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Make sure to use venv
ENV PATH="/app/.venv/bin:$PATH"

# Copy application code
COPY app/ ./app/
COPY templates/ ./templates/
COPY scripts/ ./scripts/
COPY docker-entrypoint.sh ./
COPY README.md ./

# Copy docs if they exist
RUN mkdir -p ./docs

# Make entrypoint script executable
RUN chmod +x docker-entrypoint.sh

# Create necessary directories with proper permissions
RUN mkdir -p \
    /app/data \
    /app/logs \
    /app/gguf \
    /app/reports \
    /app/backups \
    /app/cache \
    && chown -R appuser:appuser /app

# Copy GGUF models if directory exists (optional)
# Note: Model files should be mounted as volume or copied during build
# Create a placeholder file to ensure the directory structure is correct
RUN echo "# GGUF models should be mounted as volumes or copied during deployment" > ./gguf/README.md

# Switch to non-root user
USER appuser

# Health check with longer start period for LLM initialization
HEALTHCHECK --interval=30s --timeout=15s --start-period=60s --retries=5 \
    CMD curl -f http://localhost:8000/health || exit 1

# Expose ports
EXPOSE 8000 8001

# Set environment variables for V2
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV ENVIRONMENT=prod
ENV API_VERSION=v2

# V2 specific environment variables with defaults
ENV LLM_MODEL_PATH=/app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf
ENV LLM_CONTEXT_LENGTH=4096
ENV LLM_THREADS=4
ENV LLM_CACHE_ENABLED=true
ENV LLM_PRELOAD_MODEL=true
ENV LLM_MEMORY_LIMIT_GB=4.0

ENV REPORTS_OUTPUT_DIR=/app/reports
ENV REPORTS_ENABLE_BACKGROUND_GENERATION=true
ENV REPORTS_MAX_CONCURRENT_GENERATION=3

ENV EVOLUTION_COMPARISON_DAYS=30
ENV EVOLUTION_ENABLE_AUTOMATIC_CLEANUP=true

ENV CACHE_ENABLED=true
ENV CACHE_TYPE=memory
ENV CACHE_MAX_SIZE_MB=256

ENV BACKGROUND_TASKS_MAX_CONCURRENT=5
ENV MIGRATION_AUTO_RUN=true

# Set entrypoint
ENTRYPOINT ["./docker-entrypoint.sh"]

# Run the application with optimized settings
CMD ["python", "-m", "uvicorn", "app.main:app", \
    "--host", "0.0.0.0", \
    "--port", "8000", \
    "--workers", "1", \
    "--access-log", \
    "--log-level", "info"]