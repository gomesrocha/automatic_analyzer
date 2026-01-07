#!/usr/bin/env python3
"""Debug script to isolate SQLAlchemy greenlet issues."""

import asyncio
import logging
import os
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.persistence.database import db_manager

# Set environment to use the same database as the running app
os.environ["DATABASE_URL"] = "sqlite:///./ado_analyzer.db"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_basic_operations():
    """Test basic repository operations to isolate greenlet issues."""
    try:
        # Get session
        async with db_manager.get_session() as session:
            repo_factory = RepositoryFactory(session)
            
            # Test client repository
            client_repo = repo_factory.client_repository()
            logger.info("Testing client repository...")
            
            # First, list all clients
            from sqlalchemy import select
            from app.domain.entities import Client
            
            result = await session.execute(select(Client))
            all_clients = result.scalars().all()
            logger.info(f"Found {len(all_clients)} total clients")
            for c in all_clients:
                logger.info(f"Client {c.id}: {c.name} (active: {c.is_active})")
            
            if all_clients:
                client = all_clients[0]
            else:
                client = None
            
            if client:
                logger.info(f"Found client: {client.name}")
                
                # Test accessing client attributes
                logger.info(f"Client ID: {client.id}")
                logger.info(f"Client name: {client.name}")
                logger.info(f"Client organization: {client.organization}")
                logger.info(f"Client is_active: {client.is_active}")
                
                # Test project repository
                project_repo = repo_factory.project_repository()
                logger.info("Testing project repository...")
                projects = await project_repo.get_by_client(client.id)
                logger.info(f"Found {len(projects)} projects")
                
                if projects:
                    project = projects[0]
                    logger.info(f"First project: {project.name}")
                    logger.info(f"Project ID: {project.id}")
                    logger.info(f"Project ADO ID: {project.ado_id}")
                    
                    # Test story repository
                    story_repo = repo_factory.story_repository()
                    logger.info("Testing story repository...")
                    last_changed = await story_repo.get_latest_changed_date(project.id)
                    logger.info(f"Last changed date: {last_changed}")
                    
            else:
                logger.error("Client not found")
                
    except Exception as e:
        logger.error(f"Error during test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_basic_operations())