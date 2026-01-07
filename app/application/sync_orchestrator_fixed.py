"""Enhanced sync orchestrator with incremental sync support."""

import logging
from datetime import datetime
from typing import List, Optional, Union
from uuid import UUID

from app.domain.entities import Client, Project
from app.domain.exceptions import AdoClientError, DomainInvariantError
from app.domain.services import SyncWindowService
from app.domain.value_objects import SyncStats
from app.domain.invest_value_objects import IncrementalSyncResult, SyncType
from app.infrastructure.ado.client import AdoClient
from app.infrastructure.ado.service import AdoService
from app.infrastructure.persistence.repositories import (
    ClientRepository,
    ProjectRepository,
    RepositoryFactory,
)
from app.infrastructure.resilience import get_ado_resilient_client
from app.application.incremental_sync_manager import IncrementalSyncManager
from app.application.story_processor import StoryProcessor
from app.settings.config import settings

logger = logging.getLogger(__name__)


class ClientData:
    """Simple data class to hold client information without SQLAlchemy lazy loading."""
    def __init__(self, id, name, organization, pat):
        self.id = id
        self.name = name
        self.organization = organization
        self.pat = pat


class ProjectData:
    """Simple data class to hold project information."""
    def __init__(self, id, client_id, ado_id, name):
        self.id = id
        self.client_id = client_id
        self.ado_id = ado_id
        self.name = name


