"""Background task scheduler for periodic operations."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

from app.application.sync_orchestrator import SyncOrchestrator
from app.infrastructure.observability.metrics import MetricsCollector
from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.settings.config import settings

logger = logging.getLogger(__name__)


class PeriodicSyncScheduler:
    """Scheduler for periodic sync operations."""
    
    def __init__(self):
        self.running = False
        self.task: Optional[asyncio.Task] = None
        self.interval_minutes = settings.collect_interval_minutes
        self.enabled = settings.enable_periodic_sync
    
    async def start(self):
        """Start the periodic sync scheduler."""
        if not self.enabled:
            logger.info("Periodic sync is disabled")
            return
        
        if self.running:
            logger.warning("Periodic sync scheduler is already running")
            return
        
        self.running = True
        self.task = asyncio.create_task(self._run_scheduler())
        
        logger.info(
            f"Periodic sync scheduler started with interval {self.interval_minutes} minutes",
            extra={
                "interval_minutes": self.interval_minutes,
                "enabled": self.enabled
            }
        )
    
    async def stop(self):
        """Stop the periodic sync scheduler."""
        if not self.running:
            return
        
        self.running = False
        
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        
        logger.info("Periodic sync scheduler stopped")
    
    async def _run_scheduler(self):
        """Main scheduler loop."""
        logger.info("Starting periodic sync scheduler loop")
        
        while self.running:
            try:
                # Wait for the next sync interval
                await asyncio.sleep(self.interval_minutes * 60)
                
                if not self.running:
                    break
                
                # Execute sync
                await self._execute_periodic_sync()
                
            except asyncio.CancelledError:
                logger.info("Periodic sync scheduler cancelled")
                break
            except Exception as e:
                logger.error(
                    f"Error in periodic sync scheduler: {e}",
                    extra={"error": str(e)},
                    exc_info=True
                )
                
                # Wait a bit before retrying to avoid tight error loops
                await asyncio.sleep(60)
    
    async def _execute_periodic_sync(self):
        """Execute periodic sync for all active clients."""
        logger.info("Starting periodic sync execution")
        
        with MetricsCollector.track_background_task("periodic_sync"):
            try:
                # Get database session
                async with db_manager.get_session() as session:
                    repository_factory = RepositoryFactory(session)
                    sync_orchestrator = SyncOrchestrator(repository_factory)
                    
                    # Get active clients
                    client_repo = repository_factory.client_repository()
                    active_clients = await client_repo.get_active_clients()
                    
                    if not active_clients:
                        logger.info("No active clients found for periodic sync")
                        return
                    
                    logger.info(
                        f"Starting periodic sync for {len(active_clients)} active clients",
                        extra={"active_client_count": len(active_clients)}
                    )
                    
                    # Sync each client
                    total_stories = 0
                    total_errors = 0
                    successful_clients = 0
                    
                    for client in active_clients:
                        try:
                            # Check if client needs sync
                            if self._should_sync_client(client):
                                logger.info(
                                    f"Syncing client {client.name}",
                                    extra={
                                        "client_id": str(client.id),
                                        "client_name": client.name
                                    }
                                )
                                
                                stats = await sync_orchestrator.sync_client(client.id)
                                
                                total_stories += stats.stories_processed
                                total_errors += stats.errors_count
                                successful_clients += 1
                                
                                logger.info(
                                    f"Completed sync for client {client.name}",
                                    extra={
                                        "client_id": str(client.id),
                                        "client_name": client.name,
                                        "stories_processed": stats.stories_processed,
                                        "success_rate": stats.success_rate
                                    }
                                )
                            else:
                                logger.debug(
                                    f"Skipping client {client.name} - recently synced",
                                    extra={
                                        "client_id": str(client.id),
                                        "client_name": client.name,
                                        "last_sync_at": client.last_sync_at.isoformat() if client.last_sync_at else None
                                    }
                                )
                        
                        except Exception as e:
                            logger.error(
                                f"Failed to sync client {client.name}: {e}",
                                extra={
                                    "client_id": str(client.id),
                                    "client_name": client.name,
                                    "error": str(e)
                                },
                                exc_info=True
                            )
                            total_errors += 1
                    
                    logger.info(
                        f"Periodic sync completed",
                        extra={
                            "total_clients": len(active_clients),
                            "successful_clients": successful_clients,
                            "total_stories": total_stories,
                            "total_errors": total_errors
                        }
                    )
                    
                    # Update metrics
                    MetricsCollector.set_active_clients(len(active_clients))
            
            except Exception as e:
                logger.error(
                    f"Periodic sync execution failed: {e}",
                    extra={"error": str(e)},
                    exc_info=True
                )
                raise
    
    def _should_sync_client(self, client) -> bool:
        """Check if client should be synced based on last sync time."""
        if not client.last_sync_at:
            return True  # Never synced before
        
        # Check if enough time has passed since last sync
        time_since_sync = datetime.utcnow() - client.last_sync_at
        sync_interval = timedelta(minutes=self.interval_minutes)
        
        return time_since_sync >= sync_interval
    
    async def trigger_immediate_sync(self):
        """Trigger an immediate sync (for testing or manual triggers)."""
        logger.info("Triggering immediate sync")
        
        try:
            await self._execute_periodic_sync()
        except Exception as e:
            logger.error(f"Immediate sync failed: {e}")
            raise


class BackgroundTaskManager:
    """Manages all background tasks."""
    
    def __init__(self):
        self.periodic_sync_scheduler = PeriodicSyncScheduler()
        self.tasks = []
    
    async def start_all(self):
        """Start all background tasks."""
        logger.info("Starting background task manager")
        
        # Start periodic sync scheduler
        await self.periodic_sync_scheduler.start()
        
        logger.info("All background tasks started")
    
    async def stop_all(self):
        """Stop all background tasks."""
        logger.info("Stopping background task manager")
        
        # Stop periodic sync scheduler
        await self.periodic_sync_scheduler.stop()
        
        # Cancel any other tasks
        for task in self.tasks:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        
        self.tasks.clear()
        
        logger.info("All background tasks stopped")
    
    def add_task(self, coro):
        """Add a background task."""
        task = asyncio.create_task(coro)
        self.tasks.append(task)
        return task
    
    async def get_status(self) -> dict:
        """Get status of all background tasks."""
        return {
            "periodic_sync": {
                "enabled": self.periodic_sync_scheduler.enabled,
                "running": self.periodic_sync_scheduler.running,
                "interval_minutes": self.periodic_sync_scheduler.interval_minutes
            },
            "active_tasks": len([t for t in self.tasks if not t.done()]),
            "total_tasks": len(self.tasks)
        }


# Global background task manager
background_task_manager = BackgroundTaskManager()


async def start_background_tasks():
    """Start all background tasks."""
    await background_task_manager.start_all()


async def stop_background_tasks():
    """Stop all background tasks."""
    await background_task_manager.stop_all()


async def get_background_task_status() -> dict:
    """Get status of background tasks."""
    return await background_task_manager.get_status()