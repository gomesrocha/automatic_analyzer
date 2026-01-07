# ADO Analyzer V2 Documentation

Welcome to the comprehensive documentation for ADO Analyzer V2. This documentation provides everything you need to deploy, configure, use, and maintain the system.

## 📚 Documentation Index

### 🚀 Getting Started

- **[Quick Reference](quick-reference-v2.md)** - Essential commands and configurations
- **[Deployment Guide](deployment-guide-v2.md)** - Complete deployment instructions
- **[LLM Setup Guide](llm-setup-guide.md)** - Local LLM configuration and optimization

### 👥 User Guides

- **[Report Generation Guide](user-guide-reports.md)** - Complete guide to generating and using reports
- **[Evolution Analysis Guide](user-guide-evolution-analysis.md)** - Understanding and using quality evolution tracking
- **[Best Practices Guide](best-practices-guide.md)** - Recommended practices for optimal results
- **[Examples and Use Cases](examples-and-use-cases.md)** - Practical examples and real-world scenarios

### 🔧 Administration

- **[API Documentation](api-documentation-v2.md)** - Complete API reference
- **[Migration Guide](migration-guide-v2.md)** - Migrating from V1 to V2
- **[Troubleshooting Guide](troubleshooting-guide.md)** - Common issues and solutions
- **[Report Filtering Customization](report-filtering-customization.md)** - Advanced report customization

### 📊 Features Overview

#### Core Features

- **Local LLM Analysis**: Autonomous analysis using llama-cpp-python
- **Feature-Based Hierarchy**: Client → Project → Feature → User Story
- **HTML Report Generation**: Rich, interactive reports with visualizations
- **Quality Evolution Tracking**: Monitor quality changes over time
- **Performance Monitoring**: Comprehensive system and LLM monitoring

#### New in V2

- 🧠 **Local LLM Engine**: No external dependencies, fully autonomous
- 🏗️ **Feature Hierarchy**: Better alignment with Azure DevOps structure
- 📄 **Rich Reports**: HTML reports with charts and interactive elements
- 📈 **Evolution Tracking**: Historical quality analysis and trends
- ⚡ **Enhanced Performance**: Optimized for speed and reliability
- 🔍 **Advanced Monitoring**: Detailed performance and health monitoring

## 🎯 Quick Navigation

### For New Users
1. Start with [Quick Reference](quick-reference-v2.md) for a rapid overview
2. Follow [Deployment Guide](deployment-guide-v2.md) for installation
3. Read [User Guide - Reports](user-guide-reports.md) to generate your first report

### For Administrators
1. Review [Deployment Guide](deployment-guide-v2.md) for production setup
2. Configure using [LLM Setup Guide](llm-setup-guide.md)
3. Implement [Best Practices](best-practices-guide.md) for optimal operation

### For Developers
1. Explore [API Documentation](api-documentation-v2.md) for integration
2. Study [Examples and Use Cases](examples-and-use-cases.md) for implementation ideas
3. Use [Troubleshooting Guide](troubleshooting-guide.md) when issues arise

### For Teams
1. Establish quality standards using [Best Practices Guide](best-practices-guide.md)
2. Learn evolution analysis with [Evolution Analysis Guide](user-guide-evolution-analysis.md)
3. Implement workflows from [Examples and Use Cases](examples-and-use-cases.md)

## 🔄 Migration from V1

If you're upgrading from ADO Analyzer V1:

1. **Read**: [Migration Guide](migration-guide-v2.md) for detailed upgrade instructions
2. **Backup**: Your existing V1 data before starting migration
3. **Test**: V2 features in a staging environment first
4. **Plan**: Downtime for production migration

### Key Migration Steps

```bash
# 1. Backup V1 data
cp data/ado_analyzer.db data/ado_analyzer_v1.backup

# 2. Download LLM model
mkdir -p gguf
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"

# 3. Update configuration
cp .env.v2.example .env
# Edit .env with your settings

# 4. Run migration
docker-compose up -d
docker-compose exec ado-sync-analyzer python scripts/migrate.py --from-v1
```

## 📋 System Requirements

### Minimum Requirements
- **CPU**: 4 cores
- **RAM**: 4GB (2GB for LLM model + 2GB for application)
- **Storage**: 2GB free space
- **OS**: Linux, macOS, or Windows with Docker

