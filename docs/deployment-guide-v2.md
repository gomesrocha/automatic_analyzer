# ADO Sync Analyzer V2 - Deployment Guide

## Overview

This guide covers the deployment of ADO Sync Analyzer V2, which includes significant improvements:
- **Local LLM Integration** using llama-cpp-python (no external dependencies)
- **Feature-based hierarchy** (replacing Epics)
- **HTML Report Generation** with rich visualizations
- **Quality Evolution Tracking** over time
- **Enhanced Performance Monitoring**

## Prerequisites

### System Requirements

#### Minimum Requirements
- **CPU**: 4 cores (x86_64 or ARM64)
- **RAM**: 4GB (2GB for model + 2GB for application)
- **Storage**: 2GB free space
- **OS**: Linux, macOS, or Windows with Docker support

#### Recommended Requirements
- **CPU**: 8+ cores with AVX2 support
- **RAM**: 8GB+ (better performance with larger context)
- **Storage**: 5GB+ free space (for reports and logs)
- **Network**: Stable internet for Azure DevOps API access

### Software Dependencies
- **Docker**: 20.10+ and Docker Compose 2.0+
- **Python**: 3.11+ (if running without Docker)
- **Git**: For cloning the repository

## Quick Start with Docker

### 1. Clone Repository
```bash
git clone <repository-url>
cd ado-sync-analyzer-v2
```

### 2. Download LLM Model
```bash
# Create model directory
mkdir -p gguf

# Download the required model (770MB)
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf
```

### 3. Configure Environment
```bash
# Copy example environment file
cp .env.example .env

# Edit configuration
nano .env
```

### 4. Start Services
```bash
# Start with SQLite (development)
docker-compose up -d

# Or start with PostgreSQL (production)
docker-compose --profile postgres up -d
```

### 5. Verify Deployment
```bash
# Check service health
curl http://localhost:8000/health

# Check LLM status
curl http://localhost:8000/health/llm

# Access web interface
open http://localhost:8000
```

## Configuration

### Environment Variables

#### Core Application Settings
```bash
# Application Environment
ENVIRONMENT=production                    # dev, staging, production
DEBUG=false                              # Enable debug logging
LOG_LEVEL=INFO                          # DEBUG, INFO, WARNING, ERROR

# Database Configuration
DATABASE_URL=sqlite:///./data/ado_analyzer.db  # SQLite (default)
# DATABASE_URL=postgresql://user:pass@localhost:5432/ado_analyzer  # PostgreSQL

# Azure DevOps Configuration
ADO_ORGANIZATION=your-org               # Azure DevOps organization
ADO_PROJECT=your-project               # Default project name
ADO_PAT=your-personal-access-token     # Personal Access Token
```

#### LLM Configuration (V2 New)
```bash
# Local LLM Settings
LLM_MODEL_PATH=./gguf/llama-3.2-1b-instruct-q4_k_m.gguf
LLM_CONTEXT_SIZE=4096                   # Context window size
LLM_THREADS=4                           # CPU threads for inference
LLM_TEMPERATURE=0.0                     # Deterministic analysis
LLM_MAX_TOKENS=1000                     # Max tokens per response
LLM_CACHE_ENABLED=true                  # Enable response caching

# Performance Tuning
LLM_N_GPU_LAYERS=0                      # GPU layers (0 = CPU only)
LLM_MMAP=true                           # Memory mapping
LLM_MLOCK=false                         # Lock model in memory
```

#### Report Generation Settings (V2 New)
```bash
# Report Configuration
REPORT_OUTPUT_DIR=./reports             # Report output directory
REPORT_CACHE_TTL=3600                   # Cache TTL in seconds
REPORT_MAX_STORIES=1000                 # Max stories per report
REPORT_TEMPLATE_DIR=./templates/reports # Template directory
REPORT_ENABLE_PDF=false                 # Enable PDF export (requires wkhtmltopdf)
```

#### Evolution Tracking Settings (V2 New)
```bash
# Evolution Configuration
EVOLUTION_COMPARISON_DAYS=30            # Days for trend analysis
EVOLUTION_CHANGE_THRESHOLD=0.5          # Minimum change to track
EVOLUTION_MAX_HISTORY=100               # Max analyses per story
```

