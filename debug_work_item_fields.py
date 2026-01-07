#!/usr/bin/env python3
"""Debug script to check work item fields."""

import asyncio
import logging
from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.ado.client import AdoClient
from app.infrastructure.ado.service import AdoService
from app.infrastructure.security.encryption import secret_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def debug_work_item_fields():
    """Debug work item fields to see what's available."""
    
    async with db_manager.get_session() as session:
        repo_factory = RepositoryFactory(session)
        
        # Get client
        client_repo = repo_factory.client_repository()
        clients = await client_repo.list_all(limit=1)
        
        if not clients:
            logger.error("No clients found")
            return
            
        client = clients[0]
        logger.info(f"Using client: {client.name} (ID: {client.id})")
        
        # Get projects
        project_repo = repo_factory.project_repository()
        projects = await project_repo.get_by_client(client.id)
        
        if not projects:
            logger.error("No projects found for client")
            return
            
        # Test with first project
        project = projects[0]
        logger.info(f"Testing with project: {project.name} (ADO ID: {project.ado_id})")
        
        # Decrypt PAT
        decrypted_pat = secret_manager.decrypt_pat(client.pat)
        
        # Test ADO connection
        try:
            async with AdoClient() as ado_client:
                ado_service = AdoService(ado_client)
                
                # Get work items
                work_items = await ado_service.get_work_items_since(
                    client.organization,
                    project.ado_id,
                    decrypted_pat,
                    None,  # No date filter
                    5  # Just get 5 items
                )
                
                logger.info(f"Found {len(work_items)} work items")
                
                if work_items:
                    for i, item in enumerate(work_items[:2]):
                        logger.info(f"\n=== Work Item {i+1} ===")
                        logger.info(f"ID: {item.id}")
                        logger.info(f"Rev: {item.rev}")
                        logger.info(f"URL: {item.url}")
                        logger.info(f"Fields available: {list(item.fields.keys())}")
                        
                        # Check specific fields
                        for field_name in ["System.Id", "System.Title", "System.WorkItemType", "System.ChangedDate"]:
                            value = item.fields.get(field_name, "NOT FOUND")
                            logger.info(f"  {field_name}: {value}")
                        
                        # Show all System fields
                        system_fields = {k: v for k, v in item.fields.items() if k.startswith("System.")}
                        logger.info(f"All System fields: {system_fields}")
                        
                        break  # Just show first item in detail
                
        except Exception as e:
            logger.error(f"ADO connection failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_work_item_fields())