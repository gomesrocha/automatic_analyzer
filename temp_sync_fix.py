#!/usr/bin/env python3
"""
Temporary script to sync client 1 directly.
This bypasses the API UUID validation issue.
"""

import asyncio
import sys
import os

# Add the app directory to the path
sys.path.insert(0, '/app')

async def sync_client_1():
    """Sync client 1 directly."""
    try:
        from app.infrastructure.persistence.database import get_db_session
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.application.sync_orchestrator import SyncOrchestrator
        
        # Get database session
        async for session in get_db_session():
            repository_factory = RepositoryFactory(session)
            sync_orchestrator = SyncOrchestrator(repository_factory)
            
            print("Starting sync for client 1...")
            stats = await sync_orchestrator.sync_client(1)
            
            print(f"Sync completed!")
            print(f"Projects discovered: {stats.projects_discovered}")
            print(f"Stories processed: {stats.stories_processed}")
            print(f"Stories created: {stats.stories_created}")
            print(f"Stories updated: {stats.stories_updated}")
            print(f"Analyses triggered: {stats.analyses_triggered}")
            print(f"Errors: {stats.errors_count}")
            print(f"Duration: {stats.duration_seconds:.2f} seconds")
            print(f"Success rate: {stats.success_rate:.2%}")
            
            break
            
    except Exception as e:
        print(f"Error during sync: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(sync_client_1())