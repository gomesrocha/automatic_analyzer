#!/bin/bash

# Build and Push Script for ADO Sync Analyzer V2
# Usage: ./scripts/build-and-push.sh [registry/username] [version]

set -e

# Configuration
REGISTRY=${1:-"your-registry"}
VERSION=${2:-"v2"}
IMAGE_NAME="ado-sync-analyzer"
FULL_IMAGE_NAME="${REGISTRY}/${IMAGE_NAME}"

echo "🚀 Building and pushing ADO Sync Analyzer V2"
echo "Registry: ${REGISTRY}"
echo "Version: ${VERSION}"
echo "Full image name: ${FULL_IMAGE_NAME}"

# Build the image
echo "📦 Building Docker image..."
docker build -t "${FULL_IMAGE_NAME}:${VERSION}" .

# Tag as latest
echo "🏷️ Tagging as latest..."
docker tag "${FULL_IMAGE_NAME}:${VERSION}" "${FULL_IMAGE_NAME}:latest"

# Push to registry
echo "⬆️ Pushing to registry..."
docker push "${FULL_IMAGE_NAME}:${VERSION}"
docker push "${FULL_IMAGE_NAME}:latest"

# Verify the push
echo "✅ Verifying push..."
docker pull "${FULL_IMAGE_NAME}:${VERSION}"

echo "🎉 Successfully built and pushed:"
echo "   ${FULL_IMAGE_NAME}:${VERSION}"
echo "   ${FULL_IMAGE_NAME}:latest"

# Generate deployment commands
echo ""
echo "📋 Deployment commands:"
echo "Docker run:"
echo "  docker run -d -p 8000:8000 -p 8001:8001 ${FULL_IMAGE_NAME}:${VERSION}"
echo ""
echo "Docker Compose:"
echo "  # Update docker-compose.production.yml with:"
echo "  # image: ${FULL_IMAGE_NAME}:${VERSION}"
echo "  docker-compose -f docker-compose.production.yml up -d"
echo ""
echo "Kubernetes:"
echo "  # Update k8s/deployment.yaml with:"
echo "  # image: ${FULL_IMAGE_NAME}:${VERSION}"
echo "  kubectl apply -f k8s/"

echo ""
echo "🔗 Access URLs after deployment:"
echo "  API: http://your-domain:8000"
echo "  Web Interface: http://your-domain:8000/"
echo "  Metrics: http://your-domain:8001/metrics"
echo "  Health: http://your-domain:8000/health"
echo "  Documentation: http://your-domain:8000/docs"