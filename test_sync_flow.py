#!/usr/bin/env python3
"""Test the exact sync flow to isolate the greenlet issue."""

import asyncio
import logging
import os
from app.application.sync_orchestrator import SyncOrchestrator, ClientData
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.persistence.database import db_manager

# Set environment to use the same database as the running app
os.environ["DATABASE_URL"] = "sqlite:///./data_ado_analyzer.db"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_sync_flow():
    """Test the sync flow step by step."""
    try:
        # Get session
        async with db_manager.get_session() as session:
            repo_factory = RepositoryFactory(session)
            
            # Get a client
            client_repo = repo_factory.client_repository()
            client = await client_repo.get_by_id(1)
            
            if not client:
                logger.error("Client 1 not found")
                return
            
            logger.info(f"Found client: {client.name}")
            
            # Decrypt PAT
            from app.infrastructure.security.encryption import secret_manager
            decrypted_pat = secret_manager.decrypt_pat(client.pat)
            
            # Create client data
            client_data = ClientData(client.id, client.name, client.organization, decrypted_pat)
            logger.info(f"Created client data for: {client_data.name}")
            
            # Get projects
            project_repo = repo_factory.project_repository()
            projects = await project_repo.get_by_client(client.id)
            logger.info(f"Found {len(projects)} projects")
            
            if projects:
                project = projects[0]
                logger.info(f"Testing with project: {project.name}")
                
                # Test story repository operations
                story_repo = repo_factory.story_repository()
                last_changed = await story_repo.get_latest_changed_date(project.id)
                logger.info(f"Last changed date: {last_changed}")
                
                # This is where the error might be happening
                logger.info("Testing sync orchestrator...")
                sync_orchestrator = SyncOrchestrator(repo_factory)
                
                # Try to call the problematic method
                try:
                    from app.application.sync_orchestrator import ProjectData
                    project_data = ProjectData(project.id, project.client_id, project.ado_id, project.name)
                    
                    # This should trigger the greenlet error
                    stats = await sync_orchestrator._sync_project_stories(client_data, project_data)
                    logger.info(f"Sync completed: {stats}")
                    
                except Exception as e:
                    logger.error(f"Error in _sync_project_stories: {e}")
                    import traceback
                    traceback.print_exc()
                
    except Exception as e:
        logger.error(f"Error during test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_sync_flow())