"""Sync and reanalysis API endpoints."""

import logging
from typing import Union
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.models import (
    ErrorResponse,
    ReanalysisResultResponse,
    SyncStatsResponse,
)
from app.application.reanalysis_service import ReanalysisService
from app.application.sync_orchestrator_fixed import SyncOrchestratorFixed as SyncOrchestrator
from app.domain.exceptions import DomainInvariantError
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sync"])


@router.post("/manual-sync")
async def manual_sync_client(
    client_id: str = Query(..., description="Client ID (integer or UUID)"),
    session: AsyncSession = Depends(get_db_session)
) -> SyncStatsResponse:
    """Manually synchronize a specific client."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        repository_factory = RepositoryFactory(session)
        sync_orchestrator = SyncOrchestrator(repository_factory)
        
        logger.info(
            f"Starting manual sync for client {parsed_client_id}",
            extra={"client_id": str(parsed_client_id)}
        )
        
        stats = await sync_orchestrator.sync_client(parsed_client_id)
        
        logger.info(
            f"Manual sync completed for client {parsed_client_id}",
            extra={
                "client_id": str(parsed_client_id),
                "stories_processed": stats.stories_processed,
                "success_rate": stats.success_rate,
                "duration_seconds": stats.duration_seconds
            }
        )
        
        return SyncStatsResponse(
            client_id=stats.client_id,
            projects_discovered=stats.projects_discovered,
            stories_processed=stats.stories_processed,
            stories_created=stats.stories_created,
            stories_updated=stats.stories_updated,
            analyses_triggered=stats.analyses_triggered,
            errors_count=stats.errors_count,
            duration_seconds=stats.duration_seconds,
            success_rate=stats.success_rate
        )
        
    except DomainInvariantError as e:
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "CLIENT_NOT_FOUND",
                    "message": str(e)
                }
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "SYNC_ERROR",
                    "message": str(e)
                }
            )
    except Exception as e:
        logger.error(
            f"Sync failed for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "SYNC_FAILED",
                "message": f"Synchronization failed: {str(e)}"
            }
        )


def parse_client_id(client_id: str) -> Union[int, UUID]:
    """Parse client_id as either integer or UUID."""
    try:
        # Try to parse as integer first (for backward compatibility)
        return int(client_id)
    except ValueError:
        try:
            # Try to parse as UUID
            return UUID(client_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_CLIENT_ID",
                    "message": "client_id must be either an integer or a valid UUID"
                }
            )


async def background_sync_client(client_id: Union[int, UUID], session: AsyncSession):
    """Background task for client synchronization."""
    try:
        repository_factory = RepositoryFactory(session)
        sync_orchestrator = SyncOrchestrator(repository_factory)
        
        logger.info(
            f"Starting background sync for client {client_id}",
            extra={"client_id": str(client_id)}
        )
        
        stats = await sync_orchestrator.sync_client(client_id)
        
        logger.info(
            f"Background sync completed for client {client_id}",
            extra={
                "client_id": str(client_id),
                "stories_processed": stats.stories_processed,
                "success_rate": stats.success_rate,
                "duration_seconds": stats.duration_seconds
            }
        )
        
    except Exception as e:
        logger.error(
            f"Background sync failed for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )


async def background_reanalyze_stories(client_id: Union[int, UUID], session: AsyncSession):
    """Background task for story reanalysis."""
    try:
        repository_factory = RepositoryFactory(session)
        reanalysis_service = ReanalysisService(repository_factory)
        
        logger.info(
            f"Starting background reanalysis for client {client_id}",
            extra={"client_id": str(client_id)}
        )
        
        result = await reanalysis_service.reanalyze_client_stories(client_id)
        
        logger.info(
            f"Background reanalysis completed for client {client_id}",
            extra={
                "client_id": str(client_id),
                "total_stories": result.total_stories,
                "successful_analyses": result.successful_analyses,
                "success_rate": result.success_rate,
                "duration_seconds": result.duration_seconds
            }
        )
        
    except Exception as e:
        logger.error(
            f"Background reanalysis failed for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )


@router.post(
    "/sync/client",
    response_model=SyncStatsResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Client not found"},
        400: {"model": ErrorResponse, "description": "Sync error"}
    }
)
async def sync_client_by_query(
    client_id: str = Query(..., description="Client ID (integer or UUID)"),
    session: AsyncSession = Depends(get_db_session)
) -> SyncStatsResponse:
    """Synchronize a specific client (synchronous operation)."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        repository_factory = RepositoryFactory(session)
        sync_orchestrator = SyncOrchestrator(repository_factory)
        
        logger.info(
            f"Starting manual sync for client {parsed_client_id}",
            extra={"client_id": str(parsed_client_id)}
        )
        
        stats = await sync_orchestrator.sync_client(parsed_client_id)
        
        logger.info(
            f"Manual sync completed for client {parsed_client_id}",
            extra={
                "client_id": str(parsed_client_id),
                "stories_processed": stats.stories_processed,
                "success_rate": stats.success_rate,
                "duration_seconds": stats.duration_seconds
            }
        )
        
        return SyncStatsResponse(
            client_id=stats.client_id,
            projects_discovered=stats.projects_discovered,
            stories_processed=stats.stories_processed,
            stories_created=stats.stories_created,
            stories_updated=stats.stories_updated,
            analyses_triggered=stats.analyses_triggered,
            errors_count=stats.errors_count,
            duration_seconds=stats.duration_seconds,
            success_rate=stats.success_rate
        )
        
    except DomainInvariantError as e:
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "CLIENT_NOT_FOUND",
                    "message": str(e)
                }
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "SYNC_ERROR",
                    "message": str(e)
                }
            )
    except Exception as e:
        logger.error(
            f"Sync failed for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "SYNC_FAILED",
                "message": f"Synchronization failed: {str(e)}"
            }
        )





