#!/usr/bin/env python3
"""
Test script for data migration functionality.

This script creates sample data and tests the data migration service.
"""

import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add app to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.data_migration_service import get_data_migration_service
from sqlalchemy import text
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def create_test_data():
    """Create test data for migration testing."""
    logger.info("Creating test data...")
    
    try:
        async with db_manager.get_session() as session:
            # Create a test client
            await session.execute(text("""
                INSERT OR IGNORE INTO clients (id, name, organization, pat, is_active, created_at)
                VALUES (1, 'Test Client', 'test-org', 'test-pat', 1, datetime('now'))
            """))
            
            # Create a test project
            await session.execute(text("""
                INSERT OR IGNORE INTO projects (id, client_id, ado_id, name, created_at)
                VALUES (1, 1, 'test-project-1', 'Test Project', datetime('now'))
            """))
            
            # Create a test feature
            await session.execute(text("""
                INSERT OR IGNORE INTO features (id, project_id, ado_id, title, state, created_at, updated_at)
                VALUES (1, 1, 'feature-1', 'Test Feature', 'Active', datetime('now'), datetime('now'))
            """))
            
            # Create test stories
            base_time = datetime.utcnow() - timedelta(days=30)
            
            for i in range(1, 6):  # Create 5 test stories
                story_time = base_time + timedelta(days=i)
                await session.execute(text("""
                    INSERT OR IGNORE INTO stories (
                        id, project_id, feature_id, ado_id, work_item_type, title, 
                        description, acceptance_criteria, state, changed_date, rev, 
                        content_hash, created_at, updated_at
                    ) VALUES (
                        :id, 1, 1, :ado_id, 'User Story', :title,
                        :description, :acceptance_criteria, 'Active', :changed_date, 1,
                        :content_hash, :created_at, :updated_at
                    )
                """), {
                    "id": i,
                    "ado_id": f"story-{i}",
                    "title": f"Test Story {i}",
                    "description": f"Description for test story {i}",
                    "acceptance_criteria": f"AC for story {i}",
                    "changed_date": story_time,
                    "content_hash": f"hash-{i}",
                    "created_at": story_time,
                    "updated_at": story_time
                })
            
            # Create test analyses with different scenarios
            analysis_scenarios = [
                # Story 1: Single analysis
                (1, 1, "local-llm", 4, "hash-1-1", base_time + timedelta(days=1, hours=1)),
                
                # Story 2: Multiple analyses (evolution)
                (2, 2, "local-llm", 3, "hash-2-1", base_time + timedelta(days=2, hours=1)),
                (3, 2, "local-llm", 4, "hash-2-2", base_time + timedelta(days=2, hours=2)),
                (4, 2, "local-llm", 5, "hash-2-3", base_time + timedelta(days=2, hours=3)),
                
                # Story 3: Mixed model types
                (5, 3, "ollama", 2, "hash-3-1", base_time + timedelta(days=3, hours=1)),
                (6, 3, "local-llm", 3, "hash-3-2", base_time + timedelta(days=3, hours=2)),
                
                # Story 4: Old analysis without version (to test migration)
                (7, 4, "legacy-model", 4, "hash-4-1", base_time + timedelta(days=4, hours=1)),
                
                # Story 5: Multiple analyses with same content (duplicates to clean)
                (8, 5, "local-llm", 3, "hash-5-1", base_time + timedelta(days=5, hours=1)),
                (9, 5, "local-llm", 3, "hash-5-1", base_time + timedelta(days=5, hours=2)),  # Duplicate
            ]
            
            for analysis_id, story_id, model_name, score, input_hash, created_at in analysis_scenarios:
                await session.execute(text("""
                    INSERT OR IGNORE INTO analyses (
                        id, story_id, model_name, created_at, overall_score, 
                        input_hash, analysis_text, version
                    ) VALUES (
                        :id, :story_id, :model_name, :created_at, :overall_score,
                        :input_hash, :analysis_text, 1
                    )
                """), {
                    "id": analysis_id,
                    "story_id": story_id,
                    "model_name": model_name,
                    "created_at": created_at,
                    "overall_score": score,
                    "input_hash": input_hash,
                    "analysis_text": f"Analysis text for story {story_id}"
                })
            
            await session.commit()
            
            # Get statistics
            stats_queries = {
                "stories": "SELECT COUNT(*) FROM stories",
                "analyses": "SELECT COUNT(*) FROM analyses",
                "features": "SELECT COUNT(*) FROM features"
            }
            
            stats = {}
            for key, query in stats_queries.items():
                result = await session.execute(text(query))
                stats[key] = result.scalar()
            
            logger.info(f"Test data created: {stats}")
            return True
            
    except Exception as e:
        logger.error(f"Failed to create test data: {e}")
        return False


