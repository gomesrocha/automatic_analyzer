# Local LLM Setup Guide - ADO Analyzer V2

## Overview

ADO Analyzer V2 uses a local Large Language Model (LLM) for autonomous operation without external dependencies. This guide covers the setup, configuration, and optimization of the local LLM integration using llama-cpp-python.

## Model Requirements

### Supported Models

#### Primary Model (Recommended)
- **Name**: Llama-3.2-1B-Instruct-Q4_K_M
- **File**: `llama-3.2-1b-instruct-q4_k_m.gguf`
- **Size**: 770 MB
- **Quantization**: Q4_K_M (good balance of quality and performance)
- **Context Length**: 131,072 tokens (using 4,096 for performance)

#### Alternative Models
- **Llama-3.2-3B-Instruct-Q4_K_M**: Higher quality, requires more resources (2GB)
- **Llama-3.1-8B-Instruct-Q4_K_M**: Best quality, requires significant resources (4.9GB)

### Model Selection Criteria
- **Quality**: Analysis accuracy and consistency
- **Performance**: Inference speed and resource usage
- **Size**: Storage and memory requirements
- **Compatibility**: GGUF format with llama-cpp-python

## Installation and Setup

### Step 1: Download Model

#### Option A: Direct Download (Recommended)
```bash
# Create model directory
mkdir -p gguf

# Download primary model
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"

# Verify download
ls -lh gguf/
# Should show: 770M llama-3.2-1b-instruct-q4_k_m.gguf
```

#### Option B: Using Hugging Face CLI
```bash
# Install Hugging Face CLI
pip install huggingface_hub[cli]

# Download model
huggingface-cli download bartowski/Llama-3.2-1B-Instruct-GGUF \
  Llama-3.2-1B-Instruct-Q4_K_M.gguf \
  --local-dir gguf \
  --local-dir-use-symlinks False

# Rename for consistency
mv gguf/Llama-3.2-1B-Instruct-Q4_K_M.gguf gguf/llama-3.2-1b-instruct-q4_k_m.gguf
```

#### Option C: Alternative Sources
```bash
# From Ollama (if available)
ollama pull llama3.2:1b
ollama show llama3.2:1b --modelfile > modelfile
# Extract GGUF path from modelfile

# From other GGUF repositories
# Check: https://huggingface.co/models?library=gguf&sort=downloads
```

### Step 2: Verify Model Integrity
```bash
# Check file size (should be ~770MB)
stat gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Calculate checksum (optional)
sha256sum gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Test model loading
python -c "
from llama_cpp import Llama
llm = Llama(model_path='gguf/llama-3.2-1b-instruct-q4_k_m.gguf', verbose=False)
print('Model loaded successfully')
"
```

### Step 3: Configure Application
```bash
# Set model path in environment
export LLM_MODEL_PATH=./gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Or in .env file
echo "LLM_MODEL_PATH=./gguf/llama-3.2-1b-instruct-q4_k_m.gguf" >> .env
```

## Configuration Options

### Basic Configuration
```bash
# Model file path
LLM_MODEL_PATH=./gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Context window size (balance between quality and performance)
LLM_CONTEXT_SIZE=4096                   # Default: 4096, Max: 131072

# CPU threads for inference
LLM_THREADS=4                           # Default: 4, Recommended: CPU cores

# Temperature for deterministic analysis
LLM_TEMPERATURE=0.0                     # Default: 0.0 (deterministic)

# Maximum tokens per response
LLM_MAX_TOKENS=1000                     # Default: 1000
```

### Advanced Configuration
```bash
# Memory management
LLM_MMAP=true                           # Memory mapping (faster loading)
LLM_MLOCK=false                         # Lock model in memory (high memory usage)

# GPU acceleration (if available)
LLM_N_GPU_LAYERS=0                      # Number of layers on GPU (0 = CPU only)

# Batch processing
LLM_N_BATCH=512                         # Batch size for processing

# Cache settings
LLM_CACHE_ENABLED=true                  # Enable response caching
LLM_CACHE_SIZE=1000                     # Number of cached responses
```

