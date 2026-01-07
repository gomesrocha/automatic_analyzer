#!/usr/bin/env python3
"""Debug script to check why stories are not being synced."""

import asyncio
import logging
from datetime import datetime, timedelta
from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.ado.client import AdoClient
from app.infrastructure.ado.service import AdoService
from app.infrastructure.security.encryption import secret_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def debug_sync():
    """Debug the sync process step by step."""
    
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
            
        logger.info(f"Found {len(projects)} projects")
        
        # Test with first project
        project = projects[0]
        logger.info(f"Testing with project: {project.name} (ADO ID: {project.ado_id})")
        
        # Decrypt PAT
        decrypted_pat = secret_manager.decrypt_pat(client.pat)
        logger.info("PAT decrypted successfully")
        
        # Test ADO connection
        try:
            async with AdoClient() as ado_client:
                ado_service = AdoService(ado_client)
                
                # Test with different date ranges
                logger.info("Testing with no date filter (last 30 days)...")
                since_date = datetime.utcnow() - timedelta(days=30)
                
                work_items = await ado_service.get_work_items_since(
                    client.organization,
                    project.ado_id,
                    decrypted_pat,
                    since_date,
                    100
                )
                
                logger.info(f"Found {len(work_items)} work items in last 30 days")
                
                if work_items:
                    for i, item in enumerate(work_items[:5]):
                        work_type = item.fields.get("System.WorkItemType", "Unknown")
                        title = item.fields.get("System.Title", "No title")
                        logger.info(f"  {i+1}. {work_type}: {title}")
                else:
                    # Try with no date filter
                    logger.info("Testing with no date filter...")
                    work_items = await ado_service.get_work_items_since(
                        client.organization,
                        project.ado_id,
                        decrypted_pat,
                        None,
                        100
                    )
                    logger.info(f"Found {len(work_items)} work items with no date filter")
                    
                    if work_items:
                        for i, item in enumerate(work_items[:5]):
                            work_type = item.fields.get("System.WorkItemType", "Unknown")
                            title = item.fields.get("System.Title", "No title")
                            logger.info(f"  {i+1}. {work_type}: {title}")
                    else:
                        # Try to get all work items directly
                        logger.info("Testing direct work items query...")
                        try:
                            # Use the ADO client directly
                            url = f"https://dev.azure.com/{client.organization}/{project.ado_id}/_apis/wit/workitems"
                            params = {
                                "$top": 10,
                                "api-version": "7.0"
                            }
                            
                            response = await ado_client.get(url, params=params, pat=decrypted_pat)
                            logger.info(f"Direct API response: {response}")
                            
                        except Exception as e:
                            logger.error(f"Direct API call failed: {e}")
                
        except Exception as e:
            logger.error(f"ADO connection failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_sync())