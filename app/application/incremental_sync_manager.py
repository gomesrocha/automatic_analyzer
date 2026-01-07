"""Incremental synchronization manager for Azure DevOps work items."""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from app.domain.entities import Client, Project
from app.domain.sync_entities import SyncHistory
from app.domain.invest_value_objects import IncrementalSyncResult, SyncType, SyncStatus
from app.infrastructure.ado.service import AdoService
from app.infrastructure.ado.client import WorkItemResponse
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.change_detection_engine import ChangeDetectionEngine
from app.application.story_processor import StoryProcessor

logger = logging.getLogger(__name__)


class IncrementalSyncManager:
    """Manages incremental synchronization with Azure DevOps."""
    
    def __init__(
        self, 
        ado_service: AdoService, 
        repository_factory: RepositoryFactory,
        story_processor: StoryProcessor
    ):
        self.ado_service = ado_service
        self.repository_factory = repository_factory
        self.story_processor = story_processor
        self.change_detector = ChangeDetectionEngine(repository_factory)
        
        # Configuration
        self.batch_size = 100
        self.max_retries = 3
        self.retry_delay_seconds = 5
    
    async def sync_project_incremental(
        self, 
        client: Client, 
        project: Project,
        force_full_sync: bool = False
    ) -> IncrementalSyncResult:
        """Perform incremental sync for a project."""
        
        logger.info(
            f"Starting incremental sync for project {project.name}",
            extra={
                "client_id": client.id,
                "project_id": project.id,
                "project_name": project.name,
                "force_full_sync": force_full_sync
            }
        )
        
        # Create sync history record
        sync_history = SyncHistory(
            project_id=project.id,
            sync_type=SyncType.FULL.value if force_full_sync else SyncType.INCREMENTAL.value,
            started_at=datetime.utcnow(),
            status=SyncStatus.RUNNING.value
        )
        
        sync_history_repo = self.repository_factory.sync_history_repository()
        sync_history = await sync_history_repo.create(sync_history)
        
        try:
            # Get last sync timestamp
            last_sync = await self._get_last_sync_timestamp(project.id)
            
            if force_full_sync or not last_sync:
                logger.info(
                    f"Performing full sync for project {project.name}",
                    extra={
                        "project_id": project.id,
                        "reason": "forced" if force_full_sync else "no_previous_sync"
                    }
                )
                result = await self._perform_full_sync(client, project, sync_history)
            else:
                logger.info(
                    f"Performing incremental sync for project {project.name}",
                    extra={
                        "project_id": project.id,
                        "last_sync": last_sync.isoformat()
                    }
                )
                result = await self._perform_incremental_sync(client, project, last_sync, sync_history)
            
            # Update sync history
            sync_history.mark_completed(success=True)
            sync_history.update_stats(
                items_checked=result.items_checked,
                items_changed=result.items_changed,
                items_processed=result.items_processed,
                errors_count=result.errors_count
            )
            await sync_history_repo.update(sync_history)
            
            logger.info(
                f"Incremental sync completed for project {project.name}",
                extra={
                    "project_id": project.id,
                    "sync_type": result.sync_type.value,
                    "items_checked": result.items_checked,
                    "items_changed": result.items_changed,
                    "items_processed": result.items_processed,
                    "errors_count": result.errors_count,
                    "duration_seconds": result.duration_seconds,
                    "success_rate": result.success_rate
                }
            )
            
            return result
            
        except Exception as e:
            logger.error(
                f"Incremental sync failed for project {project.name}: {e}",
                extra={
                    "project_id": project.id,
                    "error": str(e)
                }
            )
            
            # Update sync history with error
            sync_history.mark_failed(str(e))
            await sync_history_repo.update(sync_history)
            
            # Return failed result
            result = IncrementalSyncResult(
                project_id=project.id,
                sync_type=SyncType.FULL if force_full_sync else SyncType.INCREMENTAL
            )
            result.mark_completed(success=False, error_message=str(e))
            return result
    
    async def _get_last_sync_timestamp(self, project_id: int) -> Optional[datetime]:
        """Get timestamp of last successful sync for project."""
        try:
            sync_history_repo = self.repository_factory.sync_history_repository()
            last_sync = await sync_history_repo.get_last_successful_sync(project_id)
            
            if last_sync and last_sync.last_successful_sync:
                return last_sync.last_successful_sync
            
            return None
            
        except Exception as e:
            logger.warning(
                f"Failed to get last sync timestamp for project {project_id}: {e}",
                extra={"project_id": project_id, "error": str(e)}
            )
            return None
    
    async def _perform_full_sync(
        self, 
        client: Client, 
        project: Project, 
        sync_history: SyncHistory
    ) -> IncrementalSyncResult:
        """Perform full synchronization."""
        
        result = IncrementalSyncResult(
            project_id=project.id,
            sync_type=SyncType.FULL
        )
        
        try:
            # Get all work items for the project
            all_work_items = await self.ado_service.get_work_items_for_project(
                client.organization,
                project.ado_id,
                client.pat
            )
            
            result.items_checked = len(all_work_items)
            result.items_changed = len(all_work_items)  # All items are "changed" in full sync
            
            # Process all work items
            await self._process_work_items_batch(
                client, project, all_work_items, result
            )
            
            result.mark_completed(success=True)
            return result
            
        except Exception as e:
            logger.error(
                f"Full sync failed for project {project.id}: {e}",
                extra={"project_id": project.id, "error": str(e)}
            )
            result.mark_completed(success=False, error_message=str(e))
            return result
    
    async def _perform_incremental_sync(
        self,
        client: Client,
        project: Project,
        last_sync: datetime,
        sync_history: SyncHistory
    ) -> IncrementalSyncResult:
        """Perform incremental synchronization."""
        
        result = IncrementalSyncResult(
            project_id=project.id,
            sync_type=SyncType.INCREMENTAL
        )
        
        try:
            # Query ADO for changes since last sync
            changed_items = await self.ado_service.get_changed_work_items(
                client.organization,
                project.ado_id,
                since=last_sync,
                pat=client.pat
            )
            
            result.items_checked = len(changed_items)
            
            if not changed_items:
                logger.info(
                    f"No changes found for project {project.name} since {last_sync}",
                    extra={
                        "project_id": project.id,
                        "last_sync": last_sync.isoformat()
                    }
                )
                result.mark_completed(success=True)
                return result
            
            # Filter items that actually need processing
            items_to_process = []
            for item in changed_items:
                try:
                    change_result = await self.change_detector.analyze_changes(item, last_sync)
                    if change_result.needs_processing:
                        items_to_process.append(item)
                        result.items_changed += 1
                        
                        logger.debug(
                            f"Item {item.id} needs processing",
                            extra={
                                "item_id": item.id,
                                "change_reasons": change_result.change_reasons
                            }
                        )
                    
                except Exception as e:
                    logger.warning(
                        f"Failed to analyze changes for item {item.id}: {e}",
                        extra={"item_id": item.id, "error": str(e)}
                    )
                    result.add_error(str(item.id), f"Change analysis failed: {e}")
            
            # Process items that need updates
            if items_to_process:
                await self._process_work_items_batch(
                    client, project, items_to_process, result
                )
            
            result.mark_completed(success=True)
            return result
            
        except Exception as e:
            logger.error(
                f"Incremental sync failed for project {project.id}: {e}",
                extra={"project_id": project.id, "error": str(e)}
            )
            result.mark_completed(success=False, error_message=str(e))
            return result
    
    async def _process_work_items_batch(
        self,
        client: Client,
        project: Project,
        work_items: List[WorkItemResponse],
        result: IncrementalSyncResult
    ) -> None:
        """Process work items in batches."""
        
        # Process in batches to avoid overwhelming the system
        for i in range(0, len(work_items), self.batch_size):
            batch = work_items[i:i + self.batch_size]
            
            logger.debug(
                f"Processing batch {i // self.batch_size + 1} of {len(work_items) // self.batch_size + 1}",
                extra={
                    "project_id": project.id,
                    "batch_size": len(batch),
                    "batch_start": i
                }
            )
            
            try:
                # Use existing story processor to handle the work items
                # Convert to the format expected by story processor
                client_data = type('ClientData', (), {
                    'id': client.id,
                    'organization': client.organization,
                    'pat': client.pat
                })()
                
                project_data = type('ProjectData', (), {
                    'id': project.id,
                    'name': project.name,
                    'ado_id': project.ado_id
                })()
                
                batch_stats = await self.story_processor.process_work_items(
                    client_data, project_data, batch
                )
                
                # Update result with batch stats
                result.items_processed += batch_stats.stories_processed
                result.errors_count += batch_stats.errors_count
                
                logger.debug(
                    f"Batch processed successfully",
                    extra={
                        "project_id": project.id,
                        "batch_processed": batch_stats.stories_processed,
                        "batch_errors": batch_stats.errors_count
                    }
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to process batch for project {project.id}: {e}",
                    extra={
                        "project_id": project.id,
                        "batch_size": len(batch),
                        "error": str(e)
                    }
                )
                
                # Add errors for all items in failed batch
                for item in batch:
                    result.add_error(str(item.id), f"Batch processing failed: {e}")
    
    async def get_sync_history(
        self, 
        project_id: int, 
        limit: int = 10
    ) -> List[SyncHistory]:
        """Get sync history for a project."""
        try:
            sync_history_repo = self.repository_factory.sync_history_repository()
            return await sync_history_repo.get_by_project(project_id, limit=limit)
            
        except Exception as e:
            logger.error(
                f"Failed to get sync history for project {project_id}: {e}",
                extra={"project_id": project_id, "error": str(e)}
            )
            return []
    
    async def get_sync_statistics(self, project_id: int) -> dict:
        """Get sync statistics for a project."""
        try:
            sync_history_repo = self.repository_factory.sync_history_repository()
            
            # Get recent sync history
            recent_syncs = await sync_history_repo.get_by_project(project_id, limit=30)
            
            if not recent_syncs:
                return {
                    "project_id": project_id,
                    "total_syncs": 0,
                    "successful_syncs": 0,
                    "failed_syncs": 0,
                    "last_sync": None,
                    "average_duration": None,
                    "average_items_processed": None
                }
            
            successful_syncs = [s for s in recent_syncs if s.is_completed]
            failed_syncs = [s for s in recent_syncs if s.is_failed]
            
            # Calculate averages for successful syncs
            avg_duration = None
            avg_items = None
            
            if successful_syncs:
                durations = [s.duration_seconds for s in successful_syncs if s.duration_seconds]
                if durations:
                    avg_duration = sum(durations) / len(durations)
                
                avg_items = sum(s.items_processed for s in successful_syncs) / len(successful_syncs)
            
            return {
                "project_id": project_id,
                "total_syncs": len(recent_syncs),
                "successful_syncs": len(successful_syncs),
                "failed_syncs": len(failed_syncs),
                "last_sync": recent_syncs[0].started_at.isoformat() if recent_syncs else None,
                "average_duration_seconds": avg_duration,
                "average_items_processed": avg_items,
                "success_rate": len(successful_syncs) / len(recent_syncs) if recent_syncs else 0
            }
            
        except Exception as e:
            logger.error(
                f"Failed to get sync statistics for project {project_id}: {e}",
                extra={"project_id": project_id, "error": str(e)}
            )
            return {"project_id": project_id, "error": str(e)}
    
    def configure_sync_settings(
        self, 
        batch_size: int = 100, 
        max_retries: int = 3, 
        retry_delay_seconds: int = 5
    ) -> None:
        """Configure sync settings."""
        self.batch_size = max(1, min(1000, batch_size))
        self.max_retries = max(0, min(10, max_retries))
        self.retry_delay_seconds = max(1, min(300, retry_delay_seconds))
        
        logger.info(
            "Sync settings updated",
            extra={
                "batch_size": self.batch_size,
                "max_retries": self.max_retries,
                "retry_delay_seconds": self.retry_delay_seconds
            }
        )