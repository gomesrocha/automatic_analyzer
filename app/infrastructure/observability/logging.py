"""Structured logging configuration and utilities."""

import json
import logging
import logging.config
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime
from typing import Any, Dict, Optional

from app.domain.value_objects import EncryptedPAT
from app.settings.config import settings

# Context variables for request tracing
trace_id_var: ContextVar[Optional[str]] = ContextVar('trace_id', default=None)
client_id_var: ContextVar[Optional[str]] = ContextVar('client_id', default=None)
project_id_var: ContextVar[Optional[str]] = ContextVar('project_id', default=None)


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hostname = self._get_hostname()
    
    def _get_hostname(self) -> str:
        """Get hostname for logging."""
        try:
            import socket
            return socket.gethostname()
        except Exception:
            return "unknown"
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        # Base log structure
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "hostname": self.hostname,
            "process_id": record.process,
            "thread_id": record.thread,
        }
        
        # Add context variables
        trace_id = trace_id_var.get()
        if trace_id:
            log_entry["trace_id"] = trace_id
        
        client_id = client_id_var.get()
        if client_id:
            log_entry["client_id"] = client_id
        
        project_id = project_id_var.get()
        if project_id:
            log_entry["project_id"] = project_id
        
        # Add subsystem based on logger name
        if record.name.startswith("app."):
            parts = record.name.split(".")
            if len(parts) >= 3:
                log_entry["subsystem"] = parts[2]  # e.g., "sync", "analysis", "api"
        
        # Add extra fields from record
        if hasattr(record, 'extra') and record.extra:
            for key, value in record.extra.items():
                if key not in log_entry:
                    log_entry[key] = self._sanitize_value(value)
        
        # Add exception information if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                "traceback": self.formatException(record.exc_info)
            }
        
        # Add source location for debug/error levels
        if record.levelno >= logging.ERROR or settings.is_development:
            log_entry["source"] = {
                "file": record.filename,
                "line": record.lineno,
                "function": record.funcName
            }
        
        return json.dumps(log_entry, default=str, ensure_ascii=False)
    
    def _sanitize_value(self, value: Any) -> Any:
        """Sanitize log values to prevent sensitive data leakage."""
        if isinstance(value, str):
            # Mask PATs and other sensitive data
            return EncryptedPAT.mask_pat_in_text(value)
        elif isinstance(value, dict):
            return {k: self._sanitize_value(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [self._sanitize_value(item) for item in value]
        else:
            return value


class PlainFormatter(logging.Formatter):
    """Plain text formatter for development."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as plain text."""
        # Add context to message
        context_parts = []
        
        trace_id = trace_id_var.get()
        if trace_id:
            context_parts.append(f"trace={trace_id[:8]}")
        
        client_id = client_id_var.get()
        if client_id:
            context_parts.append(f"client={client_id[:8]}")
        
        project_id = project_id_var.get()
        if project_id:
            context_parts.append(f"project={project_id[:8]}")
        
        context_str = f"[{', '.join(context_parts)}] " if context_parts else ""
        
        # Format message
        message = record.getMessage()
        
        # Sanitize sensitive data
        message = EncryptedPAT.mask_pat_in_text(message)
        
        # Create formatted message
        formatted = f"{record.levelname:8} | {record.name:30} | {context_str}{message}"
        
        # Add exception if present
        if record.exc_info:
            formatted += "\n" + self.formatException(record.exc_info)
        
        return formatted


def setup_logging():
    """Configure application logging."""
    # Determine log level
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    # Choose formatter based on environment
    if settings.is_development:
        formatter_class = PlainFormatter
        handler_class = logging.StreamHandler
        handler_kwargs = {"stream": sys.stdout}
    else:
        formatter_class = StructuredFormatter
        handler_class = logging.StreamHandler
        handler_kwargs = {"stream": sys.stdout}
    
    # Configure logging
    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structured": {
                "()": formatter_class,
            }
        },
        "handlers": {
            "default": {
                "class": f"{handler_class.__module__}.{handler_class.__name__}",
                "formatter": "structured",
                **handler_kwargs
            }
        },
        "loggers": {
            "app": {
                "level": log_level,
                "handlers": ["default"],
                "propagate": False
            },
            "uvicorn": {
                "level": "INFO",
                "handlers": ["default"],
                "propagate": False
            },
            "uvicorn.access": {
                "level": "INFO" if settings.is_development else "WARNING",
                "handlers": ["default"],
                "propagate": False
            },
            "sqlalchemy": {
                "level": "WARNING",
                "handlers": ["default"],
                "propagate": False
            },
            "httpx": {
                "level": "WARNING",
                "handlers": ["default"],
                "propagate": False
            }
        },
        "root": {
            "level": "WARNING",
            "handlers": ["default"]
        }
    }
    
    logging.config.dictConfig(logging_config)
    
    # Log startup message
    logger = logging.getLogger("app.startup")
    logger.info(
        "Logging configured",
        extra={
            "log_level": settings.log_level,
            "environment": settings.environment,
            "structured_logging": not settings.is_development
        }
    )


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the app prefix."""
    return logging.getLogger(f"app.{name}")


def set_trace_context(
    trace_id: Optional[str] = None,
    client_id: Optional[str] = None,
    project_id: Optional[str] = None
):
    """Set tracing context for current request/operation."""
    if trace_id:
        trace_id_var.set(trace_id)
    if client_id:
        client_id_var.set(client_id)
    if project_id:
        project_id_var.set(project_id)


def clear_trace_context():
    """Clear tracing context."""
    trace_id_var.set(None)
    client_id_var.set(None)
    project_id_var.set(None)


def generate_trace_id() -> str:
    """Generate a new trace ID."""
    return str(uuid.uuid4())


class LoggingContextManager:
    """Context manager for setting logging context."""
    
    def __init__(
        self,
        trace_id: Optional[str] = None,
        client_id: Optional[str] = None,
        project_id: Optional[str] = None,
        auto_generate_trace: bool = True
    ):
        self.trace_id = trace_id or (generate_trace_id() if auto_generate_trace else None)
        self.client_id = client_id
        self.project_id = project_id
        self.previous_context = {}
    
    def __enter__(self):
        """Enter context and set logging context."""
        # Save previous context
        self.previous_context = {
            "trace_id": trace_id_var.get(),
            "client_id": client_id_var.get(),
            "project_id": project_id_var.get()
        }
        
        # Set new context
        set_trace_context(self.trace_id, self.client_id, self.project_id)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context and restore previous context."""
        # Restore previous context
        trace_id_var.set(self.previous_context["trace_id"])
        client_id_var.set(self.previous_context["client_id"])
        project_id_var.set(self.previous_context["project_id"])


def with_logging_context(
    trace_id: Optional[str] = None,
    client_id: Optional[str] = None,
    project_id: Optional[str] = None
):
    """Decorator for setting logging context."""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            with LoggingContextManager(trace_id, client_id, project_id):
                return await func(*args, **kwargs)
        
        def sync_wrapper(*args, **kwargs):
            with LoggingContextManager(trace_id, client_id, project_id):
                return func(*args, **kwargs)
        
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator