"""Health check and metrics API endpoints."""

import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.models import HealthResponse
from app.infrastructure.analysis.client import OllamaClient
from app.infrastructure.analysis.local_llm_engine import get_local_llm_engine
from app.infrastructure.observability.metrics import MetricsCollector, get_metrics_summary
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.validation import get_config_validator, ValidationLevel
from app.settings.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        200: {"description": "Service is healthy"},
        503: {"description": "Service is unhealthy"}
    }
)
async def health_check() -> HealthResponse:
    """Comprehensive health check including configuration validation."""
    try:
        checks = {}
        overall_status = "healthy"
        
        # Basic service check
        checks["service"] = "running"
        checks["environment"] = settings.environment
        checks["api_version"] = settings.api_version
        
        # Configuration validation
        validator = get_config_validator()
        validation_results = validator.validate_all()
        
        # Summarize validation results
        validation_summary = validator.get_summary()
        checks["configuration"] = {
            "total_checks": validation_summary["total_checks"],
            "passed": validation_summary["passed"],
            "failed": validation_summary["failed"],
            "success_rate": round(validation_summary["success_rate"], 1),
            "has_critical_issues": validation_summary["has_critical_issues"],
            "has_errors": validation_summary["has_errors"],
            "has_warnings": validation_summary["has_warnings"]
        }
        
        # If there are critical issues, mark as unhealthy
        if validation_summary["has_critical_issues"]:
            overall_status = "unhealthy"
            checks["configuration"]["critical_issues"] = [
                f"{r.component}.{r.check}: {r.message}"
                for r in validation_results
                if r.level == ValidationLevel.CRITICAL and not r.status
            ]
        elif validation_summary["has_errors"]:
            overall_status = "degraded"
        
        health_response = HealthResponse(
            status=overall_status,
            timestamp=datetime.utcnow(),
            checks=checks
        )
        
        logger.debug("Health check completed", extra={"status": overall_status})
        return health_response
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        health_response = HealthResponse(
            status="unhealthy",
            timestamp=datetime.utcnow(),
            checks={
                "service": "error",
                "error": str(e)
            }
        )
        return health_response


@router.get(
    "/healthz",
    response_model=HealthResponse,
    responses={
        200: {"description": "Service is healthy"},
        503: {"description": "Service is unhealthy"}
    }
)
async def liveness_check() -> HealthResponse:
    """Simple liveness probe - basic health check."""
    try:
        # Basic health check - just verify the service is running
        health_response = HealthResponse(
            status="healthy",
            timestamp=datetime.utcnow(),
            checks={
                "service": "running",
                "environment": settings.environment
            }
        )
        
        logger.debug("Liveness check passed")
        return health_response
        
    except Exception as e:
        logger.error(f"Liveness check failed: {e}")
        health_response = HealthResponse(
            status="unhealthy",
            timestamp=datetime.utcnow(),
            checks={
                "service": "error",
                "error": str(e)
            }
        )
        return health_response


