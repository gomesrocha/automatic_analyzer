"""
Background report generation service for handling async report creation.
"""

import asyncio
import logging
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from pathlib import Path
import json

from app.application.report_generator import ReportGenerator, ReportFilters, ReportCustomization
from app.domain.entities import Report
from app.infrastructure.persistence.repositories import ReportRepository, RepositoryFactory
from app.settings.config import settings

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """Status of background tasks."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class BackgroundTask:
    """Background task information."""
    task_id: str
    task_type: str
    status: TaskStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = 0.0
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class ReportGenerationTask:
    """Report generation task parameters."""
    project_id: int
    filters: Optional[ReportFilters] = None
    customization: Optional[ReportCustomization] = None
    report_type: str = "html"
    title: Optional[str] = None
    description: Optional[str] = None
    generated_by: Optional[str] = None
    expires_in_hours: int = 24


class BackgroundReportService:
    """Service for managing background report generation tasks."""
    
    def __init__(self, repository_factory: RepositoryFactory):
        self.repository_factory = repository_factory
        self.report_generator = ReportGenerator(
            project_repository=repository_factory.project_repository(),
            story_repository=repository_factory.story_repository(),
            feature_repository=repository_factory.feature_repository(),
            analysis_repository=repository_factory.analysis_repository(),
            evolution_tracker=None,  # Will be initialized by ReportGenerator
            report_repository=repository_factory.report_repository(),
            template_dir=Path("templates/reports"),
            output_dir=Path(settings.reports_output_dir)
        )
        
        # In-memory task storage (in production, use Redis or database)
        self._tasks: Dict[str, BackgroundTask] = {}
        self._running_tasks: Dict[str, asyncio.Task] = {}
    
    async def start_report_generation(
        self,
        project_id: int,
        filters: Optional[ReportFilters] = None,
        customization: Optional[ReportCustomization] = None,
        report_type: str = "html",
        title: Optional[str] = None,
        description: Optional[str] = None,
        generated_by: Optional[str] = None,
        expires_in_hours: int = 24
    ) -> str:
        """Start a background report generation task."""
        task_id = str(uuid.uuid4())
        
        # Create task record
        task = BackgroundTask(
            task_id=task_id,
            task_type="report_generation",
            status=TaskStatus.PENDING,
            created_at=datetime.utcnow(),
            metadata={
                "project_id": project_id,
                "report_type": report_type,
                "title": title,
                "description": description,
                "generated_by": generated_by,
                "expires_in_hours": expires_in_hours
            }
        )
        
        self._tasks[task_id] = task
        
        # Create task parameters
        task_params = ReportGenerationTask(
            project_id=project_id,
            filters=filters,
            customization=customization,
            report_type=report_type,
            title=title,
            description=description,
            generated_by=generated_by,
            expires_in_hours=expires_in_hours
        )
        
        # Start background task
        background_task = asyncio.create_task(
            self._execute_report_generation(task_id, task_params)
        )
        self._running_tasks[task_id] = background_task
        
        logger.info(
            f"Started background report generation task {task_id}",
            extra={
                "task_id": task_id,
                "project_id": project_id,
                "report_type": report_type,
                "generated_by": generated_by
            }
        )
        
        return task_id
    
    async def get_task_status(self, task_id: str) -> Optional[BackgroundTask]:
        """Get the status of a background task."""
        return self._tasks.get(task_id)
    
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running background task."""
        if task_id not in self._tasks:
            return False
        
        task = self._tasks[task_id]
        
        # Can only cancel pending or running tasks
        if task.status not in [TaskStatus.PENDING, TaskStatus.RUNNING]:
            return False
        
        # Cancel the asyncio task if it's running
        if task_id in self._running_tasks:
            background_task = self._running_tasks[task_id]
            background_task.cancel()
            del self._running_tasks[task_id]
        
        # Update task status
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.utcnow()
        
        logger.info(
            f"Cancelled background task {task_id}",
            extra={"task_id": task_id}
        )
        
        return True
    
    async def list_tasks(
        self,
        status_filter: Optional[TaskStatus] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[BackgroundTask]:
        """List background tasks with optional filtering."""
        tasks = list(self._tasks.values())
        
        # Filter by status if specified
        if status_filter:
            tasks = [t for t in tasks if t.status == status_filter]
        
        # Sort by creation time (newest first)
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        
        # Apply pagination
        return tasks[offset:offset + limit]
    
    async def cleanup_expired_tasks(self, max_age_hours: int = 24) -> int:
        """Clean up old completed/failed tasks."""
        cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)
        
        expired_tasks = []
        for task_id, task in self._tasks.items():
            if (task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED] and
                task.completed_at and task.completed_at < cutoff_time):
                expired_tasks.append(task_id)
        
        # Remove expired tasks
        for task_id in expired_tasks:
            del self._tasks[task_id]
            # Also remove from running tasks if somehow still there
            if task_id in self._running_tasks:
                del self._running_tasks[task_id]
        
        logger.info(
            f"Cleaned up {len(expired_tasks)} expired background tasks",
            extra={"expired_count": len(expired_tasks)}
        )
        
        return len(expired_tasks)
    
    async def _execute_report_generation(
        self,
        task_id: str,
        params: ReportGenerationTask
    ) -> None:
        """Execute the report generation task."""
        task = self._tasks[task_id]
        
        try:
            # Update task status to running
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.utcnow()
            task.progress = 0.1
            
            logger.info(
                f"Starting report generation for task {task_id}",
                extra={
                    "task_id": task_id,
                    "project_id": params.project_id
                }
            )
            
            # Update progress
            task.progress = 0.2
            
            # Generate the report
            report = await self.report_generator.generate_project_report(
                project_id=params.project_id,
                filters=params.filters,
                customization=params.customization,
                report_type=params.report_type,
                title=params.title,
                description=params.description,
                generated_by=params.generated_by
            )
            
            # Update progress
            task.progress = 0.9
            
            # Set expiration if specified
            if params.expires_in_hours > 0:
                expires_at = datetime.utcnow() + timedelta(hours=params.expires_in_hours)
                report.expires_at = expires_at
                
                # Update report in database
                report_repo = self.repository_factory.report_repository()
                await report_repo.update(report)
            
            # Complete the task
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            task.progress = 1.0
            task.result = {
                "report_id": report.id,
                "file_path": report.file_path,
                "file_size_bytes": report.file_size_bytes,
                "stories_included": report.stories_included,
                "generation_time_seconds": report.generation_time_seconds
            }
            
            logger.info(
                f"Completed report generation for task {task_id}",
                extra={
                    "task_id": task_id,
                    "report_id": report.id,
                    "generation_time_seconds": report.generation_time_seconds
                }
            )
            
        except asyncio.CancelledError:
            # Task was cancelled
            task.status = TaskStatus.CANCELLED
            task.completed_at = datetime.utcnow()
            
            logger.info(
                f"Report generation task {task_id} was cancelled",
                extra={"task_id": task_id}
            )
            
        except Exception as e:
            # Task failed
            task.status = TaskStatus.FAILED
            task.completed_at = datetime.utcnow()
            task.error = str(e)
            
            logger.error(
                f"Report generation task {task_id} failed: {e}",
                extra={
                    "task_id": task_id,
                    "error": str(e)
                }
            )
            
        finally:
            # Remove from running tasks
            if task_id in self._running_tasks:
                del self._running_tasks[task_id]
    
    async def get_task_result(self, task_id: str) -> Optional[Report]:
        """Get the report result from a completed task."""
        task = self._tasks.get(task_id)
        
        if not task or task.status != TaskStatus.COMPLETED or not task.result:
            return None
        
        report_id = task.result.get("report_id")
        if not report_id:
            return None
        
        # Get the report from database
        report_repo = self.repository_factory.report_repository()
        return await report_repo.get_by_id(report_id)
    
    def get_task_statistics(self) -> Dict[str, Any]:
        """Get statistics about background tasks."""
        total_tasks = len(self._tasks)
        
        status_counts = {}
        for status in TaskStatus:
            status_counts[status.value] = sum(
                1 for task in self._tasks.values() if task.status == status
            )
        
        running_tasks = len(self._running_tasks)
        
        # Calculate average generation time for completed tasks
        completed_tasks = [
            task for task in self._tasks.values() 
            if task.status == TaskStatus.COMPLETED and task.started_at and task.completed_at
        ]
        
        avg_generation_time = 0.0
        if completed_tasks:
            total_time = sum(
                (task.completed_at - task.started_at).total_seconds()
                for task in completed_tasks
            )
            avg_generation_time = total_time / len(completed_tasks)
        
        return {
            "total_tasks": total_tasks,
            "status_counts": status_counts,
            "running_tasks": running_tasks,
            "avg_generation_time_seconds": avg_generation_time,
            "completed_tasks": len(completed_tasks)
        }


# Global instance (in production, use dependency injection)
_background_service: Optional[BackgroundReportService] = None


def get_background_report_service() -> BackgroundReportService:
    """Get the global background report service instance."""
    global _background_service
    
    if _background_service is None:
        repository_factory = RepositoryFactory()
        _background_service = BackgroundReportService(repository_factory)
    
    return _background_service


async def cleanup_background_tasks():
    """Cleanup function to be called periodically."""
    service = get_background_report_service()
    await service.cleanup_expired_tasks()