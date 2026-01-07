"""Repository for sync history management."""

import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy import desc, and_
from sqlalchemy.orm import Session

from app.domain.sync_entities import SyncHistory
from app.infrastructure.persistence.base import BaseRepository

logger = logging.getLogger(__name__)


class SyncHistoryRepository(BaseRepository[SyncHistory]):
    """Repository for managing sync history records."""
    
    def __init__(self, session: Session):
        super().__init__(session, SyncHistory)
    
    async def create(self, sync_history: SyncHistory) -> SyncHistory:
        """Create a new sync history record."""
        try:
            self.session.add(sync_history)
            self.session.commit()
            self.session.refresh(sync_history)
            
            logger.debug(
                f"Created sync history record {sync_history.id}",
                extra={
                    "sync_history_id": sync_history.id,
                    "project_id": sync_history.project_id,
                    "sync_type": sync_history.sync_type
                }
            )
            
            return sync_history
            
        except Exception as e:
            self.session.rollback()
            logger.error(
                f"Failed to create sync history: {e}",
                extra={
                    "project_id": sync_history.project_id,
                    "sync_type": sync_history.sync_type,
                    "error": str(e)
                }
            )
            raise
    
    async def update(self, sync_history: SyncHistory) -> SyncHistory:
        """Update an existing sync history record."""
        try:
            self.session.merge(sync_history)
            self.session.commit()
            self.session.refresh(sync_history)
            
            logger.debug(
                f"Updated sync history record {sync_history.id}",
                extra={
                    "sync_history_id": sync_history.id,
                    "status": sync_history.status,
                    "items_processed": sync_history.items_processed
                }
            )
            
            return sync_history
            
        except Exception as e:
            self.session.rollback()
            logger.error(
                f"Failed to update sync history {sync_history.id}: {e}",
                extra={
                    "sync_history_id": sync_history.id,
                    "error": str(e)
                }
            )
            raise
    
    async def get_by_project(
        self, 
        project_id: int, 
        limit: int = 10
    ) -> List[SyncHistory]:
        """Get sync history for a project, ordered by most recent first."""
        try:
            sync_records = (
                self.session.query(SyncHistory)
                .filter(SyncHistory.project_id == project_id)
                .order_by(desc(SyncHistory.started_at))
                .limit(limit)
                .all()
            )
            
            logger.debug(
                f"Retrieved {len(sync_records)} sync history records for project {project_id}",
                extra={
                    "project_id": project_id,
                    "records_count": len(sync_records),
                    "limit": limit
                }
            )
            
            return sync_records
            
        except Exception as e:
            logger.error(
                f"Failed to get sync history for project {project_id}: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return []
    
    async def get_last_successful_sync(self, project_id: int) -> Optional[SyncHistory]:
        """Get the last successful sync for a project."""
        try:
            last_sync = (
                self.session.query(SyncHistory)
                .filter(
                    and_(
                        SyncHistory.project_id == project_id,
                        SyncHistory.status == "completed",
                        SyncHistory.completed_at.isnot(None)
                    )
                )
                .order_by(desc(SyncHistory.completed_at))
                .first()
            )
            
            if last_sync:
                logger.debug(
                    f"Found last successful sync for project {project_id}",
                    extra={
                        "project_id": project_id,
                        "sync_id": last_sync.id,
                        "completed_at": last_sync.completed_at.isoformat() if last_sync.completed_at else None
                    }
                )
            else:
                logger.debug(
                    f"No successful sync found for project {project_id}",
                    extra={"project_id": project_id}
                )
            
            return last_sync
            
        except Exception as e:
            logger.error(
                f"Failed to get last successful sync for project {project_id}: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return None
    
    async def get_running_syncs(self, project_id: Optional[int] = None) -> List[SyncHistory]:
        """Get currently running syncs, optionally filtered by project."""
        try:
            query = self.session.query(SyncHistory).filter(
                SyncHistory.status == "running"
            )
            
            if project_id:
                query = query.filter(SyncHistory.project_id == project_id)
            
            running_syncs = query.order_by(desc(SyncHistory.started_at)).all()
            
            logger.debug(
                f"Found {len(running_syncs)} running syncs",
                extra={
                    "project_id": project_id,
                    "running_syncs_count": len(running_syncs)
                }
            )
            
            return running_syncs
            
        except Exception as e:
            logger.error(
                f"Failed to get running syncs: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return []
    
    async def get_failed_syncs(
        self, 
        project_id: int, 
        since: Optional[datetime] = None,
        limit: int = 10
    ) -> List[SyncHistory]:
        """Get failed syncs for a project."""
        try:
            query = (
                self.session.query(SyncHistory)
                .filter(
                    and_(
                        SyncHistory.project_id == project_id,
                        SyncHistory.status == "failed"
                    )
                )
            )
            
            if since:
                query = query.filter(SyncHistory.started_at >= since)
            
            failed_syncs = (
                query.order_by(desc(SyncHistory.started_at))
                .limit(limit)
                .all()
            )
            
            logger.debug(
                f"Found {len(failed_syncs)} failed syncs for project {project_id}",
                extra={
                    "project_id": project_id,
                    "failed_syncs_count": len(failed_syncs),
                    "since": since.isoformat() if since else None
                }
            )
            
            return failed_syncs
            
        except Exception as e:
            logger.error(
                f"Failed to get failed syncs for project {project_id}: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return []
    
    async def cleanup_old_records(
        self, 
        project_id: int, 
        keep_days: int = 30
    ) -> int:
        """Clean up old sync history records, keeping only recent ones."""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=keep_days)
            
            # Keep at least the last 10 records regardless of age
            recent_records = (
                self.session.query(SyncHistory.id)
                .filter(SyncHistory.project_id == project_id)
                .order_by(desc(SyncHistory.started_at))
                .limit(10)
                .subquery()
            )
            
            # Delete old records that are not in the recent 10
            deleted_count = (
                self.session.query(SyncHistory)
                .filter(
                    and_(
                        SyncHistory.project_id == project_id,
                        SyncHistory.started_at < cutoff_date,
                        ~SyncHistory.id.in_(recent_records)
                    )
                )
                .delete(synchronize_session=False)
            )
            
            self.session.commit()
            
            logger.info(
                f"Cleaned up {deleted_count} old sync history records for project {project_id}",
                extra={
                    "project_id": project_id,
                    "deleted_count": deleted_count,
                    "cutoff_date": cutoff_date.isoformat(),
                    "keep_days": keep_days
                }
            )
            
            return deleted_count
            
        except Exception as e:
            self.session.rollback()
            logger.error(
                f"Failed to cleanup old sync records for project {project_id}: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return 0
    
    async def get_sync_statistics(self, project_id: int, days: int = 30) -> dict:
        """Get sync statistics for a project over the last N days."""
        try:
            since_date = datetime.utcnow() - timedelta(days=days)
            
            # Get all syncs in the period
            syncs = (
                self.session.query(SyncHistory)
                .filter(
                    and_(
                        SyncHistory.project_id == project_id,
                        SyncHistory.started_at >= since_date
                    )
                )
                .all()
            )
            
            if not syncs:
                return {
                    "project_id": project_id,
                    "period_days": days,
                    "total_syncs": 0,
                    "successful_syncs": 0,
                    "failed_syncs": 0,
                    "running_syncs": 0,
                    "success_rate": 0.0,
                    "average_duration_seconds": None,
                    "total_items_processed": 0
                }
            
            # Calculate statistics
            successful = [s for s in syncs if s.status == "completed"]
            failed = [s for s in syncs if s.status == "failed"]
            running = [s for s in syncs if s.status == "running"]
            
            # Calculate average duration for completed syncs
            completed_with_duration = [s for s in successful if s.duration_seconds is not None]
            avg_duration = None
            if completed_with_duration:
                avg_duration = sum(s.duration_seconds for s in completed_with_duration) / len(completed_with_duration)
            
            # Calculate total items processed
            total_items = sum(s.items_processed for s in syncs)
            
            stats = {
                "project_id": project_id,
                "period_days": days,
                "total_syncs": len(syncs),
                "successful_syncs": len(successful),
                "failed_syncs": len(failed),
                "running_syncs": len(running),
                "success_rate": len(successful) / len(syncs) if syncs else 0.0,
                "average_duration_seconds": avg_duration,
                "total_items_processed": total_items
            }
            
            logger.debug(
                f"Generated sync statistics for project {project_id}",
                extra={
                    "project_id": project_id,
                    "stats": stats
                }
            )
            
            return stats
            
        except Exception as e:
            logger.error(
                f"Failed to get sync statistics for project {project_id}: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return {"project_id": project_id, "error": str(e)}    a
sync def get_latest_by_project(self, project_id: int) -> Optional[SyncHistory]:
        """Get the latest sync history record for a project."""
        try:
            latest_sync = (
                self.session.query(SyncHistory)
                .filter(SyncHistory.project_id == project_id)
                .order_by(desc(SyncHistory.started_at))
                .first()
            )
            
            return latest_sync
            
        except Exception as e:
            logger.error(f"Failed to get latest sync for project {project_id}: {e}")
            return None
    
    async def get_older_than(self, cutoff_date: datetime, limit: Optional[int] = None) -> List[SyncHistory]:
        """Get sync history records older than the specified date."""
        try:
            query = (
                self.session.query(SyncHistory)
                .filter(SyncHistory.started_at < cutoff_date)
                .order_by(SyncHistory.started_at)
            )
            
            if limit:
                query = query.limit(limit)
            
            return query.all()
            
        except Exception as e:
            logger.error(f"Failed to get records older than {cutoff_date}: {e}")
            return []
    
    async def count_by_project(self, project_id: int) -> int:
        """Count sync history records for a project."""
        try:
            count = (
                self.session.query(SyncHistory)
                .filter(SyncHistory.project_id == project_id)
                .count()
            )
            
            return count
            
        except Exception as e:
            logger.error(f"Failed to count sync records for project {project_id}: {e}")
            return 0
    
    async def delete(self, sync_history_id: int) -> bool:
        """Delete a sync history record by ID."""
        try:
            record = self.session.query(SyncHistory).filter(SyncHistory.id == sync_history_id).first()
            if record:
                self.session.delete(record)
                self.session.commit()
                return True
            return False
            
        except Exception as e:
            self.session.rollback()
            logger.error(f"Failed to delete sync history record {sync_history_id}: {e}")
            return False
    
    async def update(self, sync_history_id: int, updates: dict) -> bool:
        """Update a sync history record with the provided updates."""
        try:
            record = self.session.query(SyncHistory).filter(SyncHistory.id == sync_history_id).first()
            if record:
                for key, value in updates.items():
                    if hasattr(record, key):
                        setattr(record, key, value)
                self.session.commit()
                return True
            return False
            
        except Exception as e:
            self.session.rollback()
            logger.error(f"Failed to update sync history record {sync_history_id}: {e}")
            return False

# Add missing import
from datetime import timedelta