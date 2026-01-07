#!/bin/bash

# Docker build script for ADO Sync Analyzer

set -e

# Configuration
IMAGE_NAME="ado-sync-analyzer"
TAG=${1:-latest}
FULL_IMAGE_NAME="${IMAGE_NAME}:${TAG}"

echo "Building Docker image: ${FULL_IMAGE_NAME}"

# Build the image
docker build -t "${FULL_IMAGE_NAME}" .

echo "Docker image built successfully: ${FULL_IMAGE_NAME}"

# Optional: Run basic tests on the image
echo "Running basic health check on the image..."
CONTAINER_ID=$(docker run -d -p 8000:8000 "${FULL_IMAGE_NAME}")

# Wait for container to start
sleep 10

# Check health
if curl -f http://localhost:8000/healthz > /dev/null 2>&1; then
    echo "✅ Health check passed"
else
    echo "❌ Health check failed"
    docker logs "${CONTAINER_ID}"
fi

# Cleanup
docker stop "${CONTAINER_ID}" > /dev/null
docker rm "${CONTAINER_ID}" > /dev/null

echo "Build and test completed successfully!"
echo "To run the container:"
echo "  docker run -p 8000:8000 ${FULL_IMAGE_NAME}"