#### Monitoring and Observability
```bash
# Metrics Configuration
METRICS_ENABLED=true                    # Enable Prometheus metrics
METRICS_PORT=8001                       # Metrics endpoint port
METRICS_PATH=/metrics                   # Metrics endpoint path

# Health Check Configuration
HEALTH_CHECK_TIMEOUT=30                 # Health check timeout (seconds)
HEALTH_CHECK_INTERVAL=60                # Health check interval (seconds)
```

### Docker Compose Configuration

#### Development Setup (SQLite)
```yaml
# docker-compose.yml
version: '3.8'

services:
  ado-sync-analyzer:
    build: .
    ports:
      - "8000:8000"      # Main application
      - "8001:8001"      # Metrics endpoint
    environment:
      - ENVIRONMENT=dev
      - DATABASE_URL=sqlite:///./data/ado_analyzer.db
      - LLM_MODEL_PATH=/app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf
      - REPORT_OUTPUT_DIR=/app/reports
    volumes:
      - ./data:/app/data                 # Database persistence
      - ./reports:/app/reports           # Report output
      - ./gguf:/app/gguf:ro             # LLM model (read-only)
      - ./logs:/app/logs                 # Application logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

#### Production Setup (PostgreSQL)
```yaml
# docker-compose.yml with PostgreSQL profile
version: '3.8'

services:
  ado-sync-analyzer:
    build: .
    ports:
      - "8000:8000"
      - "8001:8001"
    environment:
      - ENVIRONMENT=production
      - DATABASE_URL=postgresql://ado_user:${POSTGRES_PASSWORD}@postgres:5432/ado_analyzer
      - LLM_MODEL_PATH=/app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf
    volumes:
      - ./reports:/app/reports
      - ./gguf:/app/gguf:ro
      - ./logs:/app/logs
    depends_on:
      postgres:
        condition: service_healthy
    restart: unless-stopped
    profiles:
      - postgres

  postgres:
    image: postgres:15-alpine
    environment:
      - POSTGRES_DB=ado_analyzer
      - POSTGRES_USER=ado_user
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init-db.sql:/docker-entrypoint-initdb.d/init-db.sql
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ado_user -d ado_analyzer"]
      interval: 10s
      timeout: 5s
      retries: 5
    profiles:
      - postgres

volumes:
  postgres_data:
```

## Dockerfile Configuration

### Updated Dockerfile for V2
```dockerfile
FROM python:3.11-slim

# Install system dependencies for llama-cpp-python
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY pyproject.toml poetry.lock ./
RUN pip install poetry && \
    poetry config virtualenvs.create false && \
    poetry install --no-dev

# Copy application code
COPY app/ ./app/
COPY templates/ ./templates/
COPY scripts/ ./scripts/

# Create necessary directories
RUN mkdir -p /app/data /app/reports /app/logs /app/gguf

# Copy model file (if included in build)
# COPY gguf/llama-3.2-1b-instruct-q4_k_m.gguf /app/gguf/

