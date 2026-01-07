"""Ollama HTTP client for AI analysis generation."""

import logging
from typing import Optional

import httpx
from pydantic import BaseModel

from app.domain.exceptions import OllamaClientError, OllamaModelError, OllamaTimeoutError
from app.settings.config import settings

logger = logging.getLogger(__name__)


class OllamaRequest(BaseModel):
    """Request model for Ollama API."""
    model: str
    prompt: str
    stream: bool = False
    options: dict = {}


class OllamaResponse(BaseModel):
    """Response model from Ollama API."""
    model: str
    created_at: str
    response: str
    done: bool
    context: Optional[list] = None
    total_duration: Optional[int] = None
    load_duration: Optional[int] = None
    prompt_eval_count: Optional[int] = None
    prompt_eval_duration: Optional[int] = None
    eval_count: Optional[int] = None
    eval_duration: Optional[int] = None


class OllamaClient:
    """HTTP client for Ollama API."""
    
    def __init__(
        self,
        base_url: str = None,
        timeout_seconds: int = None
    ):
        self.base_url = base_url or settings.ollama_base_url
        self.timeout_seconds = timeout_seconds or settings.http_timeout_seconds
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(self.timeout_seconds),
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
    
    async def _make_request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> httpx.Response:
        """Make HTTP request with error handling."""
        if not self._client:
            raise RuntimeError("OllamaClient must be used as async context manager")
        
        url = f"{endpoint}"
        
        try:
            logger.debug(
                f"Ollama API request: {method} {url}",
                extra={
                    "method": method,
                    "url": url,
                    "timeout": self.timeout_seconds
                }
            )
            
            response = await self._client.request(method=method, url=url, **kwargs)
            
            logger.debug(
                f"Ollama API response: {response.status_code}",
                extra={
                    "status_code": response.status_code,
                    "response_size": len(response.content)
                }
            )
            
            # Handle different error status codes
            if response.status_code == 404:
                raise OllamaModelError(
                    "Model not found or Ollama service unavailable",
                    status_code=response.status_code,
                    response_body=response.text
                )
            elif response.status_code >= 500:
                raise OllamaClientError(
                    f"Ollama server error: {response.status_code}",
                    status_code=response.status_code,
                    response_body=response.text
                )
            elif response.status_code >= 400:
                raise OllamaClientError(
                    f"Ollama client error: {response.status_code}",
                    status_code=response.status_code,
                    response_body=response.text
                )
            
            return response
            
        except httpx.TimeoutException as e:
            raise OllamaTimeoutError(f"Request timeout: {e}")
        except httpx.RequestError as e:
            raise OllamaClientError(f"Request error: {e}")
    
    async def generate(
        self,
        model: str,
        prompt: str,
        temperature: float = 0.0,
        stream: bool = False
    ) -> OllamaResponse:
        """Generate text using Ollama model."""
        request_data = OllamaRequest(
            model=model,
            prompt=prompt,
            stream=stream,
            options={
                "temperature": temperature,
                "top_p": 1.0,
                "top_k": 40,
                "repeat_penalty": 1.1,
            }
        )
        
        logger.info(
            f"Generating analysis with model {model}",
            extra={
                "model": model,
                "prompt_length": len(prompt),
                "temperature": temperature,
                "stream": stream
            }
        )
        
        response = await self._make_request(
            "POST",
            "/api/generate",
            json=request_data.model_dump()
        )
        
        try:
            response_data = response.json()
            ollama_response = OllamaResponse(**response_data)
            
            logger.info(
                f"Analysis generated successfully",
                extra={
                    "model": ollama_response.model,
                    "response_length": len(ollama_response.response),
                    "total_duration": ollama_response.total_duration,
                    "eval_count": ollama_response.eval_count
                }
            )
            
            return ollama_response
            
        except Exception as e:
            logger.error(
                f"Failed to parse Ollama response: {e}",
                extra={
                    "error": str(e),
                    "response_text": response.text[:500]  # First 500 chars for debugging
                }
            )
            raise OllamaClientError(f"Failed to parse response: {e}")
    
    async def list_models(self) -> list:
        """List available models."""
        response = await self._make_request("GET", "/api/tags")
        
        try:
            data = response.json()
            models = data.get("models", [])
            
            logger.info(
                f"Retrieved {len(models)} available models",
                extra={"model_count": len(models)}
            )
            
            return models
            
        except Exception as e:
            logger.error(f"Failed to parse models response: {e}")
            raise OllamaClientError(f"Failed to parse models response: {e}")
    
    async def check_model_availability(self, model: str) -> bool:
        """Check if a model is available."""
        try:
            models = await self.list_models()
            available_models = [m.get("name", "") for m in models]
            
            is_available = model in available_models
            
            logger.debug(
                f"Model {model} availability: {is_available}",
                extra={
                    "model": model,
                    "available": is_available,
                    "available_models": available_models
                }
            )
            
            return is_available
            
        except Exception as e:
            logger.warning(
                f"Failed to check model availability for {model}: {e}",
                extra={"model": model, "error": str(e)}
            )
            return False
    
    async def health_check(self) -> bool:
        """Check if Ollama service is healthy."""
        try:
            await self.list_models()
            return True
        except Exception as e:
            logger.warning(
                f"Ollama health check failed: {e}",
                extra={"error": str(e)}
            )
            return False