### Performance Tuning
```bash
# For high-performance systems
LLM_THREADS=8                           # Use more CPU cores
LLM_CONTEXT_SIZE=8192                   # Larger context for complex stories
LLM_MLOCK=true                          # Lock model in memory

# For resource-constrained systems
LLM_THREADS=2                           # Fewer CPU cores
LLM_CONTEXT_SIZE=2048                   # Smaller context
LLM_N_BATCH=256                         # Smaller batch size
```

## Performance Optimization

### CPU Optimization

#### Thread Configuration
```bash
# Optimal thread count (usually equals CPU cores)
nproc                                   # Check available cores
export LLM_THREADS=$(nproc)            # Use all cores

# For shared systems, use fewer threads
export LLM_THREADS=$(($(nproc) / 2))   # Use half the cores
```

#### CPU Features
```bash
# Check CPU features
lscpu | grep -E "(avx|avx2|fma)"

# AVX2 support improves performance significantly
# FMA support provides additional acceleration
```

### Memory Optimization

#### Memory Requirements
```bash
# Minimum memory calculation
# Model size + Context buffer + Application overhead
# 770MB + (4096 * 4 bytes * 2) + 500MB ≈ 1.3GB minimum

# Check available memory
free -h

# Monitor memory usage during operation
watch -n 1 'free -h && ps aux | grep llama'
```

#### Memory Mapping
```bash
# Enable memory mapping for faster loading
LLM_MMAP=true

# For systems with abundant RAM, lock model in memory
LLM_MLOCK=true                          # Prevents swapping
```

### Storage Optimization

#### Model Storage
```bash
# Use SSD for better loading performance
# Place model on fastest available storage

# For Docker, use bind mount for model directory
volumes:
  - ./gguf:/app/gguf:ro                 # Read-only mount
```

#### Cache Storage
```bash
# Configure cache directory
LLM_CACHE_DIR=./cache/llm

# Monitor cache usage
du -sh cache/llm/
```

## GPU Acceleration (Optional)

### NVIDIA GPU Setup
```bash
# Check GPU availability
nvidia-smi

# Install CUDA-enabled llama-cpp-python
pip uninstall llama-cpp-python
CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python

# Configure GPU layers
LLM_N_GPU_LAYERS=32                     # Move layers to GPU
```

### Docker GPU Support
```dockerfile
# Use NVIDIA base image
FROM nvidia/cuda:11.8-devel-ubuntu22.04

# Install CUDA-enabled dependencies
RUN CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python
```

```yaml
# docker-compose.yml with GPU support
services:
  ado-sync-analyzer:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

## Monitoring and Diagnostics

### Health Checks
```bash
# Check LLM health
curl http://localhost:8000/health/llm

# Expected response:
{
  "status": "healthy",
  "model_loaded": true,
  "model_path": "./gguf/llama-3.2-1b-instruct-q4_k_m.gguf",
  "model_size_mb": 770.27,
  "context_size": 4096,
  "threads": 4
}
```

### Performance Metrics
```bash
# LLM-specific metrics
curl http://localhost:8001/metrics | grep llm_

# Key metrics to monitor:
# llm_model_loading_duration_seconds    - Model loading time
# llm_inference_duration_seconds        - Analysis time per request
# llm_model_memory_usage_bytes          - Memory usage
# llm_inference_tokens                  - Tokens generated
# llm_concurrent_requests               - Concurrent request count
```

### Diagnostic Commands
```bash
# Test model loading
python -c "
import asyncio
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine

async def test():
    engine = LocalLLMEngine()
    await engine.initialize()
    info = engine.get_model_info()
    print(f'Model loaded: {info[\"model_loaded\"]}')
    print(f'Model size: {info[\"file_size_mb\"]} MB')

asyncio.run(test())
"

# Test inference
python -c "
import asyncio
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine

async def test():
    engine = LocalLLMEngine()
    await engine.initialize()
    response = await engine.generate_analysis('Test prompt', max_tokens=50)
    print(f'Response: {response.text[:100]}...')
    print(f'Tokens: {response.tokens_generated}')
    print(f'Time: {response.processing_time_ms}ms')