# Set permissions
RUN chmod +x scripts/*.py

# Expose ports
EXPOSE 8000 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Start application
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Model Management

### Supported Models
The system currently supports the following GGUF models:
- **llama-3.2-1b-instruct-q4_k_m.gguf** (Recommended, 770MB)
- **llama-3.2-3b-instruct-q4_k_m.gguf** (Alternative, 2.0GB)

### Model Download Options

#### Option 1: Direct Download
```bash
# Create model directory
mkdir -p gguf

# Download from Hugging Face
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"
```

#### Option 2: Using Hugging Face CLI
```bash
# Install Hugging Face CLI
pip install huggingface_hub

# Download model
huggingface-cli download bartowski/Llama-3.2-1B-Instruct-GGUF \
  Llama-3.2-1B-Instruct-Q4_K_M.gguf \
  --local-dir gguf \
  --local-dir-use-symlinks False
```

#### Option 3: Build-time Download (Dockerfile)
```dockerfile
# Add to Dockerfile
RUN mkdir -p /app/gguf && \
    wget -O /app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
    "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"
```

### Model Validation
```bash
# Verify model file
ls -lh gguf/
# Should show ~770MB file

# Test model loading
docker-compose exec ado-sync-analyzer python -c "
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
import asyncio
async def test():
    engine = LocalLLMEngine()
    await engine.initialize()
    print('Model loaded successfully')
asyncio.run(test())
"
```

## Database Setup

### SQLite (Development)
```bash
# SQLite is automatically created
# Data persisted in ./data/ado_analyzer.db
mkdir -p data
```

### PostgreSQL (Production)
```bash
# Set PostgreSQL password
export POSTGRES_PASSWORD=your-secure-password

# Start with PostgreSQL
docker-compose --profile postgres up -d

# Run migrations
docker-compose exec ado-sync-analyzer python scripts/migrate.py
```

### Database Migration from V1
```bash
# Run V2 migration
docker-compose exec ado-sync-analyzer python scripts/migrate.py --from-v1

# Validate migration
docker-compose exec ado-sync-analyzer python scripts/test_data_migration.py
```

## Performance Tuning

### LLM Performance Optimization

#### CPU Optimization
```bash
# Set optimal thread count (usually CPU cores)
LLM_THREADS=8

# Enable memory mapping for faster loading
LLM_MMAP=true

# For high-memory systems, lock model in memory
LLM_MLOCK=true
```

#### Memory Optimization
```bash
# Reduce context size if memory is limited
LLM_CONTEXT_SIZE=2048

# Enable model caching
LLM_CACHE_ENABLED=true

# Set Docker memory limits
docker-compose.yml:
  services:
    ado-sync-analyzer:
      deploy:
        resources:
          limits:
            memory: 4G
          reservations:
            memory: 2G
```

#### GPU Acceleration (Optional)
```bash
# For NVIDIA GPUs with CUDA
LLM_N_GPU_LAYERS=32

# Update Dockerfile for GPU support
FROM nvidia/cuda:11.8-devel-ubuntu22.04
# ... install CUDA-enabled llama-cpp-python
```

### Application Performance

#### Database Optimization
```bash
# PostgreSQL tuning
POSTGRES_SHARED_BUFFERS=256MB
POSTGRES_EFFECTIVE_CACHE_SIZE=1GB
POSTGRES_WORK_MEM=4MB
```

#### Report Generation Optimization
```bash
# Enable report caching
REPORT_CACHE_TTL=3600

# Limit concurrent report generation
REPORT_MAX_CONCURRENT=2

# Optimize template rendering
REPORT_TEMPLATE_CACHE=true
```

## Monitoring and Observability

### Health Checks
```bash
# Application health
curl http://localhost:8000/health

# LLM health
curl http://localhost:8000/health/llm

# Database health
curl http://localhost:8000/health/database

# Detailed health with metrics
curl http://localhost:8000/health/detailed
```

### Metrics Collection
```bash
# Prometheus metrics endpoint
curl http://localhost:8001/metrics

# Key metrics to monitor:
# - llm_inference_duration_seconds
# - llm_model_memory_usage_bytes
# - report_generation_duration_seconds
# - analysis_requests_total
# - database_connection_pool_size
```

### Logging Configuration
```bash
# Log levels
LOG_LEVEL=INFO                          # DEBUG, INFO, WARNING, ERROR

# Log format
LOG_FORMAT=json                         # json, text

# Log rotation
LOG_MAX_SIZE=100MB
LOG_BACKUP_COUNT=5
```

### Grafana Dashboard
```bash
# Import dashboard from grafana/dashboard.json
# Key panels:
# - LLM Performance Metrics
# - Report Generation Statistics
# - Quality Evolution Trends
# - System Resource Usage
```

## Security Considerations

### Access Control
```bash
# Enable authentication (if implemented)
AUTH_ENABLED=true
AUTH_SECRET_KEY=your-secret-key

# API rate limiting
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60
```

### Data Protection
```bash
# Encrypt sensitive data
ENCRYPTION_KEY=your-encryption-key

# Secure Azure DevOps PAT storage
ADO_PAT_ENCRYPTED=true

# HTTPS configuration (behind reverse proxy)
FORCE_HTTPS=true
```

### Network Security
```bash
# Bind to specific interface
BIND_HOST=127.0.0.1                     # Local only
# BIND_HOST=0.0.0.0                     # All interfaces

# Firewall rules
# Allow: 8000 (app), 8001 (metrics)
# Block: 5432 (postgres) from external
```

## Backup and Recovery

### Database Backup
```bash
# SQLite backup
cp data/ado_analyzer.db data/ado_analyzer.db.backup

# PostgreSQL backup
docker-compose exec postgres pg_dump -U ado_user ado_analyzer > backup.sql
```

### Report Backup
```bash
# Backup generated reports
tar -czf reports-backup-$(date +%Y%m%d).tar.gz reports/
```

### Model Backup
```bash
# Backup LLM model (if customized)
cp gguf/llama-3.2-1b-instruct-q4_k_m.gguf model-backup.gguf
```

## Troubleshooting

### Common Issues

#### Model Loading Failures
```bash
# Check model file exists and has correct permissions
ls -la gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Check available memory
free -h

# Check Docker container logs
docker-compose logs ado-sync-analyzer
```

#### Performance Issues
```bash
# Monitor resource usage
docker stats

# Check LLM metrics
curl http://localhost:8001/metrics | grep llm_

# Analyze slow queries (PostgreSQL)
docker-compose exec postgres psql -U ado_user -d ado_analyzer -c "
SELECT query, mean_time, calls FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10;
"
```

#### Report Generation Issues
```bash
# Check report directory permissions
ls -la reports/

# Check template files
ls -la templates/reports/

# Test report generation
curl -X POST http://localhost:8000/api/reports/projects/1/generate
```

### Log Analysis
```bash
# Application logs
docker-compose logs -f ado-sync-analyzer

# Filter for errors
docker-compose logs ado-sync-analyzer | grep ERROR

# LLM-specific logs
docker-compose logs ado-sync-analyzer | grep "local_llm_engine"
```

### Performance Profiling
```bash
# Enable profiling
PROFILING_ENABLED=true

# Generate performance report
curl http://localhost:8000/debug/profile > profile.html
```

## Scaling and High Availability

### Horizontal Scaling
```bash
# Multiple application instances
docker-compose up --scale ado-sync-analyzer=3

# Load balancer configuration (nginx)
upstream ado_analyzer {
    server localhost:8000;
    server localhost:8001;
    server localhost:8002;
}
```

### Database Scaling
```bash
# PostgreSQL read replicas
# Master-slave configuration
# Connection pooling with PgBouncer
```

### Model Optimization for Scale
```bash
# Shared model storage
# Model serving with dedicated service
# Batch processing for multiple analyses
```

## Migration from V1

### Pre-migration Checklist
- [ ] Backup existing V1 database
- [ ] Download required LLM model
- [ ] Update configuration files
- [ ] Test V2 deployment in staging

### Migration Steps
```bash
# 1. Stop V1 services
docker-compose -f docker-compose-v1.yml down

# 2. Backup V1 data
cp data/ado_analyzer_v1.db data/ado_analyzer_v1.db.backup

# 3. Deploy V2
docker-compose up -d

# 4. Run migration
docker-compose exec ado-sync-analyzer python scripts/migrate.py --from-v1

# 5. Validate migration
docker-compose exec ado-sync-analyzer python scripts/test_data_migration.py
```

### Post-migration Validation
```bash
# Check data integrity
curl http://localhost:8000/api/projects

# Test LLM analysis
curl -X POST http://localhost:8000/api/stories/1/analyze

# Generate test report
curl -X POST http://localhost:8000/api/reports/projects/1/generate
```

## Support and Maintenance

### Regular Maintenance Tasks
- [ ] Monitor disk space (reports and logs)
- [ ] Update LLM model if needed
- [ ] Review and rotate logs
- [ ] Update dependencies
- [ ] Backup database and reports

### Update Procedure
```bash
# 1. Pull latest changes
git pull origin main

# 2. Update dependencies
docker-compose build --no-cache

# 3. Run migrations
docker-compose exec ado-sync-analyzer python scripts/migrate.py

# 4. Restart services
docker-compose restart
```

### Getting Help
- **Documentation**: Check docs/ directory
- **Logs**: Review application and container logs
- **Health Checks**: Use /health endpoints
- **Metrics**: Monitor Prometheus metrics
- **Issues**: Check troubleshooting guide

---

## Quick Reference

### Essential Commands
```bash
# Start services
docker-compose up -d

# Check health
curl http://localhost:8000/health

# View logs
docker-compose logs -f

# Run migration
docker-compose exec ado-sync-analyzer python scripts/migrate.py

# Generate report
curl -X POST http://localhost:8000/api/reports/projects/1/generate

# Stop services
docker-compose down
```

### Key Endpoints
- **Application**: http://localhost:8000
- **Health Check**: http://localhost:8000/health
- **API Documentation**: http://localhost:8000/docs
- **Metrics**: http://localhost:8001/metrics

### Configuration Files
- **Environment**: `.env`
- **Docker Compose**: `docker-compose.yml`
- **Application**: `app/settings/config.py`
- **Templates**: `templates/reports/`

This deployment guide provides comprehensive instructions for deploying ADO Sync Analyzer V2 with all its new features and improvements.