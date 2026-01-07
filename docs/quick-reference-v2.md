# ADO Analyzer V2 - Quick Reference

## 🚀 Quick Start

```bash
# 1. Clone and setup
git clone <repo> && cd ado-sync-analyzer-v2

# 2. Download LLM model (770MB)
mkdir -p gguf
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"

# 3. Configure
cp .env.v2.example .env
# Edit .env with your settings

# 4. Start
docker-compose up -d

# 5. Verify
curl http://localhost:8000/health
```

## 🔧 Essential Configuration

```bash
# Core V2 Settings
LLM_MODEL_PATH=./gguf/llama-3.2-1b-instruct-q4_k_m.gguf
LLM_CONTEXT_SIZE=4096
LLM_THREADS=4
REPORT_OUTPUT_DIR=./reports
EVOLUTION_COMPARISON_DAYS=30

# Database
DATABASE_URL=sqlite:///./data/ado_analyzer.db

# Azure DevOps
ADO_ORGANIZATION=your-org
ADO_PAT=your-token
```

## 📊 Key Endpoints

### Health & Status
```bash
curl http://localhost:8000/health          # General health
curl http://localhost:8000/health/llm      # LLM status
curl http://localhost:8001/metrics         # Prometheus metrics
```

### Core Operations
```bash
# Create client
curl -X POST http://localhost:8000/clients \
  -H "Content-Type: application/json" \
  -d '{"name": "Client", "organization": "org", "pat": "token"}'

# Sync data
curl -X POST http://localhost:8000/sync/clients/{client_id}

# Generate report
curl -X POST http://localhost:8000/api/reports/projects/{project_id}/generate

# Get evolution data
curl http://localhost:8000/api/evolution/projects/{project_id}
```

## 🧠 LLM Management

### Model Status
```bash
# Check model loading
curl http://localhost:8000/health/llm

# Expected response:
{
  "status": "healthy",
  "model_loaded": true,
  "model_path": "./gguf/llama-3.2-1b-instruct-q4_k_m.gguf",
  "model_size_mb": 770.27
}
```

### Performance Tuning
```bash
# CPU optimization
LLM_THREADS=$(nproc)                    # Use all CPU cores
LLM_MMAP=true                           # Enable memory mapping

# Memory optimization
LLM_CONTEXT_SIZE=2048                   # Reduce for low memory
LLM_MLOCK=true                          # Lock in memory (high RAM)

# GPU acceleration (if available)
LLM_N_GPU_LAYERS=32                     # Move layers to GPU
```

## 📄 Report Generation

### Generate Reports
```bash
# Generate HTML report
curl -X POST http://localhost:8000/api/reports/projects/1/generate

# Download report
curl http://localhost:8000/api/reports/projects/1/html > report.html

# List available reports
curl http://localhost:8000/api/reports/projects/1
```

### Report Configuration
```bash
REPORT_OUTPUT_DIR=./reports              # Output directory
REPORT_CACHE_TTL=3600                   # Cache for 1 hour
REPORT_MAX_STORIES=1000                 # Max stories per report
```

## 📈 Evolution Tracking

### Evolution Endpoints
```bash
# Project evolution metrics
curl http://localhost:8000/api/evolution/projects/1

# Story evolution timeline
curl http://localhost:8000/api/evolution/stories/1/timeline

# Evolution summary
curl "http://localhost:8000/api/evolution/projects/1?days=30"
```

### Evolution Configuration
```bash
EVOLUTION_COMPARISON_DAYS=30            # Trend analysis period
EVOLUTION_CHANGE_THRESHOLD=0.5          # Minimum change to track
EVOLUTION_MAX_HISTORY=100               # Max analyses per story
```

## 🔍 Monitoring

### Key Metrics
```bash
# LLM metrics
curl http://localhost:8001/metrics | grep llm_

# Important metrics:
# llm_model_loading_duration_seconds
# llm_inference_duration_seconds
# llm_model_memory_usage_bytes
# report_generation_duration_seconds
```

### Resource Monitoring
```bash
# Memory usage
free -h

# CPU usage
htop

# Docker stats
docker stats ado-sync-analyzer
```

## 🚨 Troubleshooting

### Common Issues

#### LLM Not Loading
```bash
# Check model file
ls -la gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Check memory
free -h  # Need ~2GB minimum

# Check logs
docker-compose logs ado-sync-analyzer | grep -i llm
```

#### Performance Issues
```bash
# Increase threads
export LLM_THREADS=$(nproc)

# Reduce context size
export LLM_CONTEXT_SIZE=2048

# Enable memory mapping
export LLM_MMAP=true
```

#### Report Generation Fails
```bash
# Check output directory
ls -la reports/

# Check templates
ls -la templates/reports/

# Test generation
curl -X POST http://localhost:8000/api/reports/projects/1/generate
```

### Debug Commands
```bash
# Test LLM loading
python -c "
import asyncio
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
asyncio.run(LocalLLMEngine().initialize())
"

# Test analysis
python test_llm_simple_validation.py

# Check database
sqlite3 data/ado_analyzer.db ".tables"
```

## 🔄 Migration from V1

### Quick Migration
```bash
# 1. Backup V1 data
cp data/ado_analyzer.db data/ado_analyzer_v1.backup

# 2. Download V2 model
mkdir -p gguf
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"

# 3. Update config
cp .env .env.v1.backup
cp .env.v2.example .env
# Edit .env with your settings

# 4. Run migration
docker-compose up -d
docker-compose exec ado-sync-analyzer python scripts/migrate.py --from-v1

# 5. Validate
curl http://localhost:8000/health
```

## 📚 Documentation Links

- **[Deployment Guide](deployment-guide-v2.md)** - Complete deployment instructions
- **[LLM Setup Guide](llm-setup-guide.md)** - Detailed LLM configuration
- **[Migration Guide](migration-guide-v2.md)** - V1 to V2 migration
- **[API Documentation](api-documentation-v2.md)** - API reference
- **[Troubleshooting Guide](troubleshooting-guide.md)** - Problem solving

## 🎯 Performance Targets

| Metric | Target | Notes |
|--------|--------|-------|
| Model Loading | < 2s | With SSD and adequate RAM |
| Analysis Time | < 30s | Per user story |
| Report Generation | < 60s | For 100 stories |
| Memory Usage | < 4GB | Including model and app |
| Throughput | > 100 analyses/hour | With optimal config |

## 🔧 Docker Commands

```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f ado-sync-analyzer

# Execute commands
docker-compose exec ado-sync-analyzer python scripts/migrate.py

# Restart services
docker-compose restart

# Stop services
docker-compose down

# Rebuild
docker-compose build --no-cache
```

## 📊 System Requirements

### Minimum
- **CPU**: 4 cores
- **RAM**: 4GB
- **Storage**: 2GB
- **OS**: Linux/macOS/Windows with Docker

### Recommended
- **CPU**: 8+ cores with AVX2
- **RAM**: 8GB+
- **Storage**: 5GB+ SSD
- **Network**: Stable internet for ADO API

### Production
- **CPU**: 16+ cores
- **RAM**: 16GB+
- **Storage**: 10GB+ NVMe SSD
- **Database**: PostgreSQL
- **Monitoring**: Prometheus + Grafana

---

This quick reference covers the essential commands and configurations for ADO Analyzer V2.