"""Security middleware for CORS, rate limiting, and input validation."""

import logging
import time
from collections import defaultdict
from typing import Dict, List, Optional

from fastapi import HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware

from app.infrastructure.observability.logging import generate_trace_id, set_trace_context
from app.infrastructure.security.encryption import mask_sensitive_data
from app.settings.config import settings

logger = logging.getLogger(__name__)


class SecurityMiddleware(BaseHTTPMiddleware):
    """Custom security middleware for request processing."""
    
    def __init__(self, app, max_request_size: int = 10 * 1024 * 1024):  # 10MB
        super().__init__(app)
        self.max_request_size = max_request_size
    
    async def dispatch(self, request: Request, call_next):
        """Process request with security checks."""
        start_time = time.time()
        
        # Generate trace ID for request
        trace_id = generate_trace_id()
        set_trace_context(trace_id=trace_id)
        
        # Add security headers to response
        response = await call_next(request)
        
        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Trace-ID"] = trace_id
        
        if not settings.is_development:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        # Log request (with sensitive data masked)
        duration = time.time() - start_time
        logger.info(
            f"{request.method} {request.url.path} - {response.status_code}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_seconds": duration,
                "user_agent": mask_sensitive_data(request.headers.get("user-agent", "")),
                "remote_addr": request.client.host if request.client else "unknown"
            }
        )
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware."""
    
    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        burst_requests: int = 10
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.burst_requests = burst_requests
        self.request_counts: Dict[str, List[float]] = defaultdict(list)
    
    def _get_client_id(self, request: Request) -> str:
        """Get client identifier for rate limiting."""
        # Use IP address as client identifier
        if request.client:
            return request.client.host
        return "unknown"
    
    def _is_rate_limited(self, client_id: str) -> bool:
        """Check if client is rate limited."""
        now = time.time()
        minute_ago = now - 60
        
        # Clean old requests
        self.request_counts[client_id] = [
            req_time for req_time in self.request_counts[client_id]
            if req_time > minute_ago
        ]
        
        # Check rate limits
        recent_requests = len(self.request_counts[client_id])
        
        # Check burst limit (last 10 seconds)
        ten_seconds_ago = now - 10
        burst_requests = len([
            req_time for req_time in self.request_counts[client_id]
            if req_time > ten_seconds_ago
        ])
        
        return (
            recent_requests >= self.requests_per_minute or
            burst_requests >= self.burst_requests
        )
    
    async def dispatch(self, request: Request, call_next):
        """Apply rate limiting."""
        # Skip rate limiting for health checks
        if request.url.path in ["/healthz", "/readyz", "/metrics"]:
            return await call_next(request)
        
        client_id = self._get_client_id(request)
        
        if self._is_rate_limited(client_id):
            logger.warning(
                f"Rate limit exceeded for client {client_id}",
                extra={
                    "client_id": client_id,
                    "path": request.url.path,
                    "method": request.method
                }
            )
            
            return Response(
                content='{"code": "RATE_LIMIT_EXCEEDED", "message": "Too many requests"}',
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Content-Type": "application/json"}
            )
        
        # Record request
        self.request_counts[client_id].append(time.time())
        
        return await call_next(request)


class InputSanitizationMiddleware(BaseHTTPMiddleware):
    """Middleware for input sanitization and validation."""
    
    def __init__(self, app):
        super().__init__(app)
        self.max_json_size = 1024 * 1024  # 1MB
    
    async def dispatch(self, request: Request, call_next):
        """Sanitize and validate input."""
        # Check content length
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.max_json_size:
            logger.warning(
                f"Request body too large: {content_length} bytes",
                extra={
                    "content_length": content_length,
                    "max_size": self.max_json_size,
                    "path": request.url.path
                }
            )
            
            return Response(
                content='{"code": "REQUEST_TOO_LARGE", "message": "Request body too large"}',
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                headers={"Content-Type": "application/json"}
            )
        
        return await call_next(request)


def configure_cors(app) -> None:
    """Configure CORS middleware."""
    # Get allowed origins from settings
    allowed_origins = settings.allow_origins
    
    # In development, allow all origins
    if settings.is_development and "*" in allowed_origins:
        origins = ["*"]
        allow_credentials = False
    else:
        # In production, use specific origins
        origins = [origin.strip() for origin in allowed_origins if origin.strip()]
        allow_credentials = True
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=allow_credentials,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Accept-Language",
            "Content-Language",
            "Content-Type",
            "Authorization",
            "X-Requested-With",
            "X-Trace-ID"
        ],
        expose_headers=["X-Trace-ID"],
        max_age=3600,  # Cache preflight requests for 1 hour
    )
    
    logger.info(
        f"CORS configured with origins: {origins}",
        extra={
            "allowed_origins": origins,
            "allow_credentials": allow_credentials,
            "environment": settings.environment
        }
    )


def add_security_middleware(app) -> None:
    """Add all security middleware to the application."""
    # Add security middleware
    app.add_middleware(SecurityMiddleware)
    
    # Add rate limiting (disabled in development for easier testing)
    if not settings.is_development:
        app.add_middleware(
            RateLimitMiddleware,
            requests_per_minute=100,  # Adjust based on needs
            burst_requests=20
        )
    
    # Add input sanitization
    app.add_middleware(InputSanitizationMiddleware)
    
    # Configure CORS
    configure_cors(app)
    
    logger.info("Security middleware configured")


class InputValidator:
    """Utility class for input validation."""
    
    @staticmethod
    def sanitize_string(value: str, max_length: int = 1000) -> str:
        """Sanitize string input."""
        if not isinstance(value, str):
            raise ValueError("Value must be a string")
        
        # Remove null bytes and control characters
        sanitized = ''.join(char for char in value if ord(char) >= 32 or char in '\t\n\r')
        
        # Truncate if too long
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        return sanitized.strip()
    
    @staticmethod
    def validate_uuid(value: str) -> bool:
        """Validate UUID format."""
        import re
        uuid_pattern = re.compile(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
            re.IGNORECASE
        )
        return bool(uuid_pattern.match(value))
    
    @staticmethod
    def validate_email(email: str) -> bool:
        """Validate email format."""
        import re
        email_pattern = re.compile(
            r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        )
        return bool(email_pattern.match(email))
    
    @staticmethod
    def validate_url(url: str) -> bool:
        """Validate URL format."""
        import re
        url_pattern = re.compile(
            r'^https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:\w*))?)?$'
        )
        return bool(url_pattern.match(url))
    
    @staticmethod
    def sanitize_html(html: str) -> str:
        """Remove HTML tags from string."""
        import re
        # Remove HTML tags
        clean = re.sub(r'<[^>]+>', '', html)
        # Decode HTML entities
        import html
        clean = html.unescape(clean)
        return clean.strip()
    
    @staticmethod
    def validate_json_size(json_str: str, max_size: int = 1024 * 1024) -> bool:
        """Validate JSON string size."""
        return len(json_str.encode('utf-8')) <= max_size


# Optional: Simple API key authentication (if needed)
class APIKeyAuth(HTTPBearer):
    """Simple API key authentication."""
    
    def __init__(self, api_key: Optional[str] = None):
        super().__init__(auto_error=False)
        self.api_key = api_key or settings.get("api_key")
    
    async def __call__(self, request: Request) -> Optional[HTTPAuthorizationCredentials]:
        """Validate API key."""
        if not self.api_key:
            return None  # No authentication required
        
        credentials = await super().__call__(request)
        
        if not credentials or credentials.credentials != self.api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key"
            )
        
        return credentials