class SyncOrchestratorFixed:
    """Enhanced orchestrator with incremental sync support."""
    
    def __init__(self, repository_factory: RepositoryFactory):
        self.repository_factory = repository_factory
        self.resilient_client = get_ado_resilient_client()
        self.batch_size = settings.sync_batch_size
        
        # Initialize incremental sync components
        self.ado_service = AdoService(None)  # Will be initialized per sync
        self.story_processor = StoryProcessor(repository_factory)
        self.incremental_sync_manager = IncrementalSyncManager(
            self.ado_service, repository_factory, self.story_processor
        )
    
    async def sync_client(self, client_id: Union[int, UUID]) -> SyncStats:
        """Synchronize all data for a specific client."""
        start_time = datetime.utcnow()
        
        # Get client and extract all data immediately
        client_repo = self.repository_factory.client_repository()
        client = await client_repo.get_by_id(client_id)
        
        if not client:
            raise DomainInvariantError(f"Client {client_id} not found")
        
        if not client.is_active:
            logger.warning(
                f"Skipping sync for inactive client {client_id}",
                extra={"client_id": str(client_id), "client_name": client.name}
            )
            return SyncStats(
                client_id=str(client_id),
                projects_discovered=0,
                stories_processed=0,
                stories_created=0,
                stories_updated=0,
                analyses_triggered=0,
                errors_count=0,
                duration_seconds=0.0
            )
        
        # Extract all client data immediately to avoid lazy loading issues
        from app.infrastructure.security.encryption import secret_manager
        
        client_data = ClientData(
            id=client.id,
            name=client.name,
            organization=client.organization,
            pat=secret_manager.decrypt_pat(client.pat)
        )
        
        logger.info(
            f"Starting sync for client {client_data.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client_data.name,
                "organization": client_data.organization
            }
        )
        
        try:
            # Discover and sync projects
            projects = await self._discover_and_sync_projects(client_data)
            
            # Sync stories for each project
            total_stats = SyncStats(
                client_id=str(client_id),
                projects_discovered=len(projects),
                stories_processed=0,
                stories_created=0,
                stories_updated=0,
                analyses_triggered=0,
                errors_count=0,
                duration_seconds=0.0
            )
            
            for project in projects:
                try:
                    project_stats = await self._sync_project_stories(client_data, project)
                    total_stats = self._merge_sync_stats(total_stats, project_stats)
                    
                except Exception as e:
                    logger.error(
                        f"Failed to sync stories for project {project.name}: {e}",
                        extra={
                            "client_id": str(client_id),
                            "project_id": str(project.id),
                            "project_name": project.name,
                            "error": str(e)
                        }
                    )
                    # Create new stats object with incremented error count
                    total_stats = SyncStats(
                        client_id=total_stats.client_id,
                        projects_discovered=total_stats.projects_discovered,
                        stories_processed=total_stats.stories_processed,
                        stories_created=total_stats.stories_created,
                        stories_updated=total_stats.stories_updated,
                        analyses_triggered=total_stats.analyses_triggered,
                        errors_count=total_stats.errors_count + 1,
                        duration_seconds=total_stats.duration_seconds
                    )
            
            # Update client last sync time
            client.last_sync_at = datetime.utcnow()
            await client_repo.update(client)
            
            duration = (datetime.utcnow() - start_time).total_seconds()
            final_stats = SyncStats(
                client_id=str(client_id),
                projects_discovered=total_stats.projects_discovered,
                stories_processed=total_stats.stories_processed,
                stories_created=total_stats.stories_created,
                stories_updated=total_stats.stories_updated,
                analyses_triggered=total_stats.analyses_triggered,
                errors_count=total_stats.errors_count,
                duration_seconds=duration
            )
            
            logger.info(
                f"Sync completed for client {client_data.name}",
                extra={
                    "client_id": str(client_id),
                    "client_name": client_data.name,
                    "duration_seconds": duration,
                    "projects_discovered": final_stats.projects_discovered,
                    "stories_processed": final_stats.stories_processed,
                    "success_rate": final_stats.success_rate
                }
            )
            
            return final_stats
            
        except Exception as e:
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.error(
                f"Sync failed for client {client_data.name}: {e}",
                extra={
                    "client_id": str(client_id),
                    "client_name": client_data.name,
                    "duration_seconds": duration,
                    "error": str(e)
                }
            )
            raise
    
    async def _discover_and_sync_projects(self, client_data: ClientData) -> List[ProjectData]:
        """Discover projects from ADO and sync to database."""
        
        # Discover projects from ADO
        async with AdoClient() as ado_client:
            ado_service = AdoService(ado_client)
            ado_projects = await ado_service.discover_projects(client_data.organization, client_data.pat)
        
        # Sync projects to database
        project_repo = self.repository_factory.project_repository()
        synced_projects = []
        
        for ado_project in ado_projects:
            try:
                project = await project_repo.upsert(
                    client_id=client_data.id,
                    ado_id=ado_project.id,
                    name=ado_project.name
                )
                
                # Convert to simple data object
                project_data = ProjectData(
                    id=project.id,
                    client_id=project.client_id,
                    ado_id=project.ado_id,
                    name=project.name
                )
                synced_projects.append(project_data)
                
                logger.debug(
                    f"Synced project {ado_project.name}",
                    extra={
                        "client_id": str(client_data.id),
                        "project_id": str(project.id),
                        "project_name": ado_project.name,
                        "ado_project_id": ado_project.id
                    }
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to sync project {ado_project.name}: {e}",
                    extra={
                        "client_id": str(client_data.id),
                        "project_name": ado_project.name,
                        "ado_project_id": ado_project.id,
                        "error": str(e)
                    }
                )
        
        logger.info(
            f"Discovered and synced {len(synced_projects)} projects for client {client_data.name}",
            extra={
                "client_id": str(client_data.id),
                "client_name": client_data.name,
                "projects_count": len(synced_projects)
            }
        )
        
        return synced_projects
    
    async def _sync_project_stories(self, client_data: ClientData, project: ProjectData) -> SyncStats:
        """Sync stories for a specific project."""
        from app.application.story_processor import StoryProcessor
        
        # Determine sync window - use project's last sync or 30 days ago
        from datetime import timedelta
        project_repo = self.repository_factory.project_repository()
        project_entity = await project_repo.get_by_id(project.id)
        
        if project_entity and project_entity.created_at:
            # Use project creation date or 30 days ago, whichever is more recent
            thirty_days_ago = datetime.utcnow() - timedelta(days=30)
            since_date = max(project_entity.created_at, thirty_days_ago)
        else:
            # Default to 30 days ago
            since_date = datetime.utcnow() - timedelta(days=30)
        
        logger.info(
            f"Syncing stories for project {project.name} since {since_date}",
            extra={
                "client_id": str(client_data.id),
                "project_id": str(project.id),
                "project_name": project.name,
                "last_changed_date": since_date.isoformat() if since_date else None
            }
        )
        
        try:
            # Get work items from ADO
            async with AdoClient() as ado_client:
                ado_service = AdoService(ado_client)
                work_items = await ado_service.get_work_items_since(
                    client_data.organization,
                    project.ado_id,
                    client_data.pat,
                    since_date,
                    self.batch_size
                )
            
            if not work_items:
                logger.info(
                    f"No work items found for project {project.name}",
                    extra={
                        "client_id": str(client_data.id),
                        "project_id": str(project.id),
                        "project_name": project.name
                    }
                )
                return SyncStats(
                    client_id=str(client_data.id),
                    projects_discovered=0,
                    stories_processed=0,
                    stories_created=0,
                    stories_updated=0,
                    analyses_triggered=0,
                    errors_count=0,
                    duration_seconds=0.0
                )
            
            # Process work items
            story_processor = StoryProcessor(self.repository_factory)
            return await story_processor.process_work_items(client_data, project, work_items)
            
        except Exception as e:
            logger.error(
                f"Failed to sync stories for project {project.name}: {e}",
                extra={
                    "client_id": str(client_data.id),
                    "project_id": str(project.id),
                    "project_name": project.name,
                    "error": str(e)
                }
            )
            raise
    
    def _merge_sync_stats(self, total: SyncStats, project: SyncStats) -> SyncStats:
        """Merge project sync stats into total stats."""
        return SyncStats(
            client_id=total.client_id,
            projects_discovered=total.projects_discovered,
            stories_processed=total.stories_processed + project.stories_processed,
            stories_created=total.stories_created + project.stories_created,
            stories_updated=total.stories_updated + project.stories_updated,
            analyses_triggered=total.analyses_triggered + project.analyses_triggered,
            errors_count=total.errors_count + project.errors_count,
            duration_seconds=total.duration_seconds + project.duration_seconds
        )
    
    async def sync_all_active_clients(self) -> List[SyncStats]:
        """Synchronize all active clients."""
        client_repo = self.repository_factory.client_repository()
        active_clients = await client_repo.get_active_clients()
        
        results = []
        for client in active_clients:
            try:
                stats = await self.sync_client(client.id)
                results.append(stats)
            except Exception as e:
                logger.error(
                    f"Failed to sync client {client.name}: {e}",
                    extra={
                        "client_id": str(client.id),
                        "client_name": client.name,
                        "error": str(e)
                    }
                )
                # Create error stats
                error_stats = SyncStats(
                    client_id=str(client.id),
                    projects_discovered=0,
                    stories_processed=0,
                    stories_created=0,
                    stories_updated=0,
                    analyses_triggered=0,
                    errors_count=1,
                    duration_seconds=0.0
                )
                results.append(error_stats)
        
        return results    
    a