### Recommended for Production
- **CPU**: 8+ cores with AVX2 support
- **RAM**: 8GB+ for optimal performance
- **Storage**: 5GB+ SSD for better I/O performance
- **Database**: PostgreSQL for production workloads

## 🛠️ Configuration Overview

### Essential Configuration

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

### Performance Tuning

```bash
# LLM Performance
LLM_THREADS=$(nproc)                    # Use all CPU cores
LLM_MMAP=true                           # Enable memory mapping
LLM_CACHE_ENABLED=true                  # Enable response caching

# Report Performance
REPORT_CACHE_TTL=3600                   # 1-hour cache
REPORT_MAX_CONCURRENT=2                 # Limit concurrent generations

# System Performance
WORKERS=4                               # Application workers
MAX_CONNECTIONS=100                     # Database connections
```

## 🔍 Troubleshooting Quick Reference

### Common Issues

| Issue | Quick Fix | Documentation |
|-------|-----------|---------------|
| LLM not loading | Check model file exists and permissions | [LLM Setup Guide](llm-setup-guide.md) |
| Reports not generating | Verify output directory and permissions | [User Guide - Reports](user-guide-reports.md) |
| Slow performance | Increase LLM_THREADS, enable caching | [Best Practices](best-practices-guide.md) |
| Migration fails | Check V1 backup, verify configuration | [Migration Guide](migration-guide-v2.md) |
| API errors | Check health endpoints, review logs | [Troubleshooting Guide](troubleshooting-guide.md) |

### Health Check Commands

```bash
# General health
curl http://localhost:8000/health

# LLM health
curl http://localhost:8000/health/llm

# Performance monitoring
curl http://localhost:8000/health/llm/performance

# System metrics
curl http://localhost:8001/metrics
```

## 📞 Support and Community

### Getting Help

1. **Documentation**: Check relevant guides in this documentation
2. **Health Checks**: Use built-in health endpoints for diagnostics
3. **Logs**: Review application logs for detailed error information
4. **Community**: Engage with the community for shared solutions

### Reporting Issues

When reporting issues, include:

- System information (OS, Docker version, etc.)
- Configuration details (sanitized)
- Error messages and logs
- Steps to reproduce
- Expected vs actual behavior

### Contributing

We welcome contributions to improve ADO Analyzer V2:

- **Documentation**: Help improve guides and examples
- **Bug Reports**: Report issues with detailed information
- **Feature Requests**: Suggest new capabilities
- **Code Contributions**: Submit pull requests for improvements

## 📈 Performance Targets

### System Performance Goals

| Metric | Target | Notes |
|--------|--------|-------|
| Model Loading | < 2s | With SSD and adequate RAM |
| Analysis Time | < 30s | Per user story |
| Report Generation | < 60s | For 100 stories |
| Memory Usage | < 4GB | Including model and application |
| Throughput | > 100 analyses/hour | With optimal configuration |
| Uptime | > 99.5% | Production environments |

### Quality Metrics Goals

| Metric | Target | Purpose |
|--------|--------|---------|
| Average Quality Score | > 3.5 | Overall story quality |
| Improvement Rate | > 30% | Stories getting better |
| Regression Rate | < 10% | Stories getting worse |
| Analysis Coverage | > 90% | Stories with recent analysis |
| Quality Volatility | < 1.0 | Consistency in quality |

## 🔄 Version History

### V2.0.0 (Current)
- Local LLM integration with llama-cpp-python
- Feature-based hierarchy (replacing Epics)
- HTML report generation with rich visualizations
- Quality evolution tracking and analysis
- Enhanced performance monitoring
- Comprehensive API improvements

### V1.x (Legacy)
- Ollama-based analysis
- Epic-based hierarchy
- Basic reporting capabilities
- Limited evolution tracking

---

## 📖 Document Maintenance

This documentation is actively maintained and updated. Each guide includes:

- **Last Updated**: Date of most recent revision
- **Version**: Compatible system version
- **Status**: Current, deprecated, or draft

For the most current information, always refer to the latest version of the documentation.

---

**Welcome to ADO Analyzer V2!** We hope this documentation helps you get the most value from the system. If you have suggestions for improving the documentation, please let us know.