@router.post(
    "/sync/all",
    response_model=dict,
    responses={
        202: {"description": "Sync started in background"}
    }
)
async def sync_all_clients(
    session: AsyncSession = Depends(get_db_session),
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> dict:
    """Synchronize all active clients (asynchronous operation)."""
    async def background_sync_all():
        try:
            repository_factory = RepositoryFactory(session)
            sync_orchestrator = SyncOrchestrator(repository_factory)
            
            logger.info("Starting sync for all active clients")
            
            results = await sync_orchestrator.sync_all_active_clients()
            
            total_stories = sum(r.stories_processed for r in results)
            total_errors = sum(r.errors_count for r in results)
            
            logger.info(
                f"Completed sync for all active clients",
                extra={
                    "clients_processed": len(results),
                    "total_stories": total_stories,
                    "total_errors": total_errors
                }
            )
            
        except Exception as e:
            logger.error(f"Sync all clients failed: {e}")
    
    background_tasks.add_task(background_sync_all)
    
    return {
        "message": "Synchronization started for all active clients",
        "status": "accepted"
    }


@router.post(
    "/clients/reanalyze-stories",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        202: {"description": "Reanalysis started in background"},
        404: {"model": ErrorResponse, "description": "Client not found"}
    }
)
async def reanalyze_client_stories(
    client_id: str = Query(..., description="Client ID (integer or UUID)"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    session: AsyncSession = Depends(get_db_session)
) -> dict:
    """Reanalyze all stories for a client (asynchronous operation)."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        # Validate client exists
        repository_factory = RepositoryFactory(session)
        client_repo = repository_factory.client_repository()
        client = await client_repo.get_by_id(parsed_client_id)
        
        if not client:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "CLIENT_NOT_FOUND",
                    "message": f"Client {parsed_client_id} not found"
                }
            )
        
        # Start reanalysis in background
        background_tasks.add_task(background_reanalyze_stories, parsed_client_id, session)
        
        logger.info(
            f"Started reanalysis for client {client.name}",
            extra={
                "client_id": str(parsed_client_id),
                "client_name": client.name
            }
        )
        
        return {
            "message": f"Reanalysis started for client {client.name}",
            "client_id": str(parsed_client_id),
            "status": "accepted"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to start reanalysis for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "REANALYSIS_START_FAILED",
                "message": f"Failed to start reanalysis: {str(e)}"
            }
        )


@router.get(
    "/clients/reanalysis-status",
    response_model=dict,
    responses={
        404: {"model": ErrorResponse, "description": "Client not found"}
    }
)
async def get_reanalysis_status(
    client_id: str = Query(..., description="Client ID (integer or UUID)"),
    session: AsyncSession = Depends(get_db_session)
) -> dict:
    """Get reanalysis status for a client."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        repository_factory = RepositoryFactory(session)
        reanalysis_service = ReanalysisService(repository_factory)
        
        status_info = await reanalysis_service.get_reanalysis_status(parsed_client_id)
        
        return status_info
        
    except DomainInvariantError as e:
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "CLIENT_NOT_FOUND",
                    "message": str(e)
                }
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "STATUS_ERROR",
                    "message": str(e)
                }
            )
    except Exception as e:
        logger.error(
            f"Failed to get reanalysis status for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "STATUS_FAILED",
                "message": f"Failed to get status: {str(e)}"
            }
        )


@router.get(
    "/clients/reanalysis-candidates",
    response_model=dict,
    responses={
        404: {"model": ErrorResponse, "description": "Client not found"}
    }
)
async def get_reanalysis_candidates(
    client_id: str = Query(..., description="Client ID (integer or UUID)"),
    min_age_days: int = 30,
    max_results: int = 100,
    session: AsyncSession = Depends(get_db_session)
) -> dict:
    """Get stories that are candidates for reanalysis."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        repository_factory = RepositoryFactory(session)
        reanalysis_service = ReanalysisService(repository_factory)
        
        candidates = await reanalysis_service.get_reanalysis_candidates(
            parsed_client_id, min_age_days, max_results
        )
        
        return {
            "client_id": str(parsed_client_id),
            "candidate_count": len(candidates),
            "min_age_days": min_age_days,
            "candidates": [
                {
                    "story_id": str(story.id),
                    "title": story.title,
                    "ado_id": story.ado_id,
                    "changed_date": story.changed_date.isoformat(),
                    "updated_at": story.updated_at.isoformat()
                }
                for story in candidates
            ]
        }
        
    except DomainInvariantError as e:
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "CLIENT_NOT_FOUND",
                    "message": str(e)
                }
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "CANDIDATES_ERROR",
                    "message": str(e)
                }
            )
    except Exception as e:
        logger.error(
            f"Failed to get reanalysis candidates for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "CANDIDATES_FAILED",
                "message": f"Failed to get candidates: {str(e)}"
            }
        )