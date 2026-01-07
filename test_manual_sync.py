#!/usr/bin/env python3
"""Test manual sync to see what's happening."""

import asyncio
import logging
from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.sync_orchestrator_fixed import SyncOrchestratorFixed

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_manual_sync():
    """Test manual sync."""
    
    async with db_manager.get_session() as session:
        repo_factory = RepositoryFactory(session)
        orchestrator = SyncOrchestratorFixed(repo_factory)
        
        # Get first client
        client_repo = repo_factory.client_repository()
        clients = await client_repo.list_all(limit=1)
        
        if not clients:
            logger.error("No clients found")
            return
            
        client = clients[0]
        logger.info(f"Syncing client: {client.name} (ID: {client.id})")
        
        try:
            stats = await orchestrator.sync_client(client.id)
            logger.info(f"Sync completed: {stats}")
            
            # Check what was created
            story_repo = repo_factory.story_repository()
            stories = await story_repo.list_all(limit=10)
            logger.info(f"Stories in database after sync: {len(stories)}")
            
            feature_repo = repo_factory.feature_repository()
            features = await feature_repo.list_all(limit=10)
            logger.info(f"Features in database after sync: {len(features)}")
            
            await session.commit()
            
        except Exception as e:
            logger.error(f"Sync failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_manual_sync())