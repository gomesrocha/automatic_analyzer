# Migration Guide: ADO Analyzer V1 to V2

## Overview

This guide covers the migration from ADO Sync Analyzer V1 to V2, including breaking changes, new features, and upgrade procedures.

## Major Changes

### 1. LLM Engine Migration
**V1**: Ollama-based external service
**V2**: Local llama-cpp-python with GGUF models

#### Impact:
- ✅ **Better Performance**: Faster inference (~10-45s vs 60-120s)
- ✅ **No External Dependencies**: Self-contained deployment
- ✅ **Deterministic Results**: Temperature 0.0 for consistent analysis
- ✅ **Resource Control**: Direct memory and CPU management

#### Migration Steps:
1. Download GGUF model file: `llama-3.2-1b-instruct-q4_k_m.gguf`
2. Place in `./gguf/` directory
3. Update Docker Compose environment variables
4. Remove Ollama service from docker-compose.yml

### 2. Hierarchy Changes
**V1**: Client → Project → Epic → Story
**V2**: Client → Project → Feature → Story

#### Impact:
- ✅ **Better ADO Alignment**: Features match ADO work item types
- ✅ **Clearer Hierarchy**: More intuitive for ADO users
- ⚠️ **Breaking Change**: API endpoints updated

#### Migration Steps:
1. Database migration automatically converts Epics to Features
2. Update API calls from `/epics` to `/features`
3. Update client code to use `feature_id` instead of `epic_id`

### 3. Enhanced Analysis
**V1**: Simple overall score
**V2**: Multi-dimensional analysis with evolution tracking

#### New Analysis Dimensions:
- **SMART Analysis**: 5 criteria scoring
- **Feasibility Analysis**: 5 technical factors
- **Testability Analysis**: 5 testing factors
- **Evolution Tracking**: Version history and trends

#### Migration Steps:
- Existing analyses are preserved
- New analyses use enhanced scoring
- Evolution tracking starts from V2 deployment

### 4. API Enhancements
**V1**: Basic CRUD operations
**V2**: Comprehensive API with filtering, evolution, and reporting

#### New Endpoints:
```
GET /evolution/projects/{id}           - Project evolution metrics
GET /evolution/stories/{id}/timeline   - Story evolution timeline
POST /reports/projects/{id}/generate   - Generate reports
GET /analyses?story_id={id}           - List story analyses
```

#### Breaking Changes:
```
# V1 → V2 Endpoint Changes
GET /epics              → GET /features
GET /stories/{uuid}     → GET /stories/{int}
GET /analyses/{uuid}    → GET /analyses/{int}
```

## Pre-Migration Checklist

### System Requirements
- [ ] Docker and Docker Compose installed
- [ ] Minimum 4GB RAM for LLM model
- [ ] 2GB disk space for model and data
- [ ] Python 3.11+ if running locally

### Data Backup
- [ ] Backup existing SQLite database
- [ ] Export current analysis results
- [ ] Document custom configurations
- [ ] Save client PAT tokens

### Environment Preparation
- [ ] Download GGUF model file (1.2GB)
- [ ] Update docker-compose.yml configuration
- [ ] Prepare new environment variables
- [ ] Test resource allocation

## Migration Procedure

### Step 1: Backup Current System
```bash
# Backup database
cp data/ado_analyzer.db data/ado_analyzer_v1_backup.db

# Backup configuration
cp docker-compose.yml docker-compose.v1.yml
cp .env .env.v1
```

### Step 2: Download V2 Code
```bash
# Pull latest V2 code
git checkout v2.0.0
# or download V2 release
```

### Step 3: Setup GGUF Model
```bash
# Create gguf directory
mkdir -p gguf

# Download model (example - adjust URL)
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/microsoft/Phi-3-mini-4k-instruct-gguf/resolve/main/Phi-3-mini-4k-instruct-q4.gguf"
```

### Step 4: Update Configuration
```yaml
# docker-compose.yml - Key changes
services:
  ado-sync-analyzer:
    environment:
      # Remove Ollama settings
      # - OLLAMA_BASE_URL=http://ollama:11434
      
      # Add LLM settings
      - LLM_MODEL_PATH=/app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf
      - LLM_CONTEXT_LENGTH=4096
      - LLM_THREADS=4
      - LLM_PRELOAD_MODEL=true
    
    volumes:
      - ./gguf:/app/gguf:ro  # Mount model directory
    
    # Remove Ollama service
    # ollama:
    #   image: ollama/ollama
    #   ...
```