sync def sync_client_incremental(
        self, 
        client_id: Union[int, UUID], 
        force_full_sync: bool = False
    ) -> dict:
        """Perform incremental synchronization for a client."""
        start_time = datetime.utcnow()
        
        # Get client data
        client_repo = self.repository_factory.client_repository()
        client = await client_repo.get_by_id(client_id)
        
        if not client:
            raise DomainInvariantError(f"Client {client_id} not found")
        
        if not client.is_active:
            logger.warning(
                f"Skipping incremental sync for inactive client {client_id}",
                extra={"client_id": str(client_id), "client_name": client.name}
            )
            return {
                "client_id": str(client_id),
                "sync_type": "skipped",
                "reason": "client_inactive",
                "projects_synced": 0,
                "total_items_processed": 0,
                "duration_seconds": 0.0
            }
        
        # Extract client data
        from app.infrastructure.security.encryption import secret_manager
        
        client_data = ClientData(
            id=client.id,
            name=client.name,
            organization=client.organization,
            pat=secret_manager.decrypt_pat(client.pat)
        )
        
        logger.info(
            f"Starting incremental sync for client {client_data.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client_data.name,
                "organization": client_data.organization,
                "force_full_sync": force_full_sync
            }
        )
        
        try:
            # Get all projects for the client
            project_repo = self.repository_factory.project_repository()
            projects = await project_repo.get_by_client(client.id)
            
            if not projects:
                logger.warning(
                    f"No projects found for client {client_data.name}",
                    extra={"client_id": str(client_id)}
                )
                return {
                    "client_id": str(client_id),
                    "sync_type": "incremental",
                    "projects_synced": 0,
                    "total_items_processed": 0,
                    "duration_seconds": 0.0,
                    "message": "No projects found"
                }
            
            # Sync each project incrementally
            sync_results = []
            total_items_processed = 0
            
            for project in projects:
                try:
                    project_result = await self.sync_project_incremental(
                        client_data, project, force_full_sync
                    )
                    sync_results.append(project_result)
                    total_items_processed += project_result.items_processed
                    
                except Exception as e:
                    logger.error(
                        f"Failed to sync project {project.name}: {e}",
                        extra={
                            "client_id": str(client_id),
                            "project_id": project.id,
                            "project_name": project.name,
                            "error": str(e)
                        }
                    )
                    
                    # Add failed result
                    failed_result = IncrementalSyncResult(
                        project_id=project.id,
                        sync_type=SyncType.FULL if force_full_sync else SyncType.INCREMENTAL
                    )
                    failed_result.mark_completed(success=False, error_message=str(e))
                    sync_results.append(failed_result)
            
            # Calculate summary
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            successful_syncs = [r for r in sync_results if r.status.value == "completed"]
            failed_syncs = [r for r in sync_results if r.status.value == "failed"]
            
            summary = {
                "client_id": str(client_id),
                "client_name": client_data.name,
                "sync_type": "full" if force_full_sync else "incremental",
                "projects_total": len(projects),
                "projects_successful": len(successful_syncs),
                "projects_failed": len(failed_syncs),
                "total_items_processed": total_items_processed,
                "duration_seconds": duration,
                "project_results": [r.to_dict() for r in sync_results]
            }
            
            # Update client last sync timestamp
            client.last_sync_at = end_time
            await client_repo.update(client)
            
            logger.info(
                f"Incremental sync completed for client {client_data.name}",
                extra={
                    "client_id": str(client_id),
                    "projects_successful": len(successful_syncs),
                    "projects_failed": len(failed_syncs),
                    "total_items_processed": total_items_processed,
                    "duration_seconds": duration
                }
            )
            
            return summary
            
        except Exception as e:
            logger.error(
                f"Incremental sync failed for client {client_data.name}: {e}",
                extra={
                    "client_id": str(client_id),
                    "error": str(e)
                }
            )
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return {
                "client_id": str(client_id),
                "client_name": client_data.name,
                "sync_type": "failed",
                "error": str(e),
                "duration_seconds": duration
            }
    
    async def sync_project_incremental(
        self,
        client_data: ClientData,
        project: Project,
        force_full_sync: bool = False
    ) -> IncrementalSyncResult:
        """Perform incremental sync for a single project."""
        
        logger.info(
            f"Starting incremental sync for project {project.name}",
            extra={
                "client_id": client_data.id,
                "project_id": project.id,
                "project_name": project.name,
                "force_full_sync": force_full_sync
            }
        )
        
        try:
            # Convert to Client entity for incremental sync manager
            client_entity = Client(
                id=client_data.id,
                name=client_data.name,
                organization=client_data.organization,
                pat=client_data.pat,
                is_active=True
            )
            
            # Use incremental sync manager
            result = await self.incremental_sync_manager.sync_project_incremental(
                client_entity, project, force_full_sync
            )
            
            logger.info(
                f"Incremental sync completed for project {project.name}",
                extra={
                    "client_id": client_data.id,
                    "project_id": project.id,
                    "sync_type": result.sync_type.value,
                    "items_processed": result.items_processed,
                    "items_changed": result.items_changed,
                    "errors_count": result.errors_count,
                    "duration_seconds": result.duration_seconds
                }
            )
            
            return result
            
        except Exception as e:
            logger.error(
                f"Incremental sync failed for project {project.name}: {e}",
                extra={
                    "client_id": client_data.id,
                    "project_id": project.id,
                    "project_name": project.name,
                    "error": str(e)
                }
            )
            
            # Return failed result
            failed_result = IncrementalSyncResult(
                project_id=project.id,
                sync_type=SyncType.FULL if force_full_sync else SyncType.INCREMENTAL
            )
            failed_result.mark_completed(success=False, error_message=str(e))
            return failed_result
    
    async def get_sync_status(self, client_id: Union[int, UUID]) -> dict:
        """Get sync status for a client."""
        try:
            client_repo = self.repository_factory.client_repository()
            client = await client_repo.get_by_id(client_id)
            
            if not client:
                return {"error": f"Client {client_id} not found"}
            
            # Get projects for the client
            project_repo = self.repository_factory.project_repository()
            projects = await project_repo.get_by_client(client.id)
            
            # Get sync history for each project
            project_statuses = []
            for project in projects:
                sync_history = await self.incremental_sync_manager.get_sync_history(
                    project.id, limit=5
                )
                
                sync_stats = await self.incremental_sync_manager.get_sync_statistics(
                    project.id
                )
                
                project_statuses.append({
                    "project_id": project.id,
                    "project_name": project.name,
                    "last_sync": sync_history[0].started_at.isoformat() if sync_history else None,
                    "sync_statistics": sync_stats,
                    "recent_syncs": [
                        {
                            "id": sync.id,
                            "sync_type": sync.sync_type,
                            "status": sync.status,
                            "started_at": sync.started_at.isoformat(),
                            "completed_at": sync.completed_at.isoformat() if sync.completed_at else None,
                            "items_processed": sync.items_processed,
                            "errors_count": sync.errors_count
                        }
                        for sync in sync_history
                    ]
                })
            
            return {
                "client_id": str(client_id),
                "client_name": client.name,
                "is_active": client.is_active,
                "last_sync_at": client.last_sync_at.isoformat() if client.last_sync_at else None,
                "projects_count": len(projects),
                "projects": project_statuses
            }
            
        except Exception as e:
            logger.error(
                f"Failed to get sync status for client {client_id}: {e}",
                extra={"client_id": str(client_id), "error": str(e)}
            )
            return {"error": str(e)}
    
    def configure_incremental_sync(
        self,
        batch_size: int = 100,
        max_retries: int = 3,
        retry_delay_seconds: int = 5
    ) -> None:
        """Configure incremental sync settings."""
        self.incremental_sync_manager.configure_sync_settings(
            batch_size=batch_size,
            max_retries=max_retries,
            retry_delay_seconds=retry_delay_seconds
        )
        
        logger.info(
            "Incremental sync configuration updated",
            extra={
                "batch_size": batch_size,
                "max_retries": max_retries,
                "retry_delay_seconds": retry_delay_seconds
            }
        )