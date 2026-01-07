"""Domain exceptions for the ADO Sync Analyzer system."""

from typing import Any, Dict, Optional


class DomainError(Exception):
    """Base domain exception."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class DomainInvariantError(DomainError):
    """Raised when domain invariants are violated."""
    pass


class ValidationError(DomainError):
    """Raised when input validation fails."""
    pass


class AdoClientError(Exception):
    """Azure DevOps integration errors."""
    
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response_body: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.response_body = response_body
        self.details = details or {}


class AdoAuthenticationError(AdoClientError):
    """Raised when ADO authentication fails."""
    pass


class AdoRateLimitError(AdoClientError):
    """Raised when ADO rate limit is exceeded."""
    pass


class AdoTimeoutError(AdoClientError):
    """Raised when ADO request times out."""
    pass


class OllamaClientError(Exception):
    """Ollama integration errors."""
    
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response_body: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.response_body = response_body
        self.details = details or {}


class OllamaTimeoutError(OllamaClientError):
    """Raised when Ollama request times out."""
    pass


class OllamaModelError(OllamaClientError):
    """Raised when Ollama model is not available or fails."""
    pass


class AnalysisParsingError(Exception):
    """Raised when analysis response parsing fails."""
    
    def __init__(self, message: str, raw_response: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.raw_response = raw_response


class RetryExhaustedError(Exception):
    """Raised when all retry attempts are exhausted."""
    
    def __init__(self, message: str, attempts: int, last_error: Exception):
        super().__init__(message)
        self.message = message
        self.attempts = attempts
        self.last_error = last_error


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open."""
    
    def __init__(self, service_name: str, failure_count: int):
        message = f"Circuit breaker open for {service_name} (failures: {failure_count})"
        super().__init__(message)
        self.service_name = service_name
        self.failure_count = failure_count