"""Resilience patterns: retry logic and circuit breaker."""

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, Optional, Type, TypeVar, Union

from app.domain.exceptions import (
    AdoRateLimitError,
    CircuitBreakerOpenError,
    RetryExhaustedError,
)
from app.domain.value_objects import RetryConfig

logger = logging.getLogger(__name__)

T = TypeVar('T')


class CircuitBreakerState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker."""
    failure_threshold: int = 5
    recovery_timeout: int = 60  # seconds
    expected_exception: Type[Exception] = Exception


class CircuitBreaker:
    """Circuit breaker implementation."""
    
    def __init__(self, config: CircuitBreakerConfig, name: str = "default"):
        self.config = config
        self.name = name
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.success_count = 0
    
    def _should_attempt_reset(self) -> bool:
        """Check if circuit breaker should attempt to reset."""
        if self.state != CircuitBreakerState.OPEN:
            return False
        
        if self.last_failure_time is None:
            return True
        
        return time.time() - self.last_failure_time >= self.config.recovery_timeout
    
    def _on_success(self):
        """Handle successful operation."""
        self.failure_count = 0
        self.success_count += 1
        
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.state = CircuitBreakerState.CLOSED
            logger.info(
                f"Circuit breaker '{self.name}' reset to CLOSED",
                extra={"circuit_breaker": self.name, "state": self.state.value}
            )
    
    def _on_failure(self, exception: Exception):
        """Handle failed operation."""
        if not isinstance(exception, self.config.expected_exception):
            return
        
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.config.failure_threshold:
            self.state = CircuitBreakerState.OPEN
            logger.warning(
                f"Circuit breaker '{self.name}' opened due to {self.failure_count} failures",
                extra={
                    "circuit_breaker": self.name,
                    "state": self.state.value,
                    "failure_count": self.failure_count
                }
            )
    
    async def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """Execute function with circuit breaker protection."""
        if self.state == CircuitBreakerState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitBreakerState.HALF_OPEN
                logger.info(
                    f"Circuit breaker '{self.name}' attempting reset (HALF_OPEN)",
                    extra={"circuit_breaker": self.name, "state": self.state.value}
                )
            else:
                raise CircuitBreakerOpenError(self.name, self.failure_count)
        
        try:
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            self._on_success()
            return result
            
        except Exception as e:
            self._on_failure(e)
            raise


class RetryHandler:
    """Handles retry logic with exponential backoff and jitter."""
    
    def __init__(self, config: RetryConfig):
        self.config = config
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate delay for retry attempt with exponential backoff and jitter."""
        base_delay = self.config.base_delay_ms / 1000.0  # Convert to seconds
        exponential_delay = base_delay * (self.config.exponential_base ** (attempt - 1))
        
        # Cap at max delay
        max_delay = self.config.max_delay_ms / 1000.0
        delay = min(exponential_delay, max_delay)
        
        # Add jitter
        jitter = (random.random() * self.config.jitter_ms) / 1000.0
        return delay + jitter
    
    def _should_retry(self, exception: Exception, attempt: int) -> bool:
        """Determine if operation should be retried."""
        if attempt >= self.config.max_attempts:
            return False
        
        # Always retry on rate limit errors (with appropriate delay)
        if isinstance(exception, AdoRateLimitError):
            return True
        
        # Retry on temporary failures (5xx errors, timeouts, network issues)
        retryable_exceptions = (
            ConnectionError,
            TimeoutError,
            OSError,  # Network-related errors
        )
        
        # Check if it's a retryable ADO error
        if hasattr(exception, 'status_code'):
            status_code = getattr(exception, 'status_code')
            if status_code and status_code >= 500:
                return True
        
        return isinstance(exception, retryable_exceptions)
    
    async def execute(
        self,
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """Execute function with retry logic."""
        last_exception = None
        
        for attempt in range(1, self.config.max_attempts + 1):
            try:
                logger.debug(
                    f"Executing function (attempt {attempt}/{self.config.max_attempts})",
                    extra={
                        "function": func.__name__,
                        "attempt": attempt,
                        "max_attempts": self.config.max_attempts
                    }
                )
                
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
                    
            except Exception as e:
                last_exception = e
                
                if not self._should_retry(e, attempt):
                    logger.warning(
                        f"Not retrying after attempt {attempt}: {e}",
                        extra={
                            "function": func.__name__,
                            "attempt": attempt,
                            "error": str(e),
                            "error_type": type(e).__name__
                        }
                    )
                    break
                
                if attempt < self.config.max_attempts:
                    delay = self._calculate_delay(attempt)
                    
                    # Special handling for rate limit errors
                    if isinstance(e, AdoRateLimitError):
                        # Use longer delay for rate limits
                        delay = max(delay, 60.0)  # At least 1 minute
                    
                    logger.warning(
                        f"Attempt {attempt} failed, retrying in {delay:.2f}s: {e}",
                        extra={
                            "function": func.__name__,
                            "attempt": attempt,
                            "delay_seconds": delay,
                            "error": str(e),
                            "error_type": type(e).__name__
                        }
                    )
                    
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        f"All {attempt} attempts failed: {e}",
                        extra={
                            "function": func.__name__,
                            "total_attempts": attempt,
                            "final_error": str(e),
                            "error_type": type(e).__name__
                        }
                    )
        
        # All retries exhausted
        raise RetryExhaustedError(
            f"All {self.config.max_attempts} attempts failed",
            self.config.max_attempts,
            last_exception
        )


class ResilientClient:
    """Combines retry logic and circuit breaker for resilient operations."""
    
    def __init__(
        self,
        retry_config: RetryConfig,
        circuit_breaker_config: CircuitBreakerConfig,
        name: str = "default"
    ):
        self.retry_handler = RetryHandler(retry_config)
        self.circuit_breaker = CircuitBreaker(circuit_breaker_config, name)
        self.name = name
    
    async def execute(
        self,
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """Execute function with both retry and circuit breaker protection."""
        async def protected_func(*args, **kwargs):
            return await self.circuit_breaker.call(func, *args, **kwargs)
        
        return await self.retry_handler.execute(protected_func, *args, **kwargs)


# Global resilient clients for different services
_resilient_clients: Dict[str, ResilientClient] = {}


def get_resilient_client(
    service_name: str,
    retry_config: Optional[RetryConfig] = None,
    circuit_breaker_config: Optional[CircuitBreakerConfig] = None
) -> ResilientClient:
    """Get or create a resilient client for a service."""
    if service_name not in _resilient_clients:
        if retry_config is None:
            retry_config = RetryConfig()
        
        if circuit_breaker_config is None:
            circuit_breaker_config = CircuitBreakerConfig()
        
        _resilient_clients[service_name] = ResilientClient(
            retry_config=retry_config,
            circuit_breaker_config=circuit_breaker_config,
            name=service_name
        )
    
    return _resilient_clients[service_name]


# Convenience functions for common services
def get_ado_resilient_client() -> ResilientClient:
    """Get resilient client configured for ADO operations."""
    return get_resilient_client(
        "ado",
        retry_config=RetryConfig(max_attempts=3, base_delay_ms=1000),
        circuit_breaker_config=CircuitBreakerConfig(
            failure_threshold=5,
            recovery_timeout=60
        )
    )


def get_ollama_resilient_client() -> ResilientClient:
    """Get resilient client configured for Ollama operations."""
    return get_resilient_client(
        "ollama",
        retry_config=RetryConfig(max_attempts=2, base_delay_ms=2000),
        circuit_breaker_config=CircuitBreakerConfig(
            failure_threshold=3,
            recovery_timeout=30
        )
    )