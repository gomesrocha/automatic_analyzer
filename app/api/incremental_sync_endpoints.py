"""API endpoints for incremental synchronization functionality."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel, Field

from app.api.dependencies import get_repository_factory
from app.application.sync_orchestrator_fixed import SyncOrchestratorFixed
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sync", tags=["Incremental Sync"])


class IncrementalSyncRequest(BaseModel):
    """Request model for incremental sync."""
    force_full_sync: bool = Field(default=False, description="Force full synchronization instead of incremental")
    batch_size: Optional[int] = Field(default=100, ge=1, le=1000, description="Batch size for processing")


class SyncStatusResponse(BaseModel):
    """Response model for sync status."""
    client_id: str
    client_name: str
    is_active: bool
    last_sync_at: Optional[str] = None
    projects_count: int
    projects: list


class SyncHistoryResponse(BaseModel):
    """Response model for sync history."""
    project_id: int
    sync_records: list
    statistics: dict


@router.post("/clients/{client_id}/incremental")
async def sync_client_incremental(
    client_id: int,
    request: IncrementalSyncRequest,
    background_tasks: BackgroundTasks,
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Perform incremental synchronization for a client."""
    try:
        # Verify client exists
        client_repo = repository_factory.client_repository()
        client = await client_repo.get_by_id(client_id)
        
        if not client:
            raise HTTPException(status_code=404, detail=f"Client {client_id} not found")
        
        if not client.is_active:
            raise HTTPException(status_code=400, detail=f"Client {client_id} is not active")
        
        # Initialize sync orchestrator
        sync_orchestrator = SyncOrchestratorFixed(repository_factory)
        
        # Configure sync settings if provided
        if request.batch_size:
            sync_orchestrator.configure_incremental_sync(batch_size=request.batch_size)
        
        # Start sync in background
        background_tasks.add_task(
            _perform_client_sync,
            sync_orchestrator,
            client_id,
            request.force_full_sync
        )
        
        return {
            "message": f"Incremental sync started for client {client_id}",
            "client_id": str(client_id),
            "client_name": client.name,
            "sync_type": "full" if request.force_full_sync else "incremental",
            "status": "started",
            "batch_size": request.batch_size
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to start incremental sync for client {client_id}: {e}",
            extra={"client_id": client_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.post("/projects/{project_id}/incremental")
async def sync_project_incremental(
    project_id: int,
    request: IncrementalSyncRequest,
    background_tasks: BackgroundTasks,
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Perform incremental synchronization for a specific project."""
    try:
        # Verify project exists
        project_repo = repository_factory.project_repository()
        project = await project_repo.get_by_id(project_id)
        
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get client
        client_repo = repository_factory.client_repository()
        client = await client_repo.get_by_id(project.client_id)
        
        if not client or not client.is_active:
            raise HTTPException(status_code=400, detail="Client is not active")
        
        # Initialize sync orchestrator
        sync_orchestrator = SyncOrchestratorFixed(repository_factory)
        
        # Configure sync settings if provided
        if request.batch_size:
            sync_orchestrator.configure_incremental_sync(batch_size=request.batch_size)
        
        # Start project sync in background
        background_tasks.add_task(
            _perform_project_sync,
            sync_orchestrator,
            client,
            project,
            request.force_full_sync
        )
        
        return {
            "message": f"Incremental sync started for project {project.name}",
            "project_id": project_id,
            "project_name": project.name,
            "client_id": str(client.id),
            "sync_type": "full" if request.force_full_sync else "incremental",
            "status": "started",
            "batch_size": request.batch_size
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to start incremental sync for project {project_id}: {e}",
            extra={"project_id": project_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/clients/{client_id}/status", response_model=SyncStatusResponse)
async def get_client_sync_status(
    client_id: int,
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get synchronization status for a client."""
    try:
        # Initialize sync orchestrator
        sync_orchestrator = SyncOrchestratorFixed(repository_factory)
        
        # Get sync status
        status = await sync_orchestrator.get_sync_status(client_id)
        
        if "error" in status:
            raise HTTPException(status_code=404, detail=status["error"])
        
        return SyncStatusResponse(
            client_id=status["client_id"],
            client_name=status["client_name"],
            is_active=status["is_active"],
            last_sync_at=status["last_sync_at"],
            projects_count=status["projects_count"],
            projects=status["projects"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get sync status for client {client_id}: {e}",
            extra={"client_id": client_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/projects/{project_id}/history", response_model=SyncHistoryResponse)
async def get_project_sync_history(
    project_id: int,
    limit: int = Query(10, ge=1, le=100, description="Maximum number of sync records to return"),
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get synchronization history for a project."""
    try:
        # Verify project exists
        project_repo = repository_factory.project_repository()
        project = await project_repo.get_by_id(project_id)
        
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Initialize sync orchestrator
        sync_orchestrator = SyncOrchestratorFixed(repository_factory)
        
        # Get sync history
        sync_history = await sync_orchestrator.incremental_sync_manager.get_sync_history(
            project_id, limit=limit
        )
        
        # Get sync statistics
        sync_stats = await sync_orchestrator.incremental_sync_manager.get_sync_statistics(
            project_id
        )
        
        # Format sync records
        sync_records = [
            {
                "id": sync.id,
                "sync_type": sync.sync_type,
                "status": sync.status,
                "started_at": sync.started_at.isoformat(),
                "completed_at": sync.completed_at.isoformat() if sync.completed_at else None,
                "items_checked": sync.items_checked,
                "items_changed": sync.items_changed,
                "items_processed": sync.items_processed,
                "errors_count": sync.errors_count,
                "duration_seconds": sync.duration_seconds,
                "success_rate": sync.success_rate,
                "error_message": sync.error_message
            }
            for sync in sync_history
        ]
        
        return SyncHistoryResponse(
            project_id=project_id,
            sync_records=sync_records,
            statistics=sync_stats
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get sync history for project {project_id}: {e}",
            extra={"project_id": project_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/running")
async def get_running_syncs(
    project_id: Optional[int] = Query(None, description="Filter by project ID"),
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get currently running synchronizations."""
    try:
        sync_history_repo = repository_factory.sync_history_repository()
        running_syncs = await sync_history_repo.get_running_syncs(project_id)
        
        results = []
        for sync in running_syncs:
            # Get project info
            project_repo = repository_factory.project_repository()
            project = await project_repo.get_by_id(sync.project_id)
            
            results.append({
                "sync_id": sync.id,
                "project_id": sync.project_id,
                "project_name": project.name if project else "Unknown",
                "sync_type": sync.sync_type,
                "started_at": sync.started_at.isoformat(),
                "items_processed": sync.items_processed,
                "errors_count": sync.errors_count,
                "duration_so_far": sync.duration_seconds or 0
            })
        
        return {
            "running_syncs_count": len(results),
            "running_syncs": results,
            "filter_project_id": project_id
        }
        
    except Exception as e:
        logger.error(f"Failed to get running syncs: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.delete("/projects/{project_id}/history")
async def cleanup_sync_history(
    project_id: int,
    keep_days: int = Query(30, ge=1, le=365, description="Number of days of history to keep"),
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Clean up old sync history records for a project."""
    try:
        # Verify project exists
        project_repo = repository_factory.project_repository()
        project = await project_repo.get_by_id(project_id)
        
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Cleanup old records
        sync_history_repo = repository_factory.sync_history_repository()
        deleted_count = await sync_history_repo.cleanup_old_records(project_id, keep_days)
        
        return {
            "message": f"Cleaned up {deleted_count} old sync history records",
            "project_id": project_id,
            "project_name": project.name,
            "deleted_records": deleted_count,
            "keep_days": keep_days
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to cleanup sync history for project {project_id}: {e}",
            extra={"project_id": project_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/health")
async def sync_health_check():
    """Health check for incremental sync functionality."""
    try:
        return {
            "status": "healthy",
            "service": "Incremental Sync",
            "features": [
                "Incremental synchronization",
                "Change detection",
                "Sync history tracking",
                "Background processing"
            ],
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
    except Exception as e:
        logger.error(f"Sync health check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Health check failed: {e}")


# Background task functions
async def _perform_client_sync(
    sync_orchestrator: SyncOrchestratorFixed,
    client_id: int,
    force_full_sync: bool
):
    """Background task to perform client synchronization."""
    try:
        logger.info(f"Starting background sync for client {client_id}")
        
        result = await sync_orchestrator.sync_client_incremental(
            client_id, force_full_sync
        )
        
        logger.info(
            f"Background sync completed for client {client_id}",
            extra={
                "client_id": client_id,
                "result": result
            }
        )
        
    except Exception as e:
        logger.error(
            f"Background sync failed for client {client_id}: {e}",
            extra={"client_id": client_id, "error": str(e)}
        )


async def _perform_project_sync(
    sync_orchestrator: SyncOrchestratorFixed,
    client,
    project,
    force_full_sync: bool
):
    """Background task to perform project synchronization."""
    try:
        logger.info(f"Starting background sync for project {project.id}")
        
        # Convert client to ClientData
        from app.application.sync_orchestrator_fixed import ClientData
        from app.infrastructure.security.encryption import secret_manager
        
        client_data = ClientData(
            id=client.id,
            name=client.name,
            organization=client.organization,
            pat=secret_manager.decrypt_pat(client.pat)
        )
        
        result = await sync_orchestrator.sync_project_incremental(
            client_data, project, force_full_sync
        )
        
        logger.info(
            f"Background sync completed for project {project.id}",
            extra={
                "project_id": project.id,
                "result": result.to_dict()
            }
        )
        
    except Exception as e:
        logger.error(
            f"Background sync failed for project {project.id}: {e}",
            extra={"project_id": project.id, "error": str(e)}
        )