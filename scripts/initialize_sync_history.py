#!/usr/bin/env python3
"""
Script to initialize sync history for existing projects.

This script creates baseline sync history records for projects that don't have any,
which is necessary for incremental sync functionality to work properly.
"""

import asyncio
import logging
import sys
from pathlib import Path

# Add the app directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.infrastructure.persistence.database import get_async_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.sync_history_initializer import SyncHistoryInitializer
from app.settings.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Main function to initialize sync history."""
    logger.info("Starting sync history initialization script")
    
    try:
        # Create database session
        async with get_async_session() as session:
            repository_factory = RepositoryFactory(session)
            
            # Create initializer
            initializer = SyncHistoryInitializer(
                project_repository=repository_factory.project_repository(),
                sync_history_repository=repository_factory.sync_history_repository(),
                story_repository=repository_factory.story_repository()
            )
            
            # Initialize sync history for all projects
            logger.info("Initializing sync history for all projects...")
            results = await initializer.initialize_all_projects()
            
            # Print results
            print("\n" + "="*60)
            print("SYNC HISTORY INITIALIZATION RESULTS")
            print("="*60)
            print(f"Total projects: {results['total_projects']}")
            print(f"Initialized projects: {results['initialized_projects']}")
            print(f"Skipped projects (already have history): {results['skipped_projects']}")
            print(f"Failed projects: {results['failed_projects']}")
            
            if results['errors']:
                print(f"\nErrors encountered:")
                for error in results['errors']:
                    print(f"  - Project {error['project_id']} ({error['project_name']}): {error['error']}")
            
            # Validate sync history integrity
            logger.info("Validating sync history integrity...")
            validation_results = await initializer.validate_sync_history_integrity()
            
            print(f"\nVALIDATION RESULTS:")
            print(f"Projects with history: {validation_results['projects_with_history']}")
            print(f"Projects without history: {validation_results['projects_without_history']}")
            print(f"Invalid records: {validation_results['invalid_records']}")
            
            if validation_results['validation_errors']:
                print(f"\nValidation errors:")
                for error in validation_results['validation_errors']:
                    print(f"  - Project {error['project_id']}: {', '.join(error['errors'])}")
            
            print("\n" + "="*60)
            
            # Determine exit code
            if results['failed_projects'] > 0 or validation_results['invalid_records'] > 0:
                logger.warning("Some issues were encountered during initialization")
                return 1
            else:
                logger.info("Sync history initialization completed successfully")
                return 0
                
    except Exception as e:
        logger.error(f"Error during sync history initialization: {e}")
        print(f"\nERROR: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)