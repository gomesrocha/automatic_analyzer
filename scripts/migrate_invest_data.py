#!/usr/bin/env python3
"""
Script to migrate existing analyses to include INVEST data.

This script adds INVEST criteria scores to existing analyses that don't have them,
using either LLM analysis or fallback heuristics.
"""

import asyncio
import logging
import sys
from pathlib import Path
import argparse

# Add the app directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.infrastructure.persistence.database import get_async_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.invest_data_migration_service import INVESTDataMigrationService
from app.application.invest_validator import INVESTValidator
from app.application.invest_scoring_engine import INVESTScoringEngine
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
from app.settings.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Main function to run INVEST data migration."""
    parser = argparse.ArgumentParser(description='Migrate existing analyses to include INVEST data')
    parser.add_argument('--project-id', type=int, help='Migrate only specific project')
    parser.add_argument('--batch-size', type=int, default=50, help='Batch size for processing')
    parser.add_argument('--max-concurrent', type=int, default=3, help='Maximum concurrent tasks')
    parser.add_argument('--dry-run', action='store_true', help='Simulate migration without saving')
    parser.add_argument('--validate-only', action='store_true', help='Only validate existing data')
    
    args = parser.parse_args()
    
    logger.info("Starting INVEST data migration script")
    logger.info(f"Arguments: {vars(args)}")
    
    try:
        # Create database session
        async with get_async_session() as session:
            repository_factory = RepositoryFactory(session)
            
            # Create LLM engine
            llm_engine = LocalLLMEngine()
            
            # Create INVEST components
            invest_validator = INVESTValidator(llm_engine)
            invest_scoring_engine = INVESTScoringEngine()
            
            # Create migration service
            migration_service = INVESTDataMigrationService(
                analysis_repository=repository_factory.analysis_repository(),
                story_repository=repository_factory.story_repository(),
                project_repository=repository_factory.project_repository(),
                invest_validator=invest_validator,
                invest_scoring_engine=invest_scoring_engine
            )
            
            if args.validate_only:
                # Only validate existing data
                logger.info("Validating existing INVEST data...")
                validation_results = await migration_service.validate_migration_results(args.project_id)
                
                print("\n" + "="*60)
                print("INVEST DATA VALIDATION RESULTS")
                print("="*60)
                print(f"Total analyses: {validation_results['total_analyses']}")
                print(f"Analyses with INVEST data: {validation_results['analyses_with_invest']}")
                print(f"Analyses without INVEST data: {validation_results['analyses_without_invest']}")
                print(f"Invalid INVEST scores: {validation_results['invalid_invest_scores']}")
                print(f"INVEST coverage: {validation_results['invest_coverage_percentage']:.1f}%")
                
                if validation_results['validation_errors']:
                    print(f"\nValidation errors:")
                    for error in validation_results['validation_errors'][:10]:  # Show first 10
                        print(f"  - Analysis {error['analysis_id']}: {', '.join(error['errors'])}")
                    
                    if len(validation_results['validation_errors']) > 10:
                        print(f"  ... and {len(validation_results['validation_errors']) - 10} more errors")
                
                return 0 if validation_results['invalid_invest_scores'] == 0 else 1
            
            # Run migration
            if args.project_id:
                logger.info(f"Migrating INVEST data for project {args.project_id}")
                results = await migration_service.migrate_project_analyses(
                    project_id=args.project_id,
                    batch_size=args.batch_size,
                    dry_run=args.dry_run
                )
            else:
                logger.info("Migrating INVEST data for all projects")
                results = await migration_service.migrate_all_analyses(
                    batch_size=args.batch_size,
                    max_concurrent=args.max_concurrent,
                    dry_run=args.dry_run
                )
            
            # Print results
            print("\n" + "="*60)
            print("INVEST DATA MIGRATION RESULTS")
            print("="*60)
            
            if args.project_id:
                print(f"Project: {results.get('project_name', 'Unknown')} (ID: {args.project_id})")
            
            print(f"Total analyses: {results['total_analyses']}")
            print(f"Migrated analyses: {results['migrated_analyses']}")
            print(f"Failed analyses: {results['failed_analyses']}")
            print(f"Skipped analyses: {results['skipped_analyses']}")
            print(f"Dry run: {results['dry_run']}")
            
            if results['errors']:
                print(f"\nErrors encountered ({len(results['errors'])}):")
                for error in results['errors'][:10]:  # Show first 10 errors
                    print(f"  - Analysis {error['analysis_id']}: {error['error']}")
                
                if len(results['errors']) > 10:
                    print(f"  ... and {len(results['errors']) - 10} more errors")
            
            # Run validation after migration
            if not args.dry_run and results['migrated_analyses'] > 0:
                logger.info("Validating migration results...")
                validation_results = await migration_service.validate_migration_results(args.project_id)
                
                print(f"\nPost-migration validation:")
                print(f"INVEST coverage: {validation_results['invest_coverage_percentage']:.1f}%")
                print(f"Invalid scores: {validation_results['invalid_invest_scores']}")
            
            print("\n" + "="*60)
            
            # Determine exit code
            if results['failed_analyses'] > 0:
                logger.warning("Some analyses failed to migrate")
                return 1
            else:
                logger.info("INVEST data migration completed successfully")
                return 0
                
    except Exception as e:
        logger.error(f"Error during INVEST data migration: {e}")
        print(f"\nERROR: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)