### Step 5: Run Migration
```bash
# Stop V1 system
docker-compose down

# Start V2 system (will auto-migrate database)
docker-compose up -d --build

# Monitor migration logs
docker-compose logs -f ado-sync-analyzer
```

### Step 6: Verify Migration
```bash
# Check system health
curl http://localhost:8003/health

# Verify data migration
curl "http://localhost:8003/projects?client_id=1"
curl "http://localhost:8003/features?project_id=1"
curl "http://localhost:8003/stories?project_id=1"

# Test new analysis
curl -X POST "http://localhost:8003/manual-sync?client_id=1"
```

## Post-Migration Tasks

### Update Client Applications
```javascript
// V1 API calls
const epics = await fetch('/api/epics?project_id=1');
const story = await fetch('/api/stories/uuid-here');

// V2 API calls
const features = await fetch('/api/features?project_id=1');
const story = await fetch('/api/stories/123');
```

### Verify New Features
```bash
# Test evolution tracking
curl "http://localhost:8003/evolution/projects/1"

# Test enhanced analysis
curl "http://localhost:8003/analyses?story_id=1"

# Test report generation (when fixed)
curl -X POST "http://localhost:8003/reports/projects/1/generate" \
  -H "Content-Type: application/json" \
  -d '{"customization": {"title": "Test Report"}}'
```

### Performance Tuning
```yaml
# Adjust LLM settings based on hardware
environment:
  - LLM_THREADS=8          # Increase for more CPU cores
  - LLM_MEMORY_LIMIT_GB=8  # Increase for more RAM
  - LLM_BATCH_SIZE=1024    # Increase for better throughput
```

## Troubleshooting

### Common Issues

#### 1. Model Loading Fails
```
ERROR: Failed to load model: No such file or directory
```
**Solution**: Verify GGUF model file exists and path is correct

#### 2. Out of Memory
```
ERROR: Cannot allocate memory for model
```
**Solution**: Reduce model size or increase container memory limits

#### 3. Greenlet Errors in Reports
```
ERROR: greenlet_spawn has not been called
```
**Status**: Known issue, use evolution and analysis endpoints instead

#### 4. Migration Fails
```
ERROR: Database migration failed
```
**Solution**: Restore backup and check logs for specific error

### Performance Issues

#### Slow Analysis
- Increase `LLM_THREADS` for more CPU cores
- Reduce `LLM_CONTEXT_LENGTH` if memory constrained
- Monitor system resources during analysis

#### High Memory Usage
- Set `LLM_MEMORY_LIMIT_GB` appropriately
- Use smaller model variant if available
- Monitor container memory limits

## Rollback Procedure

If migration fails, rollback to V1:

```bash
# Stop V2 system
docker-compose down

# Restore V1 configuration
cp docker-compose.v1.yml docker-compose.yml
cp .env.v1 .env

# Restore V1 database
cp data/ado_analyzer_v1_backup.db data/ado_analyzer.db

# Start V1 system
git checkout v1.x.x  # or restore V1 code
docker-compose up -d
```

## Feature Comparison

| Feature | V1 | V2 | Notes |
|---------|----|----|-------|
| LLM Engine | Ollama | llama-cpp | Better performance |
| Hierarchy | Epic-based | Feature-based | Breaking change |
| Analysis Depth | Basic score | Multi-dimensional | Enhanced insights |
| Evolution Tracking | None | Full history | New capability |
| Report Generation | Basic | Advanced HTML | Greenlet issue pending |
| API Endpoints | 15 | 45+ | Comprehensive coverage |
| Performance | Moderate | Fast | Local LLM advantage |
| Dependencies | External | Self-contained | Easier deployment |

## Support

### Getting Help
- Check logs: `docker-compose logs ado-sync-analyzer`
- Health endpoint: `GET /health`
- Configuration validation: `GET /config/validate`

### Known Limitations
- Report generation has greenlet issues (use evolution endpoints)
- Large models require significant RAM (4GB+ recommended)
- Initial model loading takes 30-60 seconds

### Future Improvements
- Fix report generation greenlet issues
- Add GPU acceleration support
- Implement model hot-swapping
- Add more analysis dimensions