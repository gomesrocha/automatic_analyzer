"""Sync history initialization service for existing projects."""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from app.domain.entities import Project
from app.domain.sync_entities import SyncHistory, SyncStatus, SyncType
from app.infrastructure.persistence.repositories import (
    ProjectRepository,
    SyncHistoryRepository,
    StoryRepository
)

logger = logging.getLogger(__name__)


class SyncHistoryInitializer:
    """Service to initialize sync history for existing projects."""
    
    def __init__(
        self,
        project_repository: ProjectRepository,
        sync_history_repository: SyncHistoryRepository,
        story_repository: StoryRepository
    ):
        self.project_repository = project_repository
        self.sync_history_repository = sync_history_repository
        self.story_repository = story_repository
    
    async def initialize_all_projects(self) -> Dict[str, Any]:
        """
        Initialize sync history for all projects that don't have it.
        
        Returns:
            Dict with initialization results
        """
        logger.info("Starting sync history initialization for all projects")
        
        try:
            # Get all projects
            projects = await self.project_repository.get_all()
            
            results = {
                "total_projects": len(projects),
                "initialized_projects": 0,
                "skipped_projects": 0,
                "failed_projects": 0,
                "errors": []
            }
            
            for project in projects:
                try:
                    # Check if project already has sync history
                    existing_history = await self.sync_history_repository.get_latest_by_project(
                        project.id
                    )
                    
                    if existing_history:
                        logger.debug(f"Project {project.id} already has sync history, skipping")
                        results["skipped_projects"] += 1
                        continue
                    
                    # Initialize sync history for this project
                    await self.initialize_project_sync_history(project)
                    results["initialized_projects"] += 1
                    
                    logger.info(f"Initialized sync history for project {project.id} ({project.name})")
                    
                except Exception as e:
                    logger.error(f"Failed to initialize sync history for project {project.id}: {e}")
                    results["failed_projects"] += 1
                    results["errors"].append({
                        "project_id": project.id,
                        "project_name": project.name,
                        "error": str(e)
                    })
            
            logger.info(
                f"Sync history initialization completed: "
                f"{results['initialized_projects']} initialized, "
                f"{results['skipped_projects']} skipped, "
                f"{results['failed_projects']} failed"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error during sync history initialization: {e}")
            raise
    
    async def initialize_project_sync_history(self, project: Project) -> SyncHistory:
        """
        Initialize sync history for a specific project.
        
        Args:
            project: Project to initialize sync history for
            
        Returns:
            Created SyncHistory record
        """
        logger.info(f"Initializing sync history for project {project.id} ({project.name})")
        
        try:
            # Get project statistics
            total_stories = await self.story_repository.count_by_project(project.id)
            
            # Estimate last sync time based on story creation dates
            last_sync_time = await self._estimate_last_sync_time(project.id)
            
            # Create baseline sync history record
            sync_history = SyncHistory(
                project_id=project.id,
                sync_type=SyncType.FULL,
                status=SyncStatus.COMPLETED,
                started_at=last_sync_time,
                completed_at=last_sync_time,
                total_items=total_stories,
                processed_items=total_stories,
                new_items=total_stories,
                updated_items=0,
                unchanged_items=0,
                error_items=0,
                duration_seconds=0,  # Baseline sync, no actual duration
                items_per_second=0.0,
                last_sync_timestamp=last_sync_time,
                change_detection_summary={
                    "total_checked": total_stories,
                    "meaningful_changes": total_stories,
                    "metadata_only_changes": 0,
                    "no_changes": 0
                },
                performance_metrics={
                    "api_calls": 0,
                    "avg_response_time_ms": 0,
                    "cache_hit_rate": 0.0,
                    "memory_usage_mb": 0
                },
                error_summary=None,
                notes="Baseline sync history initialized for existing project"
            )
            
            # Save to database
            created_history = await self.sync_history_repository.create(sync_history)
            
            logger.info(
                f"Created baseline sync history for project {project.id} "
                f"with {total_stories} stories, last sync: {last_sync_time}"
            )
            
            return created_history
            
        except Exception as e:
            logger.error(f"Error initializing sync history for project {project.id}: {e}")
            raise
    
    async def _estimate_last_sync_time(self, project_id: int) -> datetime:
        """
        Estimate the last sync time based on existing story data.
        
        Args:
            project_id: Project ID to estimate for
            
        Returns:
            Estimated last sync timestamp
        """
        try:
            # Get the most recent story creation/update time
            latest_story_time = await self.story_repository.get_latest_update_time(project_id)
            
            if latest_story_time:
                # Use the latest story time as baseline
                return latest_story_time
            else:
                # No stories found, use current time minus 30 days as default
                return datetime.utcnow() - timedelta(days=30)
                
        except Exception as e:
            logger.warning(f"Could not estimate last sync time for project {project_id}: {e}")
            # Fallback to 30 days ago
            return datetime.utcnow() - timedelta(days=30)
    
    async def cleanup_old_sync_history(
        self, 
        retention_days: int = 30,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Clean up old sync history records.
        
        Args:
            retention_days: Number of days to retain history
            dry_run: If True, only count records without deleting
            
        Returns:
            Cleanup results
        """
        logger.info(f"Starting sync history cleanup (retention: {retention_days} days, dry_run: {dry_run})")
        
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
            
            # Get old records
            old_records = await self.sync_history_repository.get_older_than(cutoff_date)
            
            results = {
                "cutoff_date": cutoff_date.isoformat(),
                "total_old_records": len(old_records),
                "deleted_records": 0,
                "retained_records": 0,
                "errors": []
            }
            
            if dry_run:
                logger.info(f"Dry run: Found {len(old_records)} records older than {cutoff_date}")
                results["deleted_records"] = len(old_records)
                return results
            
            # Delete old records, but keep at least one record per project
            projects_processed = set()
            
            for record in old_records:
                try:
                    # Check if this is the only record for the project
                    project_records = await self.sync_history_repository.count_by_project(
                        record.project_id
                    )
                    
                    if project_records <= 1:
                        # Keep this record as it's the only one for the project
                        results["retained_records"] += 1
                        logger.debug(f"Retained last sync record for project {record.project_id}")
                        continue
                    
                    # Safe to delete
                    await self.sync_history_repository.delete(record.id)
                    results["deleted_records"] += 1
                    
                    projects_processed.add(record.project_id)
                    
                except Exception as e:
                    logger.error(f"Error deleting sync history record {record.id}: {e}")
                    results["errors"].append({
                        "record_id": record.id,
                        "project_id": record.project_id,
                        "error": str(e)
                    })
            
            logger.info(
                f"Sync history cleanup completed: "
                f"{results['deleted_records']} deleted, "
                f"{results['retained_records']} retained, "
                f"{len(results['errors'])} errors"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error during sync history cleanup: {e}")
            raise
    
    async def archive_old_sync_history(
        self,
        archive_days: int = 90,
        batch_size: int = 100
    ) -> Dict[str, Any]:
        """
        Archive old sync history to reduce database size.
        
        Args:
            archive_days: Archive records older than this many days
            batch_size: Number of records to process in each batch
            
        Returns:
            Archive results
        """
        logger.info(f"Starting sync history archival (archive_days: {archive_days})")
        
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=archive_days)
            
            # Get records to archive
            records_to_archive = await self.sync_history_repository.get_older_than(
                cutoff_date, 
                limit=batch_size
            )
            
            results = {
                "cutoff_date": cutoff_date.isoformat(),
                "total_records_found": len(records_to_archive),
                "archived_records": 0,
                "errors": []
            }
            
            # For now, we'll just mark records as archived
            # In a full implementation, you might move them to a separate table
            for record in records_to_archive:
                try:
                    # Add archive flag to notes
                    archived_notes = f"ARCHIVED_{datetime.utcnow().strftime('%Y%m%d')}: {record.notes or ''}"
                    
                    # Update the record with archive marker
                    await self.sync_history_repository.update(
                        record.id,
                        {"notes": archived_notes}
                    )
                    
                    results["archived_records"] += 1
                    
                except Exception as e:
                    logger.error(f"Error archiving sync history record {record.id}: {e}")
                    results["errors"].append({
                        "record_id": record.id,
                        "project_id": record.project_id,
                        "error": str(e)
                    })
            
            logger.info(
                f"Sync history archival completed: "
                f"{results['archived_records']} archived, "
                f"{len(results['errors'])} errors"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error during sync history archival: {e}")
            raise
    
    async def validate_sync_history_integrity(self) -> Dict[str, Any]:
        """
        Validate sync history data integrity.
        
        Returns:
            Validation results
        """
        logger.info("Starting sync history integrity validation")
        
        try:
            results = {
                "total_projects": 0,
                "projects_with_history": 0,
                "projects_without_history": 0,
                "invalid_records": 0,
                "validation_errors": []
            }
            
            # Get all projects
            projects = await self.project_repository.get_all()
            results["total_projects"] = len(projects)
            
            for project in projects:
                try:
                    # Check if project has sync history
                    history_records = await self.sync_history_repository.get_by_project(
                        project.id, limit=1
                    )
                    
                    if history_records:
                        results["projects_with_history"] += 1
                        
                        # Validate the latest record
                        latest_record = history_records[0]
                        validation_errors = self._validate_sync_record(latest_record)
                        
                        if validation_errors:
                            results["invalid_records"] += 1
                            results["validation_errors"].extend([
                                {
                                    "project_id": project.id,
                                    "record_id": latest_record.id,
                                    "errors": validation_errors
                                }
                            ])
                    else:
                        results["projects_without_history"] += 1
                        results["validation_errors"].append({
                            "project_id": project.id,
                            "record_id": None,
                            "errors": ["No sync history found"]
                        })
                        
                except Exception as e:
                    logger.error(f"Error validating project {project.id}: {e}")
                    results["validation_errors"].append({
                        "project_id": project.id,
                        "record_id": None,
                        "errors": [f"Validation error: {str(e)}"]
                    })
            
            logger.info(
                f"Sync history validation completed: "
                f"{results['projects_with_history']} valid, "
                f"{results['projects_without_history']} missing history, "
                f"{results['invalid_records']} invalid records"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error during sync history validation: {e}")
            raise
    
    def _validate_sync_record(self, record: SyncHistory) -> List[str]:
        """
        Validate a single sync history record.
        
        Args:
            record: SyncHistory record to validate
            
        Returns:
            List of validation errors
        """
        errors = []
        
        # Check required fields
        if not record.project_id:
            errors.append("Missing project_id")
        
        if not record.sync_type:
            errors.append("Missing sync_type")
        
        if not record.status:
            errors.append("Missing status")
        
        # Check logical consistency
        if record.processed_items > record.total_items:
            errors.append("Processed items exceeds total items")
        
        if record.completed_at and record.started_at:
            if record.completed_at < record.started_at:
                errors.append("Completed time is before started time")
        
        # Check duration consistency
        if (record.started_at and record.completed_at and 
            record.duration_seconds is not None):
            actual_duration = (record.completed_at - record.started_at).total_seconds()
            if abs(actual_duration - record.duration_seconds) > 60:  # Allow 1 minute tolerance
                errors.append("Duration seconds doesn't match actual duration")
        
        return errors