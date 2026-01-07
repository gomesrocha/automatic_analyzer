"""Distributed tracing configuration and utilities."""

import logging
from contextlib import contextmanager
from typing import Any, Dict, Optional

from opentelemetry import trace
try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    OTLP_AVAILABLE = True
except ImportError:
    OTLP_AVAILABLE = False
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.trace import Status, StatusCode

from app.infrastructure.observability.logging import set_trace_context
from app.settings.config import settings

logger = logging.getLogger(__name__)

# Global tracer
tracer = trace.get_tracer(__name__)


def setup_tracing():
    """Configure distributed tracing."""
    # Create resource with service information
    resource = Resource.create({
        "service.name": "ado-sync-analyzer",
        "service.version": "1.0.0",
        "service.environment": settings.environment,
        "service.instance.id": "instance-1"  # This could be hostname or container ID
    })
    
    # Create tracer provider
    trace.set_tracer_provider(TracerProvider(resource=resource))
    
    # Configure span processors
    if settings.is_development:
        # Use console exporter for development
        span_processor = BatchSpanProcessor(ConsoleSpanExporter())
    else:
        # Use OTLP exporter for production (would need OTLP endpoint configuration)
        # For now, we'll use console exporter but this would be configured for production
        span_processor = BatchSpanProcessor(ConsoleSpanExporter())
        
        # Example OTLP configuration (commented out):
        if OTLP_AVAILABLE:
            # otlp_exporter = OTLPSpanExporter(
            #     endpoint="http://jaeger:14250",
            #     insecure=True
            # )
            # span_processor = BatchSpanProcessor(otlp_exporter)
            pass
    
    trace.get_tracer_provider().add_span_processor(span_processor)
    
    # Auto-instrument libraries
    try:
        # Instrument FastAPI
        FastAPIInstrumentor.instrument()
        
        # Instrument HTTPX (for ADO and Ollama clients)
        HTTPXClientInstrumentor.instrument()
        
        # Instrument SQLAlchemy
        SQLAlchemyInstrumentor.instrument()
        
        logger.info("Distributed tracing configured successfully")
        
    except Exception as e:
        logger.warning(f"Failed to configure some tracing instrumentations: {e}")


@contextmanager
def trace_operation(
    operation_name: str,
    attributes: Optional[Dict[str, Any]] = None,
    client_id: Optional[str] = None,
    project_id: Optional[str] = None
):
    """Context manager for tracing operations with automatic error handling."""
    with tracer.start_as_current_span(operation_name) as span:
        try:
            # Set span attributes
            if attributes:
                for key, value in attributes.items():
                    span.set_attribute(key, str(value) if value is not None else "")
            
            # Set standard attributes
            if client_id:
                span.set_attribute("client.id", client_id)
            if project_id:
                span.set_attribute("project.id", project_id)
            
            # Set logging context with trace ID
            trace_id = format(span.get_span_context().trace_id, '032x')
            set_trace_context(trace_id, client_id, project_id)
            
            yield span
            
            # Mark span as successful
            span.set_status(Status(StatusCode.OK))
            
        except Exception as e:
            # Record exception in span
            span.record_exception(e)
            span.set_status(Status(StatusCode.ERROR, str(e)))
            
            # Add error attributes
            span.set_attribute("error", True)
            span.set_attribute("error.type", type(e).__name__)
            span.set_attribute("error.message", str(e))
            
            raise


