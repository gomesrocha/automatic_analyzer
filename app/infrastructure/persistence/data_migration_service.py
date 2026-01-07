"""
Data migration service for programmatic data transformations.

This service handles data migrations that go beyond schema changes,
including data cleanup, version updates, and field population.
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from sqlalchemy import text, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)


class DataMigrationResult:
    """Result of a data migration operation."""
    
    def __init__(self, operation: str):
        self.operation = operation
        self.start_time = datetime.utcnow()
        self.end_time: Optional[datetime] = None
        self.records_processed = 0
        self.records_updated = 0
        self.records_failed = 0
        self.errors: List[str] = []
        self.success = False
        self.details: Dict = {}
    
    def complete(self, success: bool = True):
        """Mark the migration as complete."""
        self.end_time = datetime.utcnow()
        self.success = success
    
    @property
    def duration_seconds(self) -> float:
        """Get migration duration in seconds."""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0
    
    def add_error(self, error: str):
        """Add an error to the migration result."""
        self.errors.append(error)
        self.records_failed += 1
        logger.error(f"Data migration error in {self.operation}: {error}")
    
    def to_dict(self) -> Dict:
        """Convert result to dictionary."""
        return {
            "operation": self.operation,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "records_processed": self.records_processed,
            "records_updated": self.records_updated,
            "records_failed": self.records_failed,
            "success": self.success,
            "errors": self.errors,
            "details": self.details
        }


class DataMigrationService:
    """Service for programmatic data migrations."""
    
    def __init__(self):
        self.results: List[DataMigrationResult] = []
    
    async def run_all_data_migrations(self) -> List[DataMigrationResult]:
        """Run all data migration operations."""
        logger.info("Starting comprehensive data migration")
        
        self.results = []
        
        # Run migrations in order
        migrations = [
            self._migrate_analysis_versions,
            self._populate_story_analysis_tracking,
            self._update_analysis_model_versions,
            self._cleanup_orphaned_data,
            self._validate_data_consistency,
        ]
        
        for migration_func in migrations:
            try:
                result = await migration_func()
                self.results.append(result)
                
                if not result.success:
                    logger.error(f"Data migration failed: {result.operation}")
                    # Continue with other migrations even if one fails
                
            except Exception as e:
                logger.error(f"Data migration exception: {e}")
                result = DataMigrationResult(migration_func.__name__)
                result.add_error(str(e))
                result.complete(False)
                self.results.append(result)
        
        # Log summary
        self._log_migration_summary()
        
        return self.results
    
    async def _migrate_analysis_versions(self) -> DataMigrationResult:
        """Update existing analysis records with proper version numbers."""
        result = DataMigrationResult("migrate_analysis_versions")
        
        try:
            async with db_manager.get_session() as session:
                # Get all stories with analyses
                stories_query = text("""
                    SELECT DISTINCT story_id 
                    FROM analyses 
                    ORDER BY story_id
                """)
                
                stories_result = await session.execute(stories_query)
                story_ids = [row[0] for row in stories_result.fetchall()]
                
                logger.info(f"Processing version migration for {len(story_ids)} stories")
                
                for story_id in story_ids:
                    try:
                        # Get all analyses for this story ordered by creation date
                        analyses_query = text("""
                            SELECT id, created_at, version
                            FROM analyses 
                            WHERE story_id = :story_id 
                            ORDER BY created_at ASC
                        """)
                        
                        analyses_result = await session.execute(
                            analyses_query, 
                            {"story_id": story_id}
                        )
                        analyses = analyses_result.fetchall()
                        
                        # Update version numbers sequentially
                        for idx, (analysis_id, created_at, current_version) in enumerate(analyses):
                            new_version = idx + 1
                            
                            if current_version != new_version:
                                update_query = text("""
                                    UPDATE analyses 
                                    SET version = :version 
                                    WHERE id = :analysis_id
                                """)
                                
                                await session.execute(update_query, {
                                    "version": new_version,
                                    "analysis_id": analysis_id
                                })
                                
                                result.records_updated += 1
                            
                            result.records_processed += 1
                        
                        # Update score deltas for this story
                        await self._update_score_deltas_for_story(session, story_id)
                        
                    except Exception as e:
                        result.add_error(f"Failed to process story {story_id}: {e}")
                
                await session.commit()
                
                result.details = {
                    "stories_processed": len(story_ids),
                    "analyses_processed": result.records_processed,
                    "analyses_updated": result.records_updated
                }
                
                logger.info(f"Analysis version migration completed: {result.records_updated}/{result.records_processed} updated")
                result.complete(True)
                
        except Exception as e:
            result.add_error(f"Analysis version migration failed: {e}")
            result.complete(False)
        
        return result
    
    async def _update_score_deltas_for_story(self, session: AsyncSession, story_id: int):
        """Update score deltas for analyses of a specific story."""
        # Get all analyses for this story in version order
        analyses_query = text("""
            SELECT id, version, overall_score
            FROM analyses 
            WHERE story_id = :story_id 
            ORDER BY version ASC
        """)
        
        analyses_result = await session.execute(analyses_query, {"story_id": story_id})
        analyses = analyses_result.fetchall()
        
        previous_score = None
        
        for analysis_id, version, overall_score in analyses:
            score_delta = None
            
            if previous_score is not None and overall_score is not None:
                score_delta = overall_score - previous_score
            
            # Update the analysis with previous_score and score_delta
            update_query = text("""
                UPDATE analyses 
                SET previous_score = :previous_score,
                    score_delta = :score_delta
                WHERE id = :analysis_id
            """)
            
            await session.execute(update_query, {
                "previous_score": previous_score,
                "score_delta": score_delta,
                "analysis_id": analysis_id
            })
            
            if overall_score is not None:
                previous_score = overall_score
    
    async def _populate_story_analysis_tracking(self) -> DataMigrationResult:
        """Populate first_analysis_at, last_analysis_at, and analysis_count fields."""
        result = DataMigrationResult("populate_story_analysis_tracking")
        
        try:
            async with db_manager.get_session() as session:
                # Update all stories with analysis tracking data
                update_query = text("""
                    UPDATE stories 
                    SET first_analysis_at = (
                        SELECT MIN(created_at) 
                        FROM analyses 
                        WHERE analyses.story_id = stories.id
                    ),
                    last_analysis_at = (
                        SELECT MAX(created_at) 
                        FROM analyses 
                        WHERE analyses.story_id = stories.id
                    ),
                    analysis_count = (
                        SELECT COUNT(*) 
                        FROM analyses 
                        WHERE analyses.story_id = stories.id
                    )
                    WHERE EXISTS (
                        SELECT 1 FROM analyses WHERE analyses.story_id = stories.id
                    )
                """)
                
                update_result = await session.execute(update_query)
                result.records_updated = update_result.rowcount
                
                # Get total stories for processing count
                count_query = text("SELECT COUNT(*) FROM stories")
                count_result = await session.execute(count_query)
                result.records_processed = count_result.scalar()
                
                await session.commit()
                
                # Get statistics
                stats_query = text("""
                    SELECT 
                        COUNT(*) as total_stories,
                        COUNT(first_analysis_at) as stories_with_analysis,
                        AVG(analysis_count) as avg_analysis_count,
                        MAX(analysis_count) as max_analysis_count
                    FROM stories
                """)
                
                stats_result = await session.execute(stats_query)
                stats = stats_result.fetchone()
                
                result.details = {
                    "total_stories": stats[0],
                    "stories_with_analysis": stats[1],
                    "avg_analysis_count": round(stats[2] or 0, 2),
                    "max_analysis_count": stats[3] or 0
                }
                
                logger.info(f"Story analysis tracking populated: {result.records_updated} stories updated")
                result.complete(True)
                
        except Exception as e:
            result.add_error(f"Story analysis tracking population failed: {e}")
            result.complete(False)
        
        return result
    
    async def _update_analysis_model_versions(self) -> DataMigrationResult:
        """Update analysis records with model version information."""
        result = DataMigrationResult("update_analysis_model_versions")
        
        try:
            async with db_manager.get_session() as session:
                # Update analyses with missing model versions
                # Set default model version based on model_name
                update_queries = [
                    # Local LLM analyses
                    text("""
                        UPDATE analyses 
                        SET model_version = 'llama-3.2-1b-instruct-q4_k_m'
                        WHERE model_name = 'local-llm' 
                        AND model_version IS NULL
                    """),
                    
                    # Ollama analyses
                    text("""
                        UPDATE analyses 
                        SET model_version = COALESCE(model_name, 'ollama-unknown')
                        WHERE model_name LIKE 'ollama%' 
                        AND model_version IS NULL
                    """),
                    
                    # Other analyses
                    text("""
                        UPDATE analyses 
                        SET model_version = model_name || '-v1'
                        WHERE model_version IS NULL
                        AND model_name NOT IN ('local-llm')
                        AND model_name NOT LIKE 'ollama%'
                    """)
                ]
                
                total_updated = 0
                for query in update_queries:
                    update_result = await session.execute(query)
                    total_updated += update_result.rowcount
                
                result.records_updated = total_updated
                
                # Get total analyses count
                count_query = text("SELECT COUNT(*) FROM analyses")
                count_result = await session.execute(count_query)
                result.records_processed = count_result.scalar()
                
                await session.commit()
                
                # Get model version statistics
                stats_query = text("""
                    SELECT 
                        model_version,
                        COUNT(*) as count
                    FROM analyses 
                    WHERE model_version IS NOT NULL
                    GROUP BY model_version
                    ORDER BY count DESC
                """)
                
                stats_result = await session.execute(stats_query)
                model_stats = {row[0]: row[1] for row in stats_result.fetchall()}
                
                result.details = {
                    "model_version_distribution": model_stats,
                    "total_analyses": result.records_processed,
                    "analyses_with_version": sum(model_stats.values())
                }
                
                logger.info(f"Analysis model versions updated: {result.records_updated} analyses updated")
                result.complete(True)
                
        except Exception as e:
            result.add_error(f"Analysis model version update failed: {e}")
            result.complete(False)
        
        return result
    
    async def _cleanup_orphaned_data(self) -> DataMigrationResult:
        """Clean up orphaned data and inconsistencies."""
        result = DataMigrationResult("cleanup_orphaned_data")
        
        try:
            async with db_manager.get_session() as session:
                cleanup_operations = []
                
                # Clean up orphaned analyses (stories that don't exist)
                orphaned_analyses_query = text("""
                    DELETE FROM analyses 
                    WHERE story_id NOT IN (SELECT id FROM stories)
                """)
                
                orphaned_result = await session.execute(orphaned_analyses_query)
                orphaned_count = orphaned_result.rowcount
                if orphaned_count > 0:
                    cleanup_operations.append(f"Removed {orphaned_count} orphaned analyses")
                
                # Clean up stories with invalid feature_id references
                invalid_feature_query = text("""
                    UPDATE stories 
                    SET feature_id = NULL 
                    WHERE feature_id IS NOT NULL 
                    AND feature_id NOT IN (SELECT id FROM features)
                """)
                
                invalid_result = await session.execute(invalid_feature_query)
                invalid_count = invalid_result.rowcount
                if invalid_count > 0:
                    cleanup_operations.append(f"Fixed {invalid_count} invalid feature references")
                
                # Clean up duplicate analyses (same story, same input_hash, same model)
                duplicate_query = text("""
                    DELETE FROM analyses 
                    WHERE id NOT IN (
                        SELECT MIN(id) 
                        FROM analyses 
                        GROUP BY story_id, input_hash, model_name
                    )
                """)
                
                duplicate_result = await session.execute(duplicate_query)
                duplicate_count = duplicate_result.rowcount
                if duplicate_count > 0:
                    cleanup_operations.append(f"Removed {duplicate_count} duplicate analyses")
                
                result.records_updated = orphaned_count + invalid_count + duplicate_count
                result.records_processed = result.records_updated
                
                await session.commit()
                
                result.details = {
                    "cleanup_operations": cleanup_operations,
                    "orphaned_analyses_removed": orphaned_count,
                    "invalid_feature_refs_fixed": invalid_count,
                    "duplicate_analyses_removed": duplicate_count
                }
                
                logger.info(f"Data cleanup completed: {len(cleanup_operations)} operations performed")
                result.complete(True)
                
        except Exception as e:
            result.add_error(f"Data cleanup failed: {e}")
            result.complete(False)
        
        return result
    
    async def _validate_data_consistency(self) -> DataMigrationResult:
        """Validate data consistency after migrations."""
        result = DataMigrationResult("validate_data_consistency")
        
        try:
            async with db_manager.get_session() as session:
                validation_checks = []
                issues_found = []
                
                # Check 1: All analyses have valid story references
                orphaned_analyses_query = text("""
                    SELECT COUNT(*) 
                    FROM analyses 
                    WHERE story_id NOT IN (SELECT id FROM stories)
                """)
                
                orphaned_result = await session.execute(orphaned_analyses_query)
                orphaned_count = orphaned_result.scalar()
                
                validation_checks.append({
                    "check": "orphaned_analyses",
                    "count": orphaned_count,
                    "status": "pass" if orphaned_count == 0 else "fail"
                })
                
                if orphaned_count > 0:
                    issues_found.append(f"{orphaned_count} orphaned analyses found")
                
                # Check 2: All stories with feature_id have valid feature references
                invalid_features_query = text("""
                    SELECT COUNT(*) 
                    FROM stories 
                    WHERE feature_id IS NOT NULL 
                    AND feature_id NOT IN (SELECT id FROM features)
                """)
                
                invalid_features_result = await session.execute(invalid_features_query)
                invalid_features_count = invalid_features_result.scalar()
                
                validation_checks.append({
                    "check": "invalid_feature_references",
                    "count": invalid_features_count,
                    "status": "pass" if invalid_features_count == 0 else "fail"
                })
                
                if invalid_features_count > 0:
                    issues_found.append(f"{invalid_features_count} invalid feature references found")
                
                # Check 3: Analysis version sequences are correct
                version_issues_query = text("""
                    SELECT story_id, COUNT(*) as analysis_count, MAX(version) as max_version
                    FROM analyses 
                    GROUP BY story_id 
                    HAVING COUNT(*) != MAX(version)
                """)
                
                version_issues_result = await session.execute(version_issues_query)
                version_issues = version_issues_result.fetchall()
                
                validation_checks.append({
                    "check": "version_sequences",
                    "count": len(version_issues),
                    "status": "pass" if len(version_issues) == 0 else "fail"
                })
                
                if version_issues:
                    issues_found.append(f"{len(version_issues)} stories with incorrect version sequences")
                
                # Check 4: Story analysis tracking consistency
                tracking_issues_query = text("""
                    SELECT COUNT(*) 
                    FROM stories s
                    WHERE EXISTS (SELECT 1 FROM analyses WHERE story_id = s.id)
                    AND (
                        first_analysis_at IS NULL 
                        OR last_analysis_at IS NULL 
                        OR analysis_count = 0
                    )
                """)
                
                tracking_issues_result = await session.execute(tracking_issues_query)
                tracking_issues_count = tracking_issues_result.scalar()
                
                validation_checks.append({
                    "check": "analysis_tracking_consistency",
                    "count": tracking_issues_count,
                    "status": "pass" if tracking_issues_count == 0 else "fail"
                })
                
                if tracking_issues_count > 0:
                    issues_found.append(f"{tracking_issues_count} stories with inconsistent analysis tracking")
                
                result.records_processed = len(validation_checks)
                result.records_updated = 0  # Validation doesn't update records
                
                result.details = {
                    "validation_checks": validation_checks,
                    "issues_found": issues_found,
                    "total_checks": len(validation_checks),
                    "passed_checks": sum(1 for c in validation_checks if c["status"] == "pass"),
                    "failed_checks": sum(1 for c in validation_checks if c["status"] == "fail")
                }
                
                success = len(issues_found) == 0
                
                if success:
                    logger.info("Data consistency validation passed: no issues found")
                else:
                    logger.warning(f"Data consistency validation found {len(issues_found)} issues")
                    for issue in issues_found:
                        result.add_error(issue)
                
                result.complete(success)
                
        except Exception as e:
            result.add_error(f"Data consistency validation failed: {e}")
            result.complete(False)
        
        return result
    
    def _log_migration_summary(self):
        """Log summary of all migration results."""
        total_operations = len(self.results)
        successful_operations = sum(1 for r in self.results if r.success)
        failed_operations = total_operations - successful_operations
        
        total_records_processed = sum(r.records_processed for r in self.results)
        total_records_updated = sum(r.records_updated for r in self.results)
        total_errors = sum(len(r.errors) for r in self.results)
        
        logger.info(
            f"Data migration summary: {successful_operations}/{total_operations} operations successful",
            extra={
                "total_operations": total_operations,
                "successful_operations": successful_operations,
                "failed_operations": failed_operations,
                "total_records_processed": total_records_processed,
                "total_records_updated": total_records_updated,
                "total_errors": total_errors
            }
        )
        
        # Log details for each operation
        for result in self.results:
            status = "✅" if result.success else "❌"
            logger.info(
                f"{status} {result.operation}: {result.records_updated}/{result.records_processed} "
                f"records updated in {result.duration_seconds:.2f}s"
            )
            
            if result.errors:
                for error in result.errors[:3]:  # Log first 3 errors
                    logger.error(f"  Error: {error}")
                if len(result.errors) > 3:
                    logger.error(f"  ... and {len(result.errors) - 3} more errors")
    
    async def get_migration_status(self) -> Dict:
        """Get current migration status and statistics."""
        try:
            async with db_manager.get_session() as session:
                # Get basic statistics
                stats_queries = {
                    "total_stories": "SELECT COUNT(*) FROM stories",
                    "stories_with_analysis": "SELECT COUNT(*) FROM stories WHERE analysis_count > 0",
                    "total_analyses": "SELECT COUNT(*) FROM analyses",
                    "analyses_with_versions": "SELECT COUNT(*) FROM analyses WHERE version > 0",
                    "analyses_with_model_version": "SELECT COUNT(*) FROM analyses WHERE model_version IS NOT NULL",
                    "total_features": "SELECT COUNT(*) FROM features",
                    "total_reports": "SELECT COUNT(*) FROM reports"
                }
                
                stats = {}
                for key, query in stats_queries.items():
                    result = await session.execute(text(query))
                    stats[key] = result.scalar()
                
                # Get version distribution
                version_query = text("""
                    SELECT version, COUNT(*) as count
                    FROM analyses 
                    GROUP BY version 
                    ORDER BY version
                """)
                
                version_result = await session.execute(version_query)
                version_distribution = {row[0]: row[1] for row in version_result.fetchall()}
                
                # Get model version distribution
                model_version_query = text("""
                    SELECT model_version, COUNT(*) as count
                    FROM analyses 
                    WHERE model_version IS NOT NULL
                    GROUP BY model_version 
                    ORDER BY count DESC
                """)
                
                model_version_result = await session.execute(model_version_query)
                model_version_distribution = {row[0]: row[1] for row in model_version_result.fetchall()}
                
                return {
                    "timestamp": datetime.utcnow().isoformat(),
                    "basic_stats": stats,
                    "version_distribution": version_distribution,
                    "model_version_distribution": model_version_distribution,
                    "migration_results": [r.to_dict() for r in self.results]
                }
                
        except Exception as e:
            logger.error(f"Failed to get migration status: {e}")
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e),
                "migration_results": [r.to_dict() for r in self.results]
            }


# Global service instance
_data_migration_service: Optional[DataMigrationService] = None


def get_data_migration_service() -> DataMigrationService:
    """Get the global data migration service instance."""
    global _data_migration_service
    if _data_migration_service is None:
        _data_migration_service = DataMigrationService()
    return _data_migration_service


async def run_data_migrations() -> List[DataMigrationResult]:
    """Run all data migrations - convenience function."""
    service = get_data_migration_service()
    return await service.run_all_data_migrations()