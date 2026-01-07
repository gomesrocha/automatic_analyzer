# ADO Sync Analyzer V2 - Troubleshooting Guide

## Quick Diagnostics

### System Health Check
```bash
# Check overall system health
curl http://localhost:8003/health | jq

# Check configuration validation
curl http://localhost:8003/config/validate | jq

# Check container status
docker ps
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 --tail 50
```

### Common Status Indicators
- ✅ **Healthy**: All systems operational
- ⚠️ **Warning**: Non-critical issues detected
- ❌ **Error**: Critical issues requiring attention

## Issue Categories

### 1. Container and Deployment Issues

#### Container Won't Start
**Symptoms:**
- Container exits immediately
- "No such file or directory" errors
- Port binding failures

**Diagnosis:**
```bash
docker logs sistemadeanalisedeus-ado-sync-analyzer-1
docker-compose ps
```

**Solutions:**
```bash
# Check port conflicts
netstat -tulpn | grep 8003

# Rebuild with no cache
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# Check file permissions
ls -la gguf/
chmod 644 gguf/*.gguf
```

#### Out of Memory
**Symptoms:**
- Container killed (exit code 137)
- "Cannot allocate memory" errors
- Slow performance

**Solutions:**
```yaml
# docker-compose.yml - Increase memory limits
services:
  ado-sync-analyzer:
    deploy:
      resources:
        limits:
          memory: 8G  # Increase from 6G
        reservations:
          memory: 4G  # Increase from 2G
```

### 2. LLM Model Issues

#### Model Loading Failures
**Symptoms:**
```
ERROR: Failed to load model: No such file or directory
ERROR: Model file not found at /app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf
```

**Diagnosis:**
```bash
# Check model file exists
ls -la gguf/
docker exec sistemadeanalisedeus-ado-sync-analyzer-1 ls -la /app/gguf/

# Check file size (should be ~1.2GB)
du -h gguf/*.gguf
```

**Solutions:**
```bash
# Re-download model
rm gguf/*.gguf
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf [MODEL_URL]

# Check Docker volume mount
docker-compose down
docker-compose up -d
```

#### Model Performance Issues
**Symptoms:**
- Analysis takes >60 seconds per story
- High CPU usage
- Memory warnings

**Solutions:**
```yaml
# Optimize LLM settings
environment:
  - LLM_THREADS=4          # Match CPU cores
  - LLM_CONTEXT_LENGTH=2048 # Reduce if memory constrained
  - LLM_BATCH_SIZE=512     # Reduce for less memory
  - LLM_MEMORY_LIMIT_GB=4.0 # Set appropriate limit
```

### 3. Database Issues

#### Migration Failures
**Symptoms:**
```
ERROR: Database migration failed
ERROR: Table 'features' already exists
```

**Diagnosis:**
```bash
# Check database file
ls -la data/ado_analyzer.db

# Check migration logs
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 | grep -i migration
```

**Solutions:**
```bash
# Backup and reset database
cp data/ado_analyzer.db data/ado_analyzer_backup.db
rm data/ado_analyzer.db
docker-compose restart ado-sync-analyzer

# Manual migration (if needed)
docker exec -it sistemadeanalisedeus-ado-sync-analyzer-1 python scripts/migrate.py
```

#### Database Corruption
**Symptoms:**
- SQLite errors in logs
- Data inconsistencies
- Query failures

**Solutions:**
```bash
# Check database integrity
sqlite3 data/ado_analyzer.db "PRAGMA integrity_check;"

# Repair database
sqlite3 data/ado_analyzer.db "VACUUM;"

# Restore from backup
cp data/ado_analyzer_backup.db data/ado_analyzer.db
```

### 4. API Issues

#### Endpoints Return Empty Data
**Symptoms:**
- `GET /projects` returns `[]`
- `GET /stories` returns `[]`
- No sync data visible

**Diagnosis:**
```bash
# Check if sync has run
curl "http://localhost:8003/clients/" | jq

# Check database content
docker exec sistemadeanalisedeus-ado-sync-analyzer-1 \
  python -c "
import asyncio
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

async def check():
    async for session in get_db_session():
        repo = RepositoryFactory(session)
        clients = await repo.client_repository().list_all()
        print(f'Clients: {len(clients)}')
        if clients:
            projects = await repo.project_repository().get_by_client(clients[0].id)
            print(f'Projects: {len(projects)}')
        break

asyncio.run(check())
"
```

**Solutions:**
```bash
# Run manual sync
curl -X POST "http://localhost:8003/manual-sync?client_id=1"

# Check client configuration
curl "http://localhost:8003/clients/1" | jq
```

#### Greenlet Errors
**Symptoms:**
```
ERROR: greenlet_spawn has not been called; can't call await_only() here
```

**Affected Endpoints:**
- `POST /reports/projects/{id}/generate`

**Workaround:**
```bash
# Use alternative endpoints
curl "http://localhost:8003/evolution/projects/1" | jq
curl "http://localhost:8003/analyses?story_id=1" | jq
```

### 5. Azure DevOps Integration Issues

#### Authentication Failures
**Symptoms:**
```
ERROR: 401 Unauthorized
ERROR: Invalid PAT token
```

**Diagnosis:**
```bash
# Test PAT manually
curl -u ":YOUR_PAT_TOKEN" \
  "https://dev.azure.com/YOUR_ORG/_apis/projects?api-version=7.1"
```