class TracingHelper:
    """Helper class for common tracing operations."""
    
    @staticmethod
    def trace_sync_operation(client_name: str, project_name: str = None):
        """Decorator for tracing sync operations."""
        def decorator(func):
            async def async_wrapper(*args, **kwargs):
                operation_name = f"sync.{func.__name__}"
                attributes = {
                    "sync.client_name": client_name,
                    "sync.operation": func.__name__
                }
                if project_name:
                    attributes["sync.project_name"] = project_name
                
                with trace_operation(operation_name, attributes):
                    return await func(*args, **kwargs)
            
            def sync_wrapper(*args, **kwargs):
                operation_name = f"sync.{func.__name__}"
                attributes = {
                    "sync.client_name": client_name,
                    "sync.operation": func.__name__
                }
                if project_name:
                    attributes["sync.project_name"] = project_name
                
                with trace_operation(operation_name, attributes):
                    return func(*args, **kwargs)
            
            import asyncio
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator
    
    @staticmethod
    def trace_ado_operation(organization: str, operation: str):
        """Decorator for tracing ADO operations."""
        def decorator(func):
            async def async_wrapper(*args, **kwargs):
                operation_name = f"ado.{operation}"
                attributes = {
                    "ado.organization": organization,
                    "ado.operation": operation,
                    "http.client": "ado"
                }
                
                with trace_operation(operation_name, attributes):
                    return await func(*args, **kwargs)
            
            def sync_wrapper(*args, **kwargs):
                operation_name = f"ado.{operation}"
                attributes = {
                    "ado.organization": organization,
                    "ado.operation": operation,
                    "http.client": "ado"
                }
                
                with trace_operation(operation_name, attributes):
                    return func(*args, **kwargs)
            
            import asyncio
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator
    
    @staticmethod
    def trace_analysis_operation(model_name: str):
        """Decorator for tracing analysis operations."""
        def decorator(func):
            async def async_wrapper(*args, **kwargs):
                operation_name = f"analysis.{func.__name__}"
                attributes = {
                    "analysis.model": model_name,
                    "analysis.operation": func.__name__
                }
                
                with trace_operation(operation_name, attributes):
                    return await func(*args, **kwargs)
            
            def sync_wrapper(*args, **kwargs):
                operation_name = f"analysis.{func.__name__}"
                attributes = {
                    "analysis.model": model_name,
                    "analysis.operation": func.__name__
                }
                
                with trace_operation(operation_name, attributes):
                    return func(*args, **kwargs)
            
            import asyncio
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator
    
    @staticmethod
    def trace_database_operation(table_name: str, operation: str):
        """Decorator for tracing database operations."""
        def decorator(func):
            async def async_wrapper(*args, **kwargs):
                operation_name = f"db.{operation}"
                attributes = {
                    "db.table": table_name,
                    "db.operation": operation
                }
                
                with trace_operation(operation_name, attributes):
                    return await func(*args, **kwargs)
            
            def sync_wrapper(*args, **kwargs):
                operation_name = f"db.{operation}"
                attributes = {
                    "db.table": table_name,
                    "db.operation": operation
                }
                
                with trace_operation(operation_name, attributes):
                    return func(*args, **kwargs)
            
            import asyncio
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator


def add_span_attribute(key: str, value: Any):
    """Add attribute to current span if one exists."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        current_span.set_attribute(key, str(value) if value is not None else "")


def add_span_event(name: str, attributes: Optional[Dict[str, Any]] = None):
    """Add event to current span if one exists."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        current_span.add_event(name, attributes or {})


def record_span_exception(exception: Exception):
    """Record exception in current span if one exists."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        current_span.record_exception(exception)
        current_span.set_status(Status(StatusCode.ERROR, str(exception)))


def get_current_trace_id() -> Optional[str]:
    """Get current trace ID as hex string."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        trace_id = current_span.get_span_context().trace_id
        return format(trace_id, '032x')
    return None


def get_current_span_id() -> Optional[str]:
    """Get current span ID as hex string."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        span_id = current_span.get_span_context().span_id
        return format(span_id, '016x')
    return None


# Convenience functions for common operations
def trace_sync_client(client_id: str, client_name: str):
    """Trace sync client operation."""
    return trace_operation(
        "sync_client",
        attributes={
            "client.id": client_id,
            "client.name": client_name,
            "operation.type": "sync"
        },
        client_id=client_id
    )


def trace_sync_project(client_id: str, project_id: str, project_name: str):
    """Trace sync project operation."""
    return trace_operation(
        "sync_project",
        attributes={
            "client.id": client_id,
            "project.id": project_id,
            "project.name": project_name,
            "operation.type": "sync"
        },
        client_id=client_id,
        project_id=project_id
    )


def trace_story_analysis(story_id: str, model_name: str):
    """Trace story analysis operation."""
    return trace_operation(
        "analyze_story",
        attributes={
            "story.id": story_id,
            "analysis.model": model_name,
            "operation.type": "analysis"
        }
    )


def trace_ado_request(organization: str, operation: str, project: str = None):
    """Trace ADO HTTP request."""
    attributes = {
        "ado.organization": organization,
        "ado.operation": operation,
        "http.client": "ado"
    }
    if project:
        attributes["ado.project"] = project
    
    return trace_operation(f"ado_{operation}", attributes)


def trace_ollama_request(model: str, prompt_length: int):
    """Trace Ollama request."""
    return trace_operation(
        "ollama_generate",
        attributes={
            "ollama.model": model,
            "ollama.prompt_length": prompt_length,
            "http.client": "ollama"
        }
    )