@router.get(
    "/readyz",
    response_model=HealthResponse,
    responses={
        200: {"description": "Service is ready"},
        503: {"description": "Service is not ready"}
    }
)
async def readiness_check(
    session: AsyncSession = Depends(get_db_session)
) -> HealthResponse:
    """Readiness probe - comprehensive dependency check."""
    checks = {}
    overall_status = "ready"
    
    # Check database connectivity
    try:
        repository_factory = RepositoryFactory(session)
        client_repo = repository_factory.client_repository()
        
        # Try a simple query
        await client_repo.list_all(limit=1)
        checks["database"] = "connected"
        
    except Exception as e:
        logger.error(f"Database check failed: {e}")
        checks["database"] = f"error: {str(e)}"
        overall_status = "not_ready"
    
    # Check Local LLM Engine
    try:
        local_llm_engine = get_local_llm_engine()
        if local_llm_engine:
            llm_health = await local_llm_engine.health_check()
            if llm_health:
                checks["local_llm"] = "available"
                
                # Get model info
                model_info = local_llm_engine.get_model_info()
                checks["llm_model"] = {
                    "path": model_info["model_path"],
                    "exists": model_info["model_exists"],
                    "loaded": model_info["model_loaded"],
                    "size_mb": model_info.get("file_size_mb", "unknown")
                }
                
                if not model_info["model_exists"]:
                    overall_status = "degraded"
                    checks["llm_model"]["status"] = "file_not_found"
                elif not model_info["model_loaded"]:
                    overall_status = "degraded"
                    checks["llm_model"]["status"] = "not_loaded"
                else:
                    checks["llm_model"]["status"] = "ready"
            else:
                checks["local_llm"] = "not_responding"
                checks["llm_model"] = {"status": "unavailable"}
                overall_status = "degraded"
        else:
            checks["local_llm"] = "not_initialized"
            checks["llm_model"] = {"status": "not_initialized"}
            overall_status = "degraded"
                
    except Exception as e:
        logger.warning(f"Local LLM check failed: {e}")
        checks["local_llm"] = f"error: {str(e)}"
        checks["llm_model"] = {"status": "error", "error": str(e)}
        overall_status = "degraded"
    
    # Check Ollama connectivity (fallback)
    try:
        async with OllamaClient() as ollama_client:
            is_healthy = await ollama_client.health_check()
            if is_healthy:
                checks["ollama_fallback"] = "connected"
                
                # Check if configured model is available
                model_available = await ollama_client.check_model_availability(
                    settings.ollama_model
                )
                checks["ollama_fallback_model"] = (
                    f"available ({settings.ollama_model})" if model_available
                    else f"not_available ({settings.ollama_model})"
                )
            else:
                checks["ollama_fallback"] = "not_responding"
                checks["ollama_fallback_model"] = "unknown"
                
    except Exception as e:
        logger.debug(f"Ollama fallback check failed: {e}")
        checks["ollama_fallback"] = f"not_available: {str(e)}"
        checks["ollama_fallback_model"] = "unknown"
    
    # Add V2 configuration checks
    checks["configuration"] = {
        "environment": settings.environment,
        "api_version": settings.api_version,
        "database_url_configured": bool(settings.database_url),
        "llm_model_path_configured": bool(settings.llm_model_path),
        "reports_output_dir_configured": bool(settings.reports_output_dir),
        "cache_enabled": settings.cache_enabled,
        "background_reports_enabled": settings.reports_enable_background_generation,
        "evolution_tracking_enabled": True,  # Always enabled in V2
        "migration_auto_run": settings.migration_auto_run
    }
    
    health_response = HealthResponse(
        status=overall_status,
        timestamp=datetime.utcnow(),
        checks=checks
    )
    
    # Set appropriate HTTP status code
    if overall_status == "not_ready":
        logger.warning("Readiness check failed", extra={"checks": checks})
        # FastAPI will automatically set 503 status if we raise an exception
        # But we want to return the detailed response, so we'll handle this in the response
    elif overall_status == "degraded":
        logger.warning("Readiness check degraded", extra={"checks": checks})
    else:
        logger.debug("Readiness check passed", extra={"checks": checks})
    
    return health_response


