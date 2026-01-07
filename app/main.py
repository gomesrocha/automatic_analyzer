"""Main application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.api import clients, health, queries, sync, reports, evolution, features, nfr_endpoints, web, simple_endpoints, sync_endpoints
from app.infrastructure.analysis import initialize_local_llm, cleanup_local_llm
from app.infrastructure.observability.logging import setup_logging
from app.infrastructure.observability.metrics import start_metrics_server
from app.infrastructure.observability.tracing import setup_tracing
from app.infrastructure.persistence.database import close_database, init_database
from app.infrastructure.persistence.migrations import run_migrations
from app.infrastructure.scheduler import start_background_tasks, stop_background_tasks
from app.infrastructure.security.middleware import add_security_middleware
from app.infrastructure.validation import validate_startup_configuration, get_config_validator
from app.settings.config import settings

# Setup logging first
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting ADO Sync Analyzer V2 application")
    
    try:
        # Validate configuration first
        logger.info("Validating system configuration...")
        config_valid = validate_startup_configuration()
        
        if not config_valid:
            logger.critical("Critical configuration issues found. Application cannot start safely.")
            raise RuntimeError("Configuration validation failed")
        
        logger.info("Configuration validation passed")
        
        # Initialize database
        await init_database()
        logger.info("Database initialized")
        
        # Run migrations
        await run_migrations()
        logger.info("Database migrations completed")
        
        # Setup tracing
        if settings.tracing_enabled:
            setup_tracing()
            logger.info("Distributed tracing configured")
        
        # Start metrics server
        if settings.metrics_enabled:
            start_metrics_server(settings.metrics_port)
            logger.info(f"Metrics server started on port {settings.metrics_port}")
        
        # Initialize Local LLM Engine
        try:
            await initialize_local_llm()
            logger.info("Local LLM Engine initialized successfully")
            
            # Start LLM performance monitoring
            try:
                from app.infrastructure.observability.llm_performance_monitor import start_llm_performance_monitoring
                await start_llm_performance_monitoring(interval_seconds=30)
                logger.info("LLM performance monitoring started")
            except Exception as e:
                logger.warning(f"Failed to start LLM performance monitoring: {e}")
                
        except Exception as e:
            logger.warning(f"Local LLM Engine initialization failed: {e}")
            logger.info("Application will continue with Ollama fallback if available")
        
        # Start background tasks
        await start_background_tasks()
        logger.info("Background tasks started")
        
        logger.info(
            f"Application started successfully in {settings.environment} environment",
            extra={
                "environment": settings.environment,
                "database_url": settings.database_url.split("://")[0] + "://***",
                "ollama_url": settings.ollama_base_url,
                "llm_model_path": settings.llm_model_path,
                "features": settings.get_feature_flags()
            }
        )
        
        yield
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        raise
    
    # Shutdown
    logger.info("Shutting down ADO Sync Analyzer application")
    
    try:
        # Stop background tasks
        await stop_background_tasks()
        logger.info("Background tasks stopped")
        
        # Stop LLM performance monitoring
        try:
            from app.infrastructure.observability.llm_performance_monitor import stop_llm_performance_monitoring
            await stop_llm_performance_monitoring()
            logger.info("LLM performance monitoring stopped")
        except Exception as e:
            logger.warning(f"Failed to stop LLM performance monitoring: {e}")
        
        # Cleanup Local LLM Engine
        await cleanup_local_llm()
        logger.info("Local LLM Engine cleaned up")
        
        # Close database connections
        await close_database()
        logger.info("Database connections closed")
        
        logger.info("Application shutdown completed")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


def create_application() -> FastAPI:
    """Create and configure FastAPI application."""
    
    # Create FastAPI app
    app = FastAPI(
        title="ADO Sync Analyzer",
        description="Azure DevOps Work Items synchronization and analysis system",
        version="1.0.0",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        lifespan=lifespan
    )
    
    # Add security middleware
    add_security_middleware(app)
    
    # Include routers
    app.include_router(web.router)  # Web interface first
    app.include_router(sync_endpoints.router)  # Sync endpoints that work
    app.include_router(health.router)
    app.include_router(clients.router)
    app.include_router(sync.router)
    app.include_router(queries.router)
    app.include_router(reports.router)
    app.include_router(evolution.router)
    app.include_router(features.router)
    app.include_router(nfr_endpoints.router)
    
    # New INVEST and Incremental Sync endpoints
    from app.api import invest_endpoints, incremental_sync_endpoints
    app.include_router(invest_endpoints.router)
    app.include_router(incremental_sync_endpoints.router)
    
    # Global exception handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """Handle HTTP exceptions."""
        logger.warning(
            f"HTTP exception: {exc.status_code} - {exc.detail}",
            extra={
                "status_code": exc.status_code,
                "detail": exc.detail,
                "path": request.url.path,
                "method": request.method
            }
        )
        
        # Return consistent error format
        if isinstance(exc.detail, dict):
            return JSONResponse(
                status_code=exc.status_code,
                content=exc.detail
            )
        else:
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail)
                }
            )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle general exceptions."""
        logger.error(
            f"Unhandled exception: {exc}",
            extra={
                "exception_type": type(exc).__name__,
                "path": request.url.path,
                "method": request.method
            },
            exc_info=True
        )
        
        # Don't expose internal errors in production
        if settings.is_production:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "code": "INTERNAL_ERROR",
                    "message": "An internal error occurred"
                }
            )
        else:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "code": "INTERNAL_ERROR",
                    "message": str(exc),
                    "details": {
                        "type": type(exc).__name__
                    }
                }
            )
    
    # Root endpoint
    @app.get("/", include_in_schema=False)
    async def root():
        """Root endpoint."""
        return {
            "service": "ADO Sync Analyzer",
            "version": "1.0.0",
            "environment": settings.environment,
            "status": "running",
            "docs_url": "/docs" if settings.is_development else None
        }
    
    logger.info(
        "FastAPI application created",
        extra={
            "environment": settings.environment,
            "docs_enabled": settings.is_development,
            "security_enabled": True
        }
    )
    
    return app


# Create application instance
app = create_application()


if __name__ == "__main__":
    import uvicorn
    
    # Run with uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
        access_log=settings.is_development
    )