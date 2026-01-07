"""Local LLM Engine using llama-cpp-python for analysis generation."""

import logging
import time
import psutil
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from app.domain.exceptions import OllamaClientError, OllamaModelError
from app.infrastructure.observability.metrics import MetricsCollector
from app.settings.config import settings

logger = logging.getLogger(__name__)


class LLMConfig(BaseModel):
    """Configuration for Local LLM Engine."""
    model_path: str
    context_length: int = 4096
    threads: int = 4
    temperature: float = 0.0
    max_tokens: int = 1000
    cache_enabled: bool = True


class LLMResponse(BaseModel):
    """Response from Local LLM Engine."""
    text: str
    model_path: str
    processing_time_ms: int
    tokens_generated: int
    context_length_used: int


class LocalLLMEngine:
    """Local LLM Engine using llama-cpp-python."""
    
    def __init__(self, config: Optional[LLMConfig] = None):
        """Initialize Local LLM Engine."""
        self.config = config or LLMConfig(
            model_path=settings.llm_model_path,
            context_length=settings.llm_context_length,
            threads=settings.llm_threads,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            cache_enabled=settings.llm_cache_enabled
        )
        self._model = None
        self._model_loaded = False
        self._load_start_time = None
        
        logger.info(
            "Initializing Local LLM Engine",
            extra={
                "model_path": self.config.model_path,
                "context_length": self.config.context_length,
                "threads": self.config.threads,
                "cache_enabled": self.config.cache_enabled
            }
        )
    
    async def initialize(self) -> None:
        """Load model into memory."""
        if self._model_loaded and self.config.cache_enabled:
            logger.debug("Model already loaded and cached")
            return
        
        model_path = Path(self.config.model_path)
        if not model_path.exists():
            raise OllamaModelError(
                f"Model file not found: {self.config.model_path}. "
                f"Please download a GGUF model file to this location."
            )
        
        try:
            from llama_cpp import Llama
            
            logger.info(
                "Loading local LLM model",
                extra={
                    "model_path": self.config.model_path,
                    "file_size_mb": round(model_path.stat().st_size / (1024 * 1024), 2)
                }
            )
            
            # Track model loading time with metrics
            with MetricsCollector.time_llm_model_loading(self.config.model_path):
                self._load_start_time = time.time()
                
                # Get memory usage before loading
                process = psutil.Process()
                memory_before = process.memory_info().rss
                
                self._model = Llama(
                    model_path=str(model_path),
                    n_ctx=self.config.context_length,
                    n_threads=self.config.threads,
                    verbose=False,
                    # Optimize for analysis tasks
                    use_mmap=True,
                    use_mlock=False,
                    n_gpu_layers=0,  # CPU only for now
                )
                
                # Calculate memory usage after loading
                memory_after = process.memory_info().rss
                model_memory_usage = memory_after - memory_before
                
                # Record memory usage metrics
                MetricsCollector.set_llm_model_memory_usage(
                    self.config.model_path, 
                    model_memory_usage
                )
            
            load_time = time.time() - self._load_start_time
            self._model_loaded = True
            
            # Set model health status
            MetricsCollector.set_llm_model_health(self.config.model_path, True)
            
            logger.info(
                "Local LLM model loaded successfully",
                extra={
                    "load_time_seconds": round(load_time, 2),
                    "context_length": self.config.context_length,
                    "threads": self.config.threads,
                    "memory_usage_mb": round(model_memory_usage / (1024 * 1024), 2)
                }
            )
            
        except ImportError as e:
            raise OllamaModelError(
                f"llama-cpp-python not available: {e}. "
                f"Please install with: pip install llama-cpp-python"
            )
        except Exception as e:
            # Set model health to unhealthy
            MetricsCollector.set_llm_model_health(self.config.model_path, False)
            
            logger.error(
                "Failed to load local LLM model",
                extra={
                    "error": str(e),
                    "model_path": self.config.model_path
                }
            )
            raise OllamaModelError(f"Failed to load model: {e}")
    
    async def generate_analysis(
        self,
        prompt: str,
        max_tokens: Optional[int] = None
    ) -> LLMResponse:
        """Generate analysis using local LLM."""
        if not self._model_loaded or self._model is None:
            await self.initialize()
        
        max_tokens = max_tokens or self.config.max_tokens
        
        logger.debug(
            "Generating analysis with local LLM",
            extra={
                "prompt_length": len(prompt),
                "max_tokens": max_tokens,
                "temperature": self.config.temperature
            }
        )
        
        # Record context length and temperature metrics
        MetricsCollector.record_llm_context_length(self.config.model_path, len(prompt))
        MetricsCollector.record_llm_temperature(self.config.model_path, self.config.temperature)
        
        # Track inference with comprehensive metrics
        try:
            with MetricsCollector.track_llm_inference(self.config.model_path, len(prompt)):
                start_time = time.time()
                
                response = self._model(
                    prompt,
                    max_tokens=max_tokens,
                    temperature=self.config.temperature,
                    top_p=1.0,
                    echo=False,
                    stop=["</analysis>", "\n\n---", "Human:", "Assistant:"]
                )
                
                processing_time_ms = int((time.time() - start_time) * 1000)
                
                # Extract response text
                response_text = response['choices'][0]['text'].strip()
                
                # Get token information
                tokens_generated = response['usage'].get('completion_tokens', 0)
                context_used = response['usage'].get('prompt_tokens', 0)
                
                # Record token usage metrics
                MetricsCollector.record_llm_tokens(
                    self.config.model_path, 
                    context_used, 
                    tokens_generated
                )
                
                logger.info(
                    "Analysis generated successfully",
                    extra={
                        "processing_time_ms": processing_time_ms,
                        "tokens_generated": tokens_generated,
                        "context_used": context_used,
                        "response_length": len(response_text)
                    }
                )
                
                return LLMResponse(
                    text=response_text,
                    model_path=self.config.model_path,
                    processing_time_ms=processing_time_ms,
                    tokens_generated=tokens_generated,
                    context_length_used=context_used
                )
                
        except Exception as e:
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            logger.error(
                "Failed to generate analysis",
                extra={
                    "error": str(e),
                    "processing_time_ms": processing_time_ms,
                    "prompt_length": len(prompt)
                }
            )
            
            raise OllamaClientError(f"Analysis generation failed: {e}")
    
    async def health_check(self) -> bool:
        """Check if local LLM is healthy and ready."""
        try:
            if not self._model_loaded:
                await self.initialize()
            
            # Test with a simple prompt
            test_prompt = "Test prompt for health check. Respond with 'OK'."
            response = await self.generate_analysis(test_prompt, max_tokens=10)
            
            is_healthy = len(response.text) > 0
            
            # Update health status metric
            MetricsCollector.set_llm_model_health(self.config.model_path, is_healthy)
            
            logger.debug(
                "Local LLM health check completed",
                extra={
                    "healthy": is_healthy,
                    "response_length": len(response.text),
                    "processing_time_ms": response.processing_time_ms
                }
            )
            
            return is_healthy
            
        except Exception as e:
            # Update health status metric to unhealthy
            MetricsCollector.set_llm_model_health(self.config.model_path, False)
            
            logger.warning(
                "Local LLM health check failed",
                extra={"error": str(e)}
            )
            return False
    
    def get_model_info(self) -> dict:
        """Get information about the loaded model."""
        model_path = Path(self.config.model_path)
        
        info = {
            "model_path": self.config.model_path,
            "model_exists": model_path.exists(),
            "model_loaded": self._model_loaded,
            "config": self.config.model_dump()
        }
        
        if model_path.exists():
            stat = model_path.stat()
            info.update({
                "file_size_mb": round(stat.st_size / (1024 * 1024), 2),
                "modified_time": stat.st_mtime
            })
        
        if self._load_start_time and self._model_loaded:
            info["load_time_seconds"] = round(
                time.time() - self._load_start_time, 2
            )
        
        return info
    
    async def cleanup(self) -> None:
        """Clean up resources."""
        if self._model is not None:
            logger.info("Cleaning up local LLM resources")
            # llama-cpp-python handles cleanup automatically
            self._model = None
            self._model_loaded = False
    
    def __del__(self):
        """Destructor to ensure cleanup."""
        if self._model is not None:
            logger.debug("Local LLM engine destructor called")


# Global instance for dependency injection
_local_llm_engine: Optional[LocalLLMEngine] = None


def get_local_llm_engine() -> LocalLLMEngine:
    """Get or create global LocalLLMEngine instance."""
    global _local_llm_engine
    
    if _local_llm_engine is None:
        _local_llm_engine = LocalLLMEngine()
    
    return _local_llm_engine


async def initialize_local_llm() -> None:
    """Initialize the global LocalLLMEngine instance."""
    engine = get_local_llm_engine()
    await engine.initialize()


async def cleanup_local_llm() -> None:
    """Cleanup the global LocalLLMEngine instance."""
    global _local_llm_engine
    
    if _local_llm_engine is not None:
        await _local_llm_engine.cleanup()
        _local_llm_engine = None