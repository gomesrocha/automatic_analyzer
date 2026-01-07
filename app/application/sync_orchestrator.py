"""Sync orchestrator for managing Azure DevOps synchronization workflows."""

import logging
from datetime import datetime
from typing import List, Optional, Union
from uuid import UUID

from app.domain.entities import Client, Project
from app.domain.exceptions import AdoClientError, DomainInvariantError
from app.domain.services import SyncWindowService
from app.domain.value_objects import SyncStats
from app.infrastructure.ado.client import AdoClient
from app.infrastructure.ado.service import AdoService
from app.infrastructure.persistence.repositories import (
    ClientRepository,
    ProjectRepository,
    RepositoryFactory,
)
from app.infrastructure.resilience import get_ado_resilient_client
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


class SyncOrchestrator:
    """Orchestrates synchronization of Azure DevOps data."""
    
    def __init__(self, repository_factory: RepositoryFactory):
        self.repository_factory = repository_factory
        self.resilient_client = get_ado_resilient_client()
        self.batch_size = settings.sync_batch_size
    
    async def sync_client(self, client_id: Union[int, UUID]) -> SyncStats:
        """Synchronize all data for a specific client."""
        start_time = datetime.utcnow()
        
        # Get client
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
        
        # Decrypt PAT early to avoid SQLAlchemy async issues
        from app.infrastructure.security.encryption import secret_manager
        decrypted_pat = secret_manager.decrypt_pat(client.pat)
        
        # Create a simple object to hold client data (avoid SQLAlchemy lazy loading issues)
        client_data = ClientData(client.id, client.name, client.organization, decrypted_pat)
        
        logger.info(
            f"Starting sync for client {client_data.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client_data.name,
                "organization": client_data.organization
            }
        )
        
        try:
            # Discover and sync projects (returns ProjectData objects)
            projects_data = await self._discover_and_sync_projects(client_data)
            
            # Sync stories for each project
            total_stats = SyncStats(
                client_id=str(client_id),
                projects_discovered=len(projects_data),
                stories_processed=0,
                stories_created=0,
                stories_updated=0,
                analyses_triggered=0,
                errors_count=0,
                duration_seconds=0.0
            )
            
            for project_data in projects_data:
                try:
                    project_stats = await self._sync_project_stories(client_data, project_data)
                    total_stats = self._merge_sync_stats(total_stats, project_stats)
                    
                except Exception as e:
                    logger.error(
                        f"Failed to sync project {project_data.name}: {e}",
                        extra={
                            "client_id": str(client_id),
                            "project_id": str(project_data.id),
                            "project_name": project_data.name,
                            "error": str(e)
                        }
                    )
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
            await client_repo.update_last_sync(client_id, datetime.utcnow())
            
            # Calculate final duration
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            final_stats = SyncStats(
                client_id=total_stats.client_id,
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
                    "stories_created": final_stats.stories_created,
                    "stories_updated": final_stats.stories_updated,
                    "analyses_triggered": final_stats.analyses_triggered,
                    "errors_count": final_stats.errors_count,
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
    
    async def sync_all_active_clients(self) -> List[SyncStats]:
        """Synchronize all active clients."""
        client_repo = self.repository_factory.client_repository()
        active_clients = await client_repo.get_active_clients()
        
        logger.info(
            f"Starting sync for {len(active_clients)} active clients",
            extra={"active_client_count": len(active_clients)}
        )
        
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
        
        # Log summary
        total_projects = sum(s.projects_discovered for s in results)
        total_stories = sum(s.stories_processed for s in results)
        total_errors = sum(s.errors_count for s in results)
        
        logger.info(
            f"Completed sync for all active clients",
            extra={
                "clients_processed": len(results),
                "total_projects": total_projects,
                "total_stories": total_stories,
                "total_errors": total_errors
            }
        )
        
        return results
    
    async def _discover_and_sync_projects(self, client_data: ClientData) -> List[ProjectData]:
        """Discover projects from ADO and sync to database."""
        
        # Discover projects from ADO directly (no nested functions)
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
                # Convert to ProjectData immediately to avoid SQLAlchemy lazy loading issues
                project_data = ProjectData(project.id, project.client_id, project.ado_id, project.name)
                synced_projects.append(project_data)
                
                logger.debug(
                    f"Synced project {ado_project.name}",
                    extra={
                        "client_id": str(client_data.id),
                        "project_id": str(project_data.id),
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
    
    async def _sync_project_stories(self, client_data, project_data) -> SyncStats:
        """Sync stories for a specific project."""
        from app.application.story_processor import StoryProcessor
        
        # Calculate sync window
        story_repo = self.repository_factory.story_repository()
        last_changed_date = await story_repo.get_latest_changed_date(project_data.id)
        since_date = SyncWindowService.calculate_sync_since(last_changed_date)
        
        logger.info(
            f"Syncing stories for project {project_data.name} since {since_date}",
            extra={
                "client_id": str(client_data.id),
                "project_id": str(project_data.id),
                "project_name": project_data.name,
                "since_date": since_date.isoformat() if since_date else None,
                "last_changed_date": last_changed_date.isoformat() if last_changed_date else None
            }
        )
        
        try:
            # PAT is already decrypted in client_data
            organization = client_data.organization
            decrypted_pat = client_data.pat
            
            # Get work items from ADO
            async def get_work_items():
                async with AdoClient() as ado_client:
                    ado_service = AdoService(ado_client)
                    return await ado_service.get_work_items_since(
                        organization,
                        project_data.ado_id,
                        decrypted_pat,
                        since_date,
                        self.batch_size
                    )
            
            work_items = await self.resilient_client.execute(get_work_items)
            
            if not work_items:
                logger.info(
                    f"No work items found for project {project_data.name}",
                    extra={
                        "client_id": str(client_data.id),
                        "project_id": str(project_data.id),
                        "project_name": project_data.name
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
            
            # Process stories
            story_processor = StoryProcessor(self.repository_factory)
            return await story_processor.process_work_items(
                client_data, project_data, work_items
            )
            
        except Exception as e:
            logger.error(
                f"Failed to sync stories for project {project_data.name}: {e}",
                extra={
                    "client_id": str(client_data.id),
                    "project_id": str(project_data.id),
                    "project_name": project_data.name,
                    "error": str(e)
                }
            )
            raise
    
    def _merge_sync_stats(self, stats1: SyncStats, stats2: SyncStats) -> SyncStats:
        """Merge two sync stats objects."""
        return SyncStats(
            client_id=stats1.client_id,
            projects_discovered=stats1.projects_discovered + stats2.projects_discovered,
            stories_processed=stats1.stories_processed + stats2.stories_processed,
            stories_created=stats1.stories_created + stats2.stories_created,
            stories_updated=stats1.stories_updated + stats2.stories_updated,
            analyses_triggered=stats1.analyses_triggered + stats2.analyses_triggered,
            errors_count=stats1.errors_count + stats2.errors_count,
            duration_seconds=max(stats1.duration_seconds, stats2.duration_seconds)
        )