async def test_data_migrations():
    """Test data migration functionality."""
    logger.info("Testing data migrations...")
    
    try:
        # Get data migration service
        service = get_data_migration_service()
        
        # Run all data migrations
        results = await service.run_all_data_migrations()
        
        # Analyze results
        print("\\n" + "="*60)
        print("DATA MIGRATION TEST RESULTS")
        print("="*60)
        
        for result in results:
            status_icon = "✅" if result.success else "❌"
            print(f"\\n{status_icon} {result.operation}")
            print(f"   Duration: {result.duration_seconds:.3f}s")
            print(f"   Records processed: {result.records_processed}")
            print(f"   Records updated: {result.records_updated}")
            print(f"   Errors: {len(result.errors)}")
            
            if result.details:
                print("   Details:")
                for key, value in result.details.items():
                    if isinstance(value, dict):
                        print(f"     {key}:")
                        for sub_key, sub_value in value.items():
                            print(f"       {sub_key}: {sub_value}")
                    elif isinstance(value, list):
                        print(f"     {key}: {len(value)} items")
                        for item in value[:3]:  # Show first 3 items
                            print(f"       - {item}")
                        if len(value) > 3:
                            print(f"       ... and {len(value) - 3} more")
                    else:
                        print(f"     {key}: {value}")
            
            if result.errors:
                print("   Errors:")
                for error in result.errors[:3]:  # Show first 3 errors
                    print(f"     - {error}")
                if len(result.errors) > 3:
                    print(f"     ... and {len(result.errors) - 3} more errors")
        
        # Get final status
        status = await service.get_migration_status()
        
        print("\\n" + "="*60)
        print("FINAL DATABASE STATUS")
        print("="*60)
        
        stats = status.get("basic_stats", {})
        print("\\nDatabase Statistics:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
        
        version_dist = status.get("version_distribution", {})
        if version_dist:
            print("\\nVersion Distribution:")
            for version, count in sorted(version_dist.items()):
                print(f"  Version {version}: {count} analyses")
        
        model_dist = status.get("model_version_distribution", {})
        if model_dist:
            print("\\nModel Version Distribution:")
            for model_version, count in model_dist.items():
                print(f"  {model_version}: {count} analyses")
        
        print("\\n" + "="*60)
        
        # Check if all migrations were successful
        failed_migrations = [r for r in results if not r.success]
        if failed_migrations:
            logger.error(f"❌ {len(failed_migrations)} migrations failed")
            return False
        else:
            logger.info("✅ All data migrations completed successfully")
            return True
            
    except Exception as e:
        logger.error(f"Data migration test failed: {e}")
        return False


async def verify_migration_results():
    """Verify that migration results are correct."""
    logger.info("Verifying migration results...")
    
    try:
        async with db_manager.get_session() as session:
            # Check version sequences
            version_check = await session.execute(text("""
                SELECT story_id, COUNT(*) as analysis_count, MAX(version) as max_version
                FROM analyses 
                GROUP BY story_id
            """))
            
            version_issues = []
            for story_id, count, max_version in version_check.fetchall():
                if count != max_version:
                    version_issues.append(f"Story {story_id}: {count} analyses but max version is {max_version}")
            
            # Check story tracking fields
            tracking_check = await session.execute(text("""
                SELECT 
                    s.id,
                    s.analysis_count,
                    s.first_analysis_at,
                    s.last_analysis_at,
                    COUNT(a.id) as actual_count,
                    MIN(a.created_at) as actual_first,
                    MAX(a.created_at) as actual_last
                FROM stories s
                LEFT JOIN analyses a ON s.id = a.story_id
                GROUP BY s.id
                HAVING s.analysis_count != COUNT(a.id)
                OR (s.analysis_count > 0 AND (
                    s.first_analysis_at != MIN(a.created_at) OR
                    s.last_analysis_at != MAX(a.created_at)
                ))
            """))
            
            tracking_issues = tracking_check.fetchall()
            
            # Check model versions
            model_version_check = await session.execute(text("""
                SELECT COUNT(*) FROM analyses WHERE model_version IS NULL
            """))
            
            missing_model_versions = model_version_check.scalar()
            
            # Check for duplicates
            duplicate_check = await session.execute(text("""
                SELECT story_id, input_hash, model_name, COUNT(*) as count
                FROM analyses
                GROUP BY story_id, input_hash, model_name
                HAVING COUNT(*) > 1
            """))
            
            duplicates = duplicate_check.fetchall()
            
            print("\\n" + "="*60)
            print("MIGRATION VERIFICATION RESULTS")
            print("="*60)
            
            # Report results
            if version_issues:
                print(f"\\n❌ Version sequence issues found: {len(version_issues)}")
                for issue in version_issues:
                    print(f"  - {issue}")
            else:
                print("\\n✅ Version sequences are correct")
            
            if tracking_issues:
                print(f"\\n❌ Story tracking issues found: {len(tracking_issues)}")
                for issue in tracking_issues:
                    print(f"  - Story {issue[0]}: tracking mismatch")
            else:
                print("\\n✅ Story tracking fields are correct")
            
            if missing_model_versions > 0:
                print(f"\\n❌ Missing model versions: {missing_model_versions}")
            else:
                print("\\n✅ All analyses have model versions")
            
            if duplicates:
                print(f"\\n❌ Duplicate analyses found: {len(duplicates)}")
                for dup in duplicates:
                    print(f"  - Story {dup[0]}, {dup[1]}, {dup[2]}: {dup[3]} duplicates")
            else:
                print("\\n✅ No duplicate analyses found")
            
            print("\\n" + "="*60)
            
            # Overall result
            total_issues = len(version_issues) + len(tracking_issues) + (1 if missing_model_versions > 0 else 0) + len(duplicates)
            
            if total_issues == 0:
                logger.info("✅ All migration verifications passed")
                return True
            else:
                logger.error(f"❌ {total_issues} verification issues found")
                return False
            
    except Exception as e:
        logger.error(f"Migration verification failed: {e}")
        return False


async def cleanup_test_data():
    """Clean up test data."""
    logger.info("Cleaning up test data...")
    
    try:
        async with db_manager.get_session() as session:
            # Delete in reverse order of dependencies
            cleanup_queries = [
                "DELETE FROM analyses",
                "DELETE FROM stories", 
                "DELETE FROM features",
                "DELETE FROM projects",
                "DELETE FROM clients"
            ]
            
            for query in cleanup_queries:
                await session.execute(text(query))
            
            await session.commit()
            logger.info("✅ Test data cleaned up")
            return True
            
    except Exception as e:
        logger.error(f"Failed to cleanup test data: {e}")
        return False


async def main():
    """Main test function."""
    print("ADO Sync Analyzer V2 - Data Migration Test")
    print("="*60)
    
    # Initialize database
    try:
        await db_manager.initialize()
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        sys.exit(1)
    
    try:
        # Step 1: Create test data
        if not await create_test_data():
            logger.error("Failed to create test data")
            sys.exit(1)
        
        # Step 2: Run data migrations
        if not await test_data_migrations():
            logger.error("Data migration tests failed")
            sys.exit(1)
        
        # Step 3: Verify results
        if not await verify_migration_results():
            logger.error("Migration verification failed")
            sys.exit(1)
        
        # Step 4: Cleanup (optional)
        cleanup = input("\\nCleanup test data? (y/N): ").lower().strip()
        if cleanup == 'y':
            await cleanup_test_data()
        
        print("\\n✅ All data migration tests passed!")
        
    except KeyboardInterrupt:
        logger.info("Test cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Test failed: {e}")
        sys.exit(1)
    finally:
        await db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())