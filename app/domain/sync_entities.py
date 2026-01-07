"""Sync-related domain entities."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, String, Text, ForeignKey, Boolean
from sqlalchemy.ext.declarative import declarative_base

from app.domain.entities import Base


class SyncHistory(Base):
    """Track synchronization history for incremental sync."""
    
    __tablename__ = "sync_history"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    sync_type = Column(String(20), nullable=False)  # full, incremental
    started_at = Column(DateTime(timezone=True), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Sync statistics
    items_checked = Column(Integer, default=0, nullable=False)
    items_changed = Column(Integer, default=0, nullable=False)
    items_processed = Column(Integer, default=0, nullable=False)
    errors_count = Column(Integer, default=0, nullable=False)
    
    # Status
    status = Column(String(20), default="running", nullable=False)  # running, completed, failed, cancelled
    error_message = Column(Text, nullable=True)
    
    # Last successful sync timestamp for incremental sync
    last_successful_sync = Column(DateTime(timezone=True), nullable=True)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    
    def __init__(self, **kwargs):
        """Initialize SyncHistory."""
        if 'started_at' not in kwargs:
            kwargs['started_at'] = datetime.utcnow()
        super().__init__(**kwargs)
    
    def mark_completed(self, success: bool = True, error_message: Optional[str] = None):
        """Mark sync as completed."""
        self.completed_at = datetime.utcnow()
        self.status = "completed" if success else "failed"
        if error_message:
            self.error_message = error_message
        if success:
            self.last_successful_sync = self.completed_at
    
    def mark_failed(self, error_message: str):
        """Mark sync as failed."""
        self.mark_completed(success=False, error_message=error_message)
    
    def update_stats(
        self, 
        items_checked: int = 0, 
        items_changed: int = 0, 
        items_processed: int = 0, 
        errors_count: int = 0
    ):
        """Update sync statistics."""
        self.items_checked += items_checked
        self.items_changed += items_changed
        self.items_processed += items_processed
        self.errors_count += errors_count
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate sync duration in seconds."""
        if not self.completed_at:
            return None
        return (self.completed_at - self.started_at).total_seconds()
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate (processed / checked)."""
        if self.items_checked == 0:
            return 1.0
        return (self.items_processed - self.errors_count) / self.items_checked
    
    @property
    def is_running(self) -> bool:
        """Check if sync is currently running."""
        return self.status == "running"
    
    @property
    def is_completed(self) -> bool:
        """Check if sync completed successfully."""
        return self.status == "completed"
    
    @property
    def is_failed(self) -> bool:
        """Check if sync failed."""
        return self.status == "failed"
    
    def __repr__(self) -> str:
        return (
            f"SyncHistory(id={self.id}, project_id={self.project_id}, "
            f"type='{self.sync_type}', status='{self.status}', "
            f"processed={self.items_processed}/{self.items_checked})"
        )