asyncio.run(test())
"
```

## Troubleshooting

### Common Issues

#### Model Loading Failures
```bash
# Issue: Model file not found
# Solution: Verify file path and permissions
ls -la gguf/llama-3.2-1b-instruct-q4_k_m.gguf
chmod 644 gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Issue: Insufficient memory
# Solution: Check available RAM and reduce context size
free -h
export LLM_CONTEXT_SIZE=2048

# Issue: Corrupted model file
# Solution: Re-download model
rm gguf/llama-3.2-1b-instruct-q4_k_m.gguf
# Re-download using steps above
```

#### Performance Issues
```bash
# Issue: Slow inference
# Solutions:
# 1. Increase thread count
export LLM_THREADS=$(nproc)

# 2. Enable memory mapping
export LLM_MMAP=true

# 3. Reduce context size
export LLM_CONTEXT_SIZE=2048

# 4. Use GPU acceleration (if available)
export LLM_N_GPU_LAYERS=32
```

#### Memory Issues
```bash
# Issue: Out of memory errors
# Solutions:
# 1. Reduce context size
export LLM_CONTEXT_SIZE=2048

# 2. Disable memory locking
export LLM_MLOCK=false

# 3. Use smaller model
# Download llama-3.2-1b instead of 3b variant

# 4. Increase system swap
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Debugging Tools

#### Verbose Logging
```bash
# Enable debug logging
export LOG_LEVEL=DEBUG

# LLM-specific logging
export LLAMA_CPP_VERBOSE=1

# Check logs
docker-compose logs -f ado-sync-analyzer | grep -i llm
```

#### Performance Profiling
```bash
# Profile model loading
time python -c "
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
import asyncio
asyncio.run(LocalLLMEngine().initialize())
"

# Profile inference
time python -c "
import asyncio
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine

async def test():
    engine = LocalLLMEngine()
    await engine.initialize()
    await engine.generate_analysis('Test prompt')

asyncio.run(test())
"
```

#### Resource Monitoring
```bash
# Monitor during operation
htop                                    # CPU and memory usage
iotop                                   # Disk I/O
nvidia-smi -l 1                        # GPU usage (if applicable)

# Docker resource monitoring
docker stats ado-sync-analyzer
```

## Model Customization

### Fine-tuning (Advanced)
```bash
# For custom analysis requirements, consider:
# 1. Fine-tuning on domain-specific data
# 2. Using larger models for better quality
# 3. Custom prompt engineering
# 4. Model quantization optimization
```

### Alternative Models
```bash
# Test different models for your use case
# Download alternative model
wget -O gguf/llama-3.2-3b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf"

# Update configuration
export LLM_MODEL_PATH=./gguf/llama-3.2-3b-instruct-q4_k_m.gguf

# Test performance and quality
python test_llm_simple_validation.py
```

## Security Considerations

### Model Security
```bash
# Verify model integrity
sha256sum gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Use read-only permissions
chmod 444 gguf/llama-3.2-1b-instruct-q4_k_m.gguf

# Secure model storage
# Store models in secure, backed-up location
# Use encrypted storage if required
```

### Network Security
```bash
# Local LLM doesn't require network access
# Block outbound connections if needed
# Model runs entirely offline
```

## Best Practices

### Production Deployment
1. **Resource Planning**: Ensure adequate CPU, memory, and storage
2. **Monitoring**: Set up comprehensive monitoring and alerting
3. **Backup**: Backup model files and configuration
4. **Testing**: Thoroughly test performance and quality
5. **Documentation**: Document configuration and customizations

### Performance Optimization
1. **Hardware**: Use modern CPUs with AVX2 support
2. **Memory**: Provide adequate RAM for model and context
3. **Storage**: Use SSD for model storage
4. **Configuration**: Tune parameters for your workload
5. **Monitoring**: Continuously monitor and optimize

### Maintenance
1. **Updates**: Keep llama-cpp-python updated
2. **Models**: Evaluate new model releases
3. **Configuration**: Review and optimize settings
4. **Monitoring**: Track performance trends
5. **Backup**: Regular backup of models and config

---

This guide provides comprehensive instructions for setting up and optimizing the local LLM integration in ADO Analyzer V2.