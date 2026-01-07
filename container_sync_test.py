#!/usr/bin/env python3
"""Test sync inside the container to isolate the greenlet issue."""

import asyncio
import logging
from app.application.sync_orchestrator import SyncOrchestrator
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.persistence.database import db_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_sync_in_container():
    """Test sync with the actual container environment."""
    try:
        # Get session using the container's database
        async with db_manager.get_session() as session:
            repo_factory = RepositoryFactory(session)
            sync_orchestrator = SyncOrchestrator(repo_factory)
            
            logger.info("Testing sync for client 1...")
            
            # This should reproduce the exact error
            stats = await sync_orchestrator.sync_client(1)
            logger.info(f"Sync completed: {stats}")
            
    except Exception as e:
        logger.error(f"Error during sync: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_sync_in_container())