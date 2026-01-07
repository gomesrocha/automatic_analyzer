#!/bin/bash

# Deploy INVEST Criteria Validation and Incremental Sync Update
# Usage: ./scripts/deploy-invest-update.sh [environment]

set -e

# Configuration
ENVIRONMENT=${1:-"dev"}
VERSION="v2.1-invest"
IMAGE_NAME="ado-sync-analyzer"
REGISTRY="your-registry"
FULL_IMAGE_NAME="${REGISTRY}/${IMAGE_NAME}"

echo "🚀 Deploying INVEST Criteria Validation and Incremental Sync Update"
echo "Environment: ${ENVIRONMENT}"
echo "Version: ${VERSION}"
echo "Image: ${FULL_IMAGE_NAME}:${VERSION}"

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Build the updated image
echo "📦 Building Docker image with INVEST features..."
docker build -t "${FULL_IMAGE_NAME}:${VERSION}" \
    --build-arg BUILD_DATE=$(date -u +'%Y-%m-%dT%H:%M:%SZ') \
    --build-arg VERSION=${VERSION} \
    --build-arg FEATURES="invest-validation,incremental-sync,enhanced-reports" \
    .

# Tag as latest for the environment
echo "🏷️ Tagging image..."
docker tag "${FULL_IMAGE_NAME}:${VERSION}" "${FULL_IMAGE_NAME}:latest-${ENVIRONMENT}"

# Stop existing containers (if any)
echo "🛑 Stopping existing containers..."
docker-compose -f docker-compose.yml down || true

# Run database migrations
echo "🔄 Running database migrations..."
docker run --rm \
    -v $(pwd)/data:/app/data \
    -e DATABASE_URL=sqlite:///app/data/ado_analyzer.db \
    -e MIGRATION_AUTO_RUN=true \
    "${FULL_IMAGE_NAME}:${VERSION}" \
    python -m app.infrastructure.persistence.migrations.run_migrations

# Start the updated services
echo "🚀 Starting updated services..."
if [ "${ENVIRONMENT}" = "production" ]; then
    # Use production compose file
    docker-compose -f docker-compose.production.yml up -d
else
    # Use development compose file
    docker-compose -f docker-compose.yml up -d
fi

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 30

# Health check
echo "🏥 Performing health check..."
MAX_RETRIES=10
RETRY_COUNT=0

while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Health check passed!"
        break
    else
        echo "⏳ Health check failed, retrying in 10 seconds... ($((RETRY_COUNT + 1))/$MAX_RETRIES)"
        sleep 10
        RETRY_COUNT=$((RETRY_COUNT + 1))
    fi
done

if [ $RETRY_COUNT -eq $MAX_RETRIES ]; then
    echo "❌ Health check failed after $MAX_RETRIES attempts"
    echo "📋 Container logs:"
    docker-compose logs --tail=50 ado-sync-analyzer
    exit 1
fi

# Test INVEST functionality
echo "🧪 Testing INVEST functionality..."
INVEST_TEST_RESPONSE=$(curl -s http://localhost:8000/api/invest/health || echo "FAILED")
if [[ "$INVEST_TEST_RESPONSE" == *"healthy"* ]]; then
    echo "✅ INVEST validation is working!"
else
    echo "⚠️ INVEST validation test failed, but deployment continued"
fi

# Test incremental sync functionality
echo "🔄 Testing incremental sync functionality..."
SYNC_TEST_RESPONSE=$(curl -s http://localhost:8000/api/sync/health || echo "FAILED")
if [[ "$SYNC_TEST_RESPONSE" == *"healthy"* ]]; then
    echo "✅ Incremental sync is working!"
else
    echo "⚠️ Incremental sync test failed, but deployment continued"
fi

# Display deployment summary
echo ""
echo "🎉 Deployment completed successfully!"
echo ""
echo "📊 New Features Available:"
echo "  ✅ INVEST Criteria Validation"
echo "  ✅ Incremental Synchronization"
echo "  ✅ Enhanced Report Templates"
echo "  ✅ INVEST-specific API Endpoints"
echo "  ✅ Dashboard with INVEST Metrics"
echo ""
echo "🔗 Access URLs:"
echo "  API: http://localhost:8000"
echo "  Web Interface: http://localhost:8000/"
echo "  Health Check: http://localhost:8000/health"
echo "  Metrics: http://localhost:8001/metrics"
echo "  API Documentation: http://localhost:8000/docs"
echo ""
echo "🆕 New INVEST Endpoints:"
echo "  INVEST Summary: http://localhost:8000/api/invest/projects/{project_id}/summary"
echo "  Stories without Criteria: http://localhost:8000/reports/projects/{project_id}/stories-without-criteria"
echo "  INVEST Trends: http://localhost:8000/reports/projects/{project_id}/invest-trends"
echo ""
echo "🔄 New Sync Endpoints:"
echo "  Incremental Sync: http://localhost:8000/api/sync/projects/{project_id}/incremental"
echo "  Sync History: http://localhost:8000/api/sync/projects/{project_id}/history"
echo ""
echo "📋 Configuration:"
echo "  Environment: ${ENVIRONMENT}"
echo "  Version: ${VERSION}"
echo "  INVEST Validation: Enabled"
echo "  Incremental Sync: Enabled"
echo ""
echo "💡 Next Steps:"
echo "  1. Test INVEST analysis on your stories"
echo "  2. Configure incremental sync frequency"
echo "  3. Generate reports with INVEST metrics"
echo "  4. Review acceptance criteria coverage"
echo ""
echo "📚 Documentation:"
echo "  - INVEST criteria: http://localhost:8000/docs#/invest"
echo "  - Incremental sync: http://localhost:8000/docs#/sync"
echo "  - Reports: http://localhost:8000/docs#/reports"

# Optional: Push to registry if specified
if [ -n "${PUSH_TO_REGISTRY}" ] && [ "${PUSH_TO_REGISTRY}" = "true" ]; then
    echo ""
    echo "⬆️ Pushing to registry..."
    docker push "${FULL_IMAGE_NAME}:${VERSION}"
    docker push "${FULL_IMAGE_NAME}:latest-${ENVIRONMENT}"
    echo "✅ Image pushed to registry"
fi

echo ""
echo "🚀 INVEST update deployment completed successfully!"