**Solutions:**
```bash
# Update client PAT
curl -X PUT "http://localhost:8003/clients/1" \
  -H "Content-Type: application/json" \
  -d '{"pat": "new-pat-token"}'

# Check PAT permissions (needs: Work Items Read, Project Read)
```

#### Sync Failures
**Symptoms:**
- Sync returns 0 stories processed
- Connection timeouts
- Rate limiting errors

**Diagnosis:**
```bash
# Check sync logs
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 | grep -i sync

# Test ADO connectivity
curl -X POST "http://localhost:8003/manual-sync?client_id=1" | jq
```

**Solutions:**
```bash
# Increase timeout settings
# In docker-compose.yml:
environment:
  - HTTP_TIMEOUT_SECONDS=300  # Increase from 120

# Check ADO service status
curl "https://status.dev.azure.com/"
```

### 6. Analysis Issues

#### No Analyses Generated
**Symptoms:**
- Stories have `analysis_overall: null`
- Analysis count remains 0
- LLM not processing stories

**Diagnosis:**
```bash
# Check LLM status
curl "http://localhost:8003/health" | jq '.checks'

# Check analysis logs
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 | grep -i analysis
```

**Solutions:**
```bash
# Trigger reanalysis
curl -X POST "http://localhost:8003/clients/reanalyze-stories" \
  -H "Content-Type: application/json" \
  -d '{"client_id": 1, "force_reanalysis": true, "limit": 10}'

# Check story content
curl "http://localhost:8003/stories/1" | jq
```

#### Analysis Quality Issues
**Symptoms:**
- All scores are the same
- Unrealistic score distributions
- Analysis text is generic

**Solutions:**
```yaml
# Adjust LLM parameters
environment:
  - LLM_TEMPERATURE=0.1    # Add slight randomness
  - LLM_CONTEXT_LENGTH=4096 # Ensure full context
```

## Performance Optimization

### Resource Monitoring
```bash
# Monitor container resources
docker stats sistemadeanalisedeus-ado-sync-analyzer-1

# Check disk usage
df -h
du -sh data/ gguf/ reports/

# Monitor memory usage
free -h
```

### Optimization Settings
```yaml
# High-performance configuration
environment:
  # LLM Optimization
  - LLM_THREADS=8
  - LLM_BATCH_SIZE=1024
  - LLM_MEMORY_LIMIT_GB=8.0
  - LLM_PRELOAD_MODEL=true
  
  # Cache Optimization
  - CACHE_ENABLED=true
  - CACHE_MAX_SIZE_MB=512
  - CACHE_DEFAULT_TTL_SECONDS=7200
  
  # Background Tasks
  - BACKGROUND_TASKS_MAX_CONCURRENT=10
  - SYNC_BATCH_SIZE=50

deploy:
  resources:
    limits:
      memory: 12G
      cpus: '8.0'
```

## Monitoring and Alerting

### Key Metrics to Monitor
```bash
# System health
curl "http://localhost:8003/metrics" | grep -E "(health|error|duration)"

# Analysis performance
curl "http://localhost:8003/metrics" | grep -E "(analysis|llm)"

# Sync statistics
curl "http://localhost:8003/metrics" | grep -E "(sync|stories)"
```

### Log Analysis
```bash
# Error patterns
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 2>&1 | grep -i error

# Performance patterns
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 2>&1 | grep -E "(duration|seconds|ms)"

# Analysis patterns
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 2>&1 | grep -E "(analysis|score|llm)"
```

## Recovery Procedures

### Complete System Reset
```bash
# 1. Stop system
docker-compose down

# 2. Backup data
cp -r data/ data_backup_$(date +%Y%m%d_%H%M%S)/

# 3. Clean containers and images
docker system prune -a

# 4. Rebuild and restart
docker-compose build --no-cache
docker-compose up -d

# 5. Verify health
curl "http://localhost:8003/health"
```

### Data Recovery
```bash
# Restore from backup
docker-compose down
cp data_backup_YYYYMMDD_HHMMSS/ado_analyzer.db data/
docker-compose up -d

# Resync specific client
curl -X POST "http://localhost:8003/manual-sync?client_id=1"
```

## Getting Support

### Information to Collect
```bash
# System information
docker --version
docker-compose --version
uname -a
free -h
df -h

# Application logs
docker logs sistemadeanalisedeus-ado-sync-analyzer-1 --tail 100 > logs.txt

# Configuration
cat docker-compose.yml > config.txt
curl "http://localhost:8003/health" > health.json
curl "http://localhost:8003/config/validate" > validation.json

# Database stats
ls -la data/
sqlite3 data/ado_analyzer.db "SELECT name FROM sqlite_master WHERE type='table';"
```

### Common Solutions Summary

| Issue | Quick Fix | Full Solution |
|-------|-----------|---------------|
| Container won't start | `docker-compose restart` | Check logs, rebuild |
| Model not loading | Check file exists | Re-download model |
| No data in API | Run manual sync | Check ADO connection |
| Greenlet errors | Use evolution endpoints | Wait for fix |
| Out of memory | Increase limits | Optimize settings |
| Slow analysis | Reduce batch size | Tune LLM params |
| Database errors | Restart container | Check integrity |
| Sync failures | Check PAT token | Update credentials |

### Emergency Contacts
- Check GitHub issues for known problems
- Review documentation for configuration
- Monitor system resources during operation