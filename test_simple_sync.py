#!/usr/bin/env python3
"""Simple sync test to check if stories are being created."""

import asyncio
import logging
from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.sync_orchestrator_fixed import SyncOrchestratorFixed

logging.basicConfig(level=logging.WARNING)  # Reduce log noise
logger = logging.getLogger(__name__)

async def test_simple_sync():
    """Test simple sync and check results."""
    
    async with db_manager.get_session() as session:
        repo_factory = RepositoryFactory(session)
        
        # Check initial counts
        story_repo = repo_factory.story_repository()
        feature_repo = repo_factory.feature_repository()
        
        initial_stories = len(await story_repo.list_all())
        initial_features = len(await feature_repo.list_all())
        
        print(f"Before sync: {initial_stories} stories, {initial_features} features")
        
        # Run sync
        orchestrator = SyncOrchestratorFixed(repo_factory)
        client_repo = repo_factory.client_repository()
        clients = await client_repo.list_all(limit=1)
        
        if clients:
            client = clients[0]
            print(f"Syncing client: {client.name}")
            
            try:
                stats = await orchestrator.sync_client(client.id)
                print(f"Sync stats: {stats}")
                
                # Check final counts
                final_stories = len(await story_repo.list_all())
                final_features = len(await feature_repo.list_all())
                
                print(f"After sync: {final_stories} stories, {final_features} features")
                print(f"Created: {final_stories - initial_stories} stories, {final_features - initial_features} features")
                
                await session.commit()
                
            except Exception as e:
                print(f"Sync failed: {e}")
                await session.rollback()
        else:
            print("No clients found")

if __name__ == "__main__":
    asyncio.run(test_simple_sync())