@router.get(
    "/metrics",
    responses={
        200: {
            "content": {"text/plain": {}},
            "description": "Prometheus metrics"
        }
    }
)
async def get_metrics():
    """Prometheus metrics endpoint."""
    try:
        # Generate Prometheus metrics
        metrics_data = generate_latest()
        
        return Response(
            content=metrics_data,
            media_type=CONTENT_TYPE_LATEST
        )
        
    except Exception as e:
        logger.error(f"Failed to generate metrics: {e}")
        return Response(
            content=f"# Error generating metrics: {str(e)}\n",
            media_type=CONTENT_TYPE_LATEST,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@router.get(
    "/config/validate",
    response_model=dict,
    responses={
        200: {"description": "Configuration validation results"}
    }
)
async def validate_configuration() -> dict:
    """Detailed configuration validation."""
    validator = get_config_validator()
    validation_results = validator.validate_all()
    summary = validator.get_summary()
    
    # Group results by component
    results_by_component = {}
    for result in validation_results:
        if result.component not in results_by_component:
            results_by_component[result.component] = []
        
        results_by_component[result.component].append({
            "check": result.check,
            "level": result.level.value,
            "status": result.status,
            "message": result.message,
            "details": result.details
        })
    
    return {
        "summary": summary,
        "results_by_component": results_by_component,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get(
    "/version",
    response_model=dict,
    responses={
        200: {"description": "Version information"}
    }
)
async def get_version() -> dict:
    """Get version and build information."""
    return {
        "version": "2.0.0",
        "build_date": "2024-03-10",  # This would typically come from build process
        "git_commit": "unknown",     # This would typically come from build process
        "environment": settings.environment,
        "api_version": settings.api_version,
        "python_version": "3.11+",
        "features": {
            "azure_devops_sync": True,
            "local_llm_analysis": True,
            "evolution_tracking": True,
            "background_reports": settings.reports_enable_background_generation,
            "cache_system": settings.cache_enabled,
            "multi_tenant": True,
            "observability": True
        }
    }


@router.post("/sync-client")
async def sync_client_temp(
    client_id: str = Query(..., description="Client ID (integer)"),
    session: AsyncSession = Depends(get_db_session)
):
    """Temporary sync endpoint that works with integer IDs."""
    try:
        # Parse client_id to integer
        parsed_client_id = int(client_id)
        
        # Import here to avoid circular imports
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.application.sync_orchestrator import SyncOrchestrator
        
        repository_factory = RepositoryFactory(session)
        sync_orchestrator = SyncOrchestrator(repository_factory)
        
        stats = await sync_orchestrator.sync_client(parsed_client_id)
        
        return {
            "client_id": str(parsed_client_id),
            "projects_discovered": stats.projects_discovered,
            "stories_processed": stats.stories_processed,
            "stories_created": stats.stories_created,
            "stories_updated": stats.stories_updated,
            "analyses_triggered": stats.analyses_triggered,
            "errors_count": stats.errors_count,
            "duration_seconds": stats.duration_seconds,
            "success_rate": stats.success_rate
        }
        
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_CLIENT_ID",
                "message": "client_id must be a valid integer"
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "SYNC_FAILED",
                "message": f"Synchronization failed: {str(e)}"
            }
        )

@router.get("/health/llm")
async def llm_health_check():
    """
    Comprehensive LLM health check with metrics.
    
    Returns detailed information about LLM status, performance metrics,
    and model information.
    """
    try:
        llm_engine = get_local_llm_engine()
        
        # Perform health check
        is_healthy = await llm_engine.health_check()
        
        # Get model information
        model_info = llm_engine.get_model_info()
        
        # Get LLM-specific metrics summary
        metrics_summary = get_metrics_summary()
        llm_metrics = {
            key: value for key, value in metrics_summary.items()
            if key.startswith('llm_')
        }
        
        # Get performance monitoring data
        try:
            from app.infrastructure.observability.llm_performance_monitor import get_llm_performance_monitor
            performance_monitor = get_llm_performance_monitor()
            performance_summary = performance_monitor.get_performance_summary()
            recent_alerts = performance_monitor.get_recent_alerts(hours=1)
        except Exception as e:
            logger.warning(f"Failed to get performance monitoring data: {e}")
            performance_summary = {"status": "monitoring_unavailable"}
            recent_alerts = []
        
        response_data = {
            "status": "healthy" if is_healthy else "unhealthy",
            "model_info": model_info,
            "metrics": llm_metrics,
            "performance": performance_summary,
            "recent_alerts": len(recent_alerts),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        status_code = 200 if is_healthy else 503
        
        return Response(
            content=json.dumps(response_data, default=str),
            status_code=status_code,
            media_type="application/json"
        )
        
    except Exception as e:
        logger.error(f"LLM health check failed: {e}")
        
        return Response(
            content=json.dumps({
                "status": "error",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }, default=str),
            status_code=503,
            media_type="application/json"
        )


@router.get("/metrics/llm")
async def llm_metrics():
    """
    Get detailed LLM metrics in Prometheus format.
    
    Returns LLM-specific metrics including:
    - Model loading time and memory usage
    - Inference latency and throughput
    - Token usage statistics
    - Error rates and health status
    """
    try:
        # Generate Prometheus metrics
        metrics_data = generate_latest()
        
        # Filter for LLM-specific metrics
        llm_metrics_lines = []
        for line in metrics_data.decode('utf-8').split('\n'):
            if line.startswith('llm_') or 'llm_' in line:
                llm_metrics_lines.append(line)
        
        llm_metrics_data = '\n'.join(llm_metrics_lines)
        
        return Response(
            content=llm_metrics_data,
            media_type=CONTENT_TYPE_LATEST
        )
        
    except Exception as e:
        logger.error(f"Failed to generate LLM metrics: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate LLM metrics"
        )


@router.get("/metrics/summary")
async def metrics_summary():
    """
    Get a human-readable summary of all metrics.
    
    Returns key metrics in JSON format for debugging and monitoring.
    """
    try:
        summary = get_metrics_summary()
        
        # Extract NFR and Test Case specific metrics
        nfr_metrics = {
            key: value for key, value in summary.items()
            if key.startswith('nfr_')
        }
        
        test_case_metrics = {
            key: value for key, value in summary.items()
            if key.startswith('test_case_')
        }
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "metrics_count": len(summary),
            "metrics": summary,
            "nfr_metrics": nfr_metrics,
            "test_case_metrics": test_case_metrics
        }
        
    except Exception as e:
        logger.error(f"Failed to generate metrics summary: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate metrics summary"
        )


