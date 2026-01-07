#!/bin/bash

# Development run script for ADO Sync Analyzer

set -e

echo "Starting ADO Sync Analyzer in development mode..."

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "uv is not installed. Please install it first:"
    echo "pip install uv"
    exit 1
fi

# Install dependencies
echo "Installing dependencies..."
uv sync

# Set environment variables for development
export ENVIRONMENT=dev
export LOG_LEVEL=DEBUG
export DATABASE_URL=sqlite:///./dev_ado_analyzer.db

# Create data directory
mkdir -p data logs

# Run the application
echo "Starting application..."
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug