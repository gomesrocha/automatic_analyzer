#!/bin/bash
set -e

# Docker entrypoint script for ADO Sync Analyzer V2

echo "Starting ADO Sync Analyzer V2..."
echo "Environment: ${ENVIRONMENT:-dev}"
echo "API Version: ${API_VERSION:-v2}"

# Function to wait for service
wait_for_service() {
    local host=$1
    local port=$2
    local service_name=$3
    local max_attempts=30
    local attempt=1

    echo "Waiting for $service_name to be ready..."
    
    while ! nc -z "$host" "$port" 2>/dev/null; do
        if [ $attempt -eq $max_attempts ]; then
            echo "ERROR: $service_name is not available after $max_attempts attempts"
            exit 1
        fi
        echo "Attempt $attempt/$max_attempts: $service_name not ready, waiting..."
        sleep 2
        attempt=$((attempt + 1))
    done
    
    echo "$service_name is ready!"
}

# Wait for database if using PostgreSQL
if [[ "${DATABASE_URL}" == postgresql* ]]; then
    # Extract host and port from DATABASE_URL
    DB_HOST=$(echo "$DATABASE_URL" | sed -n 's/.*@\([^:]*\):.*/\1/p')
    DB_PORT=$(echo "$DATABASE_URL" | sed -n 's/.*:\([0-9]*\)\/.*/\1/p')
    
    if [ -n "$DB_HOST" ] && [ -n "$DB_PORT" ]; then
        wait_for_service "$DB_HOST" "$DB_PORT" "PostgreSQL"
    fi
fi

# Wait for Redis if using Redis cache
if [[ "${CACHE_TYPE}" == "redis" ]] && [[ -n "${CACHE_REDIS_URL}" ]]; then
    # Extract host and port from Redis URL
    REDIS_HOST=$(echo "$CACHE_REDIS_URL" | sed -n 's/redis:\/\/\([^:]*\):.*/\1/p')
    REDIS_PORT=$(echo "$CACHE_REDIS_URL" | sed -n 's/.*:\([0-9]*\)\/.*/\1/p')
    
    if [ -n "$REDIS_HOST" ] && [ -n "$REDIS_PORT" ]; then
        wait_for_service "$REDIS_HOST" "$REDIS_PORT" "Redis"
    fi
fi

# Validate LLM model file
if [ -n "${LLM_MODEL_PATH}" ]; then
    if [ ! -f "${LLM_MODEL_PATH}" ]; then
        echo "WARNING: LLM model file not found at ${LLM_MODEL_PATH}"
        echo "The application will start but LLM functionality may not work properly."
        echo "Please ensure the model file is mounted or copied to the container."
    else
        echo "LLM model file found at ${LLM_MODEL_PATH}"
        # Check file size
        MODEL_SIZE=$(stat -f%z "${LLM_MODEL_PATH}" 2>/dev/null || stat -c%s "${LLM_MODEL_PATH}" 2>/dev/null || echo "0")
        MODEL_SIZE_MB=$((MODEL_SIZE / 1024 / 1024))
        echo "Model file size: ${MODEL_SIZE_MB}MB"
        
        if [ "$MODEL_SIZE_MB" -lt 100 ]; then
            echo "WARNING: Model file seems too small (${MODEL_SIZE_MB}MB). Please verify the file is complete."
        fi
    fi
fi

# Create necessary directories
echo "Creating necessary directories..."
mkdir -p "${REPORTS_OUTPUT_DIR:-/app/reports}"
mkdir -p "${MIGRATION_BACKUP_DIR:-/app/backups}"
mkdir -p /app/cache
mkdir -p /app/logs

# Set proper permissions
chmod 755 "${REPORTS_OUTPUT_DIR:-/app/reports}"
chmod 755 "${MIGRATION_BACKUP_DIR:-/app/backups}"
chmod 755 /app/cache
chmod 755 /app/logs

# Validate configuration
echo "Validating configuration..."
python -c "
from app.settings.config import settings
warnings = settings.validate_configuration()
if warnings:
    print('Configuration warnings:')
    for warning in warnings:
        print(f'  - {warning}')
else:
    print('Configuration validation passed.')
"

# Pre-load model if enabled
if [[ "${LLM_PRELOAD_MODEL}" == "true" ]] && [[ -f "${LLM_MODEL_PATH}" ]]; then
    echo "Pre-loading LLM model..."
    python -c "
try:
    from app.infrastructure.analysis.local_llm_engine import get_local_llm_engine
    import asyncio
    
    async def preload():
        engine = get_local_llm_engine()
        if engine:
            print('LLM engine initialized successfully')
        else:
            print('LLM engine initialization failed')
    
    asyncio.run(preload())
except Exception as e:
    print(f'LLM preload failed: {e}')
    print('Application will continue without preloaded model')
"
fi

# Run database migrations if enabled
if [[ "${MIGRATION_AUTO_RUN}" == "true" ]]; then
    echo "Running database migrations..."
    python -c "
try:
    from app.infrastructure.persistence.migrations import run_migrations
    import asyncio
    
    async def migrate():
        await run_migrations()
        print('Database migrations completed successfully')
    
    asyncio.run(migrate())
except Exception as e:
    print(f'Migration failed: {e}')
    print('Application will continue but may not function properly')
"
fi

echo "Initialization completed. Starting application..."

# Execute the main command
exec "$@"