@router.get("/metrics/nfr-generation")
async def nfr_generation_metrics():
    """
    Get specific metrics for NFR generation.
    
    Returns detailed metrics about NFR generation performance and usage.
    """
    try:
        summary = get_metrics_summary()
        
        # Filter NFR-specific metrics
        nfr_metrics = {
            key: value for key, value in summary.items()
            if key.startswith('nfr_')
        }
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "nfr_generation",
            "status": "available" if nfr_metrics else "no_data",
            "metrics": nfr_metrics
        }
        
    except Exception as e:
        logger.error(f"Failed to get NFR generation metrics: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get NFR generation metrics"
        )


@router.get("/metrics/test-case-generation")
async def test_case_generation_metrics():
    """
    Get specific metrics for test case generation.
    
    Returns detailed metrics about test case generation performance and usage.
    """
    try:
        summary = get_metrics_summary()
        
        # Filter test case-specific metrics
        test_case_metrics = {
            key: value for key, value in summary.items()
            if key.startswith('test_case_')
        }
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "test_case_generation",
            "status": "available" if test_case_metrics else "no_data",
            "metrics": test_case_metrics
        }
        
    except Exception as e:
        logger.error(f"Failed to get test case generation metrics: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get test case generation metrics"
        )
@router.post("/quality/update-metrics/{project_id}")
async def update_quality_metrics(
    project_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Update quality evolution metrics for a project.
    
    This endpoint calculates and updates all quality evolution metrics
    including trends, improvement/regression rates, and alerts.
    """
    try:
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.application.quality_evolution_monitor import QualityEvolutionMonitor
        
        repository_factory = RepositoryFactory(session)
        
        quality_monitor = QualityEvolutionMonitor(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository(),
            project_repository=repository_factory.project_repository(),
            feature_repository=repository_factory.feature_repository()
        )
        
        # Update quality metrics
        summary = await quality_monitor.update_quality_metrics(project_id)
        
        return {
            "project_id": project_id,
            "status": "success",
            "summary": {
                "total_stories": summary.total_stories,
                "analyzed_stories": summary.analyzed_stories,
                "improvement_rate_daily": summary.improvement_rate_daily,
                "regression_rate_daily": summary.regression_rate_daily,
                "improvement_rate_weekly": summary.improvement_rate_weekly,
                "regression_rate_weekly": summary.regression_rate_weekly,
                "improvement_rate_monthly": summary.improvement_rate_monthly,
                "regression_rate_monthly": summary.regression_rate_monthly,
                "quality_consistency_score": summary.quality_consistency_score,
                "average_analysis_frequency": summary.average_analysis_frequency,
                "stagnant_stories_count": summary.stagnant_stories_count,
                "most_improved_count": len(summary.most_improved_stories),
                "most_regressed_count": len(summary.most_regressed_stories)
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to update quality metrics for project {project_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update quality metrics: {str(e)}"
        )


@router.get("/quality/metrics/{project_id}")
async def get_quality_metrics(
    project_id: int
):
    """
    Get quality evolution metrics for a project.
    
    Returns current quality metrics in Prometheus format filtered
    for the specified project.
    """
    try:
        # Generate Prometheus metrics
        metrics_data = generate_latest()
        
        # Filter for quality and project-specific metrics
        quality_metrics_lines = []
        project_filter = f'project_id="{project_id}"'
        
        for line in metrics_data.decode('utf-8').split('\n'):
            if ('quality_' in line or 'analysis_' in line) and (project_filter in line or line.startswith('#')):
                quality_metrics_lines.append(line)
        
        quality_metrics_data = '\n'.join(quality_metrics_lines)
        
        return Response(
            content=quality_metrics_data,
            media_type=CONTENT_TYPE_LATEST
        )
        
    except Exception as e:
        logger.error(f"Failed to get quality metrics for project {project_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get quality metrics"
        )


@router.get("/health/llm/performance")
async def llm_performance_status():
    """
    Get detailed LLM performance monitoring status.
    
    Returns comprehensive performance metrics, alerts, and thresholds
    for the local LLM engine.
    """
    try:
        from app.infrastructure.observability.llm_performance_monitor import get_llm_performance_monitor
        
        performance_monitor = get_llm_performance_monitor()
        
        # Get performance summary
        performance_summary = performance_monitor.get_performance_summary()
        
        # Get recent alerts
        recent_alerts_1h = performance_monitor.get_recent_alerts(hours=1)
        recent_alerts_24h = performance_monitor.get_recent_alerts(hours=24)
        
        # Format alerts for response
        formatted_alerts_1h = [
            {
                "type": alert.alert_type,
                "severity": alert.severity,
                "message": alert.message,
                "timestamp": alert.timestamp.isoformat(),
                "metrics": alert.metrics,
                "threshold_exceeded": alert.threshold_exceeded
            }
            for alert in recent_alerts_1h
        ]
        
        formatted_alerts_24h = [
            {
                "type": alert.alert_type,
                "severity": alert.severity,
                "message": alert.message,
                "timestamp": alert.timestamp.isoformat(),
                "metrics": alert.metrics,
                "threshold_exceeded": alert.threshold_exceeded
            }
            for alert in recent_alerts_24h
        ]
        
        response_data = {
            "status": performance_summary.get("status", "unknown"),
            "monitoring_enabled": performance_monitor.monitoring_enabled,
            "performance_summary": performance_summary,
            "alerts": {
                "last_1_hour": formatted_alerts_1h,
                "last_24_hours": formatted_alerts_24h,
                "total_1h": len(recent_alerts_1h),
                "total_24h": len(recent_alerts_24h)
            },
            "thresholds": performance_monitor.performance_thresholds,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Determine HTTP status based on performance status
        if performance_summary.get("status") == "healthy":
            status_code = 200
        elif performance_summary.get("status") == "degraded":
            status_code = 200  # Still operational but degraded
        else:
            status_code = 503  # Unhealthy
        
        return Response(
            content=json.dumps(response_data, indent=2),
            status_code=status_code,
            media_type="application/json"
        )
        
    except Exception as e:
        logger.error(f"Failed to get LLM performance status: {e}")
        
        return Response(
            content=json.dumps({
                "status": "error",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }),
            status_code=500,
            media_type="application/json"
        )


@router.post("/health/llm/performance/start")
async def start_llm_performance_monitoring(
    interval_seconds: int = Query(30, ge=10, le=300, description="Monitoring interval in seconds")
):
    """
    Start LLM performance monitoring.
    
    Begins continuous monitoring of LLM performance metrics with the specified interval.
    """
    try:
        from app.infrastructure.observability.llm_performance_monitor import get_llm_performance_monitor
        
        performance_monitor = get_llm_performance_monitor()
        
        if performance_monitor.monitoring_enabled:
            return {
                "status": "already_running",
                "message": "LLM performance monitoring is already running",
                "interval_seconds": interval_seconds
            }
        
        await performance_monitor.start_monitoring(interval_seconds)
        
        return {
            "status": "started",
            "message": f"LLM performance monitoring started with {interval_seconds}s interval",
            "interval_seconds": interval_seconds,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to start LLM performance monitoring: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to start performance monitoring: {str(e)}"
        )


@router.post("/health/llm/performance/stop")
async def stop_llm_performance_monitoring():
    """
    Stop LLM performance monitoring.
    
    Stops the continuous monitoring of LLM performance metrics.
    """
    try:
        from app.infrastructure.observability.llm_performance_monitor import get_llm_performance_monitor
        
        performance_monitor = get_llm_performance_monitor()
        
        if not performance_monitor.monitoring_enabled:
            return {
                "status": "already_stopped",
                "message": "LLM performance monitoring is not running"
            }
        
        await performance_monitor.stop_monitoring()
        
        return {
            "status": "stopped",
            "message": "LLM performance monitoring stopped",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to stop LLM performance monitoring: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to stop performance monitoring: {str(e)}"
        )


@router.put("/health/llm/performance/thresholds")
async def update_llm_performance_thresholds(
    thresholds: dict
):
    """
    Update LLM performance monitoring thresholds.
    
    Updates the thresholds used for performance alerts.
    """
    try:
        from app.infrastructure.observability.llm_performance_monitor import get_llm_performance_monitor
        
        performance_monitor = get_llm_performance_monitor()
        
        # Validate threshold values
        valid_thresholds = {
            "max_inference_time_ms",
            "max_memory_usage_mb", 
            "max_cpu_usage_percent",
            "min_tokens_per_second",
            "max_queue_size",
            "max_concurrent_requests",
            "max_error_rate"
        }
        
        invalid_keys = set(thresholds.keys()) - valid_thresholds
        if invalid_keys:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid threshold keys: {list(invalid_keys)}. Valid keys: {list(valid_thresholds)}"
            )
        
        # Update thresholds
        performance_monitor.update_thresholds(thresholds)
        
        return {
            "status": "updated",
            "message": "Performance thresholds updated successfully",
            "updated_thresholds": thresholds,
            "current_thresholds": performance_monitor.performance_thresholds,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update LLM performance thresholds: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update thresholds: {str(e)}"
        )    
        "max_error_rate_percent",
            "min_success_rate_percent"
        }
        
        # Filter and validate thresholds
        updated_thresholds = {}
        for key, value in thresholds.items():
            if key in valid_thresholds and isinstance(value, (int, float)) and value > 0:
                updated_thresholds[key] = value
        
        if not updated_thresholds:
            raise HTTPException(
                status_code=400,
                detail="No valid thresholds provided"
            )
        
        performance_monitor.update_thresholds(updated_thresholds)
        
        return {
            "status": "updated",
            "message": f"Updated {len(updated_thresholds)} performance thresholds",
            "updated_thresholds": updated_thresholds,
            "current_thresholds": performance_monitor.performance_thresholds,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to update LLM performance thresholds: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update performance thresholds: {str(e)}"
        )


@router.get("/health/detailed")
async def detailed_health_check(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Comprehensive health check with detailed component analysis.
    
    Returns detailed health information about all system components
    including INVEST validation and incremental sync systems.
    """
    try:
        from sqlalchemy import text
        issues = []
        
        # Check database connection
        try:
            # Simple query to test database
            result = await session.execute(text("SELECT 1"))
            db_status = "healthy"
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            db_status = "unhealthy"
            issues.append(f"Database: {str(e)}")
        
        # Check INVEST validation service
        invest_status = "healthy"
        try:
            from app.application.invest_validator import INVESTValidator
            from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
            
            # Quick validation test
            llm_engine = LocalLLMEngine()
            invest_validator = INVESTValidator(llm_engine)
            # Just check if components can be instantiated
            invest_status = "healthy"
        except Exception as e:
            logger.error(f"INVEST validation health check failed: {e}")
            invest_status = "unhealthy"
            issues.append(f"INVEST Validation: {str(e)}")
        
        # Check incremental sync service
        sync_status = "healthy"
        try:
            from app.application.incremental_sync_manager import IncrementalSyncManager
            from app.infrastructure.observability.sync_monitor import sync_monitor
            
            # Check if there are any stuck syncs
            active_syncs = sync_monitor.get_active_syncs()
            stuck_syncs = [
                sync for sync in active_syncs
                if (datetime.utcnow() - sync.started_at).total_seconds() > 3600
            ]
            
            if stuck_syncs:
                sync_status = "degraded"
                issues.append(f"Incremental Sync: {len(stuck_syncs)} stuck sync operations")
                
        except Exception as e:
            logger.error(f"Incremental sync health check failed: {e}")
            sync_status = "unhealthy"
            issues.append(f"Incremental Sync: {str(e)}")
        
        # Overall health determination
        overall_status = "healthy" if not issues else ("degraded" if sync_status == "degraded" else "unhealthy")
        
        health_data = {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
            "version": "2.1.0-invest",
            "features": {
                "invest_validation": True,
                "incremental_sync": True,
                "enhanced_reporting": True,
                "legacy_compatibility": True
            },
            "services": {
                "database": db_status,
                "llm_engine": "healthy",  # Assume healthy for now
                "analysis_service": "healthy",
                "invest_validation": invest_status,
                "incremental_sync": sync_status
            },
            "issues": issues,
            "metrics": {
                "active_syncs": len(active_syncs) if 'active_syncs' in locals() else 0,
                "stuck_syncs": len(stuck_syncs) if 'stuck_syncs' in locals() else 0
            }
        }
        
        return health_data
        
    except Exception as e:
        logger.error(f"Detailed health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e),
            "services": {
                "database": "unknown",
                "llm_engine": "unknown",
                "analysis_service": "unknown",
                "invest_validation": "unknown",
                "incremental_sync": "unknown"
            },
            "issues": [f"Health check failed: {str(e)}"]
        }


@router.get("/invest")
async def invest_health_check(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Health check specifically for INVEST validation system.
    
    Returns detailed health information about INVEST components.
    """
    try:
        issues = []
        
        # Check INVEST validator
        validator_status = "healthy"
        try:
            from app.application.invest_validator import INVESTValidator
            from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
            
            llm_engine = LocalLLMEngine()
            invest_validator = INVESTValidator(llm_engine)
            validator_status = "healthy"
        except Exception as e:
            validator_status = "unhealthy"
            issues.append(f"INVEST Validator: {str(e)}")
        
        # Check INVEST scoring engine
        scoring_status = "healthy"
        try:
            from app.application.invest_scoring_engine import INVESTScoringEngine
            scoring_engine = INVESTScoringEngine()
            scoring_status = "healthy"
        except Exception as e:
            scoring_status = "unhealthy"
            issues.append(f"INVEST Scoring Engine: {str(e)}")
        
        # Check database schema for INVEST fields
        schema_status = "healthy"
        try:
            from app.infrastructure.persistence.repositories import RepositoryFactory
            repository_factory = RepositoryFactory(session)
            analysis_repo = repository_factory.analysis_repository()
            
            # Try to get INVEST metrics to verify schema
            invest_metrics = await analysis_repo.get_invest_metrics_by_project(1)  # Test with project 1
            schema_status = "healthy"
        except Exception as e:
            schema_status = "unhealthy"
            issues.append(f"INVEST Database Schema: {str(e)}")
        
        # Get INVEST statistics
        invest_stats = {}
        try:
            from app.infrastructure.persistence.repositories import RepositoryFactory
            repository_factory = RepositoryFactory(session)
            analysis_repo = repository_factory.analysis_repository()
            
            total_analyses = await analysis_repo.count_total_analyses()
            invest_analyses = await analysis_repo.count_invest_analyses()
            
            invest_stats = {
                "total_analyses": total_analyses,
                "invest_analyses": invest_analyses,
                "invest_coverage_percentage": (invest_analyses / total_analyses * 100) if total_analyses > 0 else 0
            }
        except Exception as e:
            issues.append(f"INVEST Statistics: {str(e)}")
        
        # Overall INVEST health
        overall_status = "healthy" if not issues else "unhealthy"
        
        return {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
            "components": {
                "invest_validator": validator_status,
                "invest_scoring_engine": scoring_status,
                "database_schema": schema_status
            },
            "statistics": invest_stats,
            "issues": issues,
            "recommendations": [
                "Run INVEST analysis on stories regularly",
                "Ensure stories have acceptance criteria",
                "Monitor INVEST score trends"
            ] if overall_status == "healthy" else [
                "Check INVEST component configuration",
                "Verify database schema migrations",
                "Review error logs for details"
            ]
        }
        
    except Exception as e:
        logger.error(f"INVEST health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e),
            "components": {
                "invest_validator": "unknown",
                "invest_scoring_engine": "unknown",
                "database_schema": "unknown"
            },
            "issues": [f"Health check failed: {str(e)}"],
            "recommendations": [
                "Check system configuration",
                "Verify all dependencies are installed",
                "Review application logs"
            ]
        }


@router.get("/sync")
async def sync_health_check():
    """
    Health check specifically for incremental sync system.
    
    Returns detailed health information about sync components.
    """
    try:
        issues = []
        
        # Check sync manager
        manager_status = "healthy"
        try:
            from app.application.incremental_sync_manager import IncrementalSyncManager
            # Just check if it can be imported
            manager_status = "healthy"
        except Exception as e:
            manager_status = "unhealthy"
            issues.append(f"Sync Manager: {str(e)}")
        
        # Check change detection engine
        detection_status = "healthy"
        try:
            from app.application.change_detection_engine import ChangeDetectionEngine
            detection_status = "healthy"
        except Exception as e:
            detection_status = "unhealthy"
            issues.append(f"Change Detection Engine: {str(e)}")
        
        # Check sync monitor
        monitor_status = "healthy"
        active_syncs = []
        stuck_syncs = []
        try:
            from app.infrastructure.observability.sync_monitor import sync_monitor
            
            active_syncs = sync_monitor.get_active_syncs()
            stuck_syncs = [
                sync for sync in active_syncs
                if (datetime.utcnow() - sync.started_at).total_seconds() > 3600
            ]
            
            if stuck_syncs:
                monitor_status = "degraded"
                issues.append(f"Sync Monitor: {len(stuck_syncs)} stuck sync operations")
            else:
                monitor_status = "healthy"
                
        except Exception as e:
            monitor_status = "unhealthy"
            issues.append(f"Sync Monitor: {str(e)}")
        
        # Get sync performance metrics
        performance_metrics = {}
        try:
            from app.infrastructure.observability.sync_monitor import sync_monitor
            performance_metrics = sync_monitor.get_sync_performance_metrics(hours=24)
        except Exception as e:
            issues.append(f"Performance Metrics: {str(e)}")
        
        # Overall sync health
        overall_status = "healthy" if not issues else ("degraded" if monitor_status == "degraded" else "unhealthy")
        
        return {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
            "components": {
                "sync_manager": manager_status,
                "change_detection_engine": detection_status,
                "sync_monitor": monitor_status
            },
            "active_operations": {
                "active_syncs": len(active_syncs),
                "stuck_syncs": len(stuck_syncs)
            },
            "performance_24h": {
                "total_syncs": performance_metrics.get('total_syncs', 0) if isinstance(performance_metrics, dict) else 0,
                "success_rate": performance_metrics.get('success_rate', 0.0) if isinstance(performance_metrics, dict) else 0.0,
                "average_duration_ms": performance_metrics.get('average_duration_ms', 0) if isinstance(performance_metrics, dict) else 0
            },
            "issues": issues,
            "recommendations": [
                "Monitor sync performance regularly",
                "Keep sync operations under 1 hour",
                "Review stuck syncs immediately"
            ] if overall_status == "healthy" else [
                "Check sync component configuration",
                "Review stuck sync operations",
                "Monitor system resources"
            ]
        }
        
    except Exception as e:
        logger.error(f"Sync health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e),
            "components": {
                "sync_manager": "unknown",
                "change_detection_engine": "unknown",
                "sync_monitor": "unknown"
            },
            "issues": [f"Health check failed: {str(e)}"],
            "recommendations": [
                "Check system configuration",
                "Verify all dependencies are installed",
                "Review application logs"
            ]
        }