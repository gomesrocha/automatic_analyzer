"""Database migrations and schema management."""

import logging
from typing import List

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.entities import Base

from app.domain.entities import Analysis, Client, Epic, Project, Story
from app.infrastructure.persistence.database import db_manager

logger = logging.getLogger(__name__)


class MigrationManager:
    """Manages database schema migrations."""
    
    def __init__(self):
        self.migrations: List[Migration] = [
            CreateTablesV1(),
            AddIndexesV1(),
            MigrateEpicToFeatureV2(),
            CreateReportsTableV2(),
            AddReportsIndexesV2(),
            AddINVESTFieldsV3(),
            CreateSyncHistoryTableV3(),
        ]
    
    async def run_migrations(self, validate_after: bool = True):
        """Run all pending migrations with optional validation."""
        logger.info("Starting database migrations")
        
        async with db_manager.get_session() as session:
            # Create migration tracking table if it doesn't exist
            await self._create_migration_table(session)
            
            # Get applied migrations
            applied_migrations = await self._get_applied_migrations(session)
            
            # Run pending migrations
            migrations_applied = []
            for migration in self.migrations:
                if migration.version not in applied_migrations:
                    logger.info(f"Running migration: {migration.name}")
                    try:
                        await migration.apply(session)
                        await self._record_migration(session, migration)
                        await session.commit()
                        migrations_applied.append(migration.version)
                        logger.info(f"Migration {migration.name} completed")
                        
                        # Validate individual migration if requested
                        if validate_after:
                            await self._validate_migration(migration.version)
                            
                    except Exception as e:
                        await session.rollback()
                        logger.error(f"Migration {migration.name} failed: {e}")
                        raise
                else:
                    logger.debug(f"Migration {migration.name} already applied")
        
        logger.info("Database migrations completed")
        
        # Run comprehensive validation if any migrations were applied
        if validate_after and migrations_applied:
            await self._run_comprehensive_validation()
    
    async def _validate_migration(self, migration_version: str):
        """Validate a specific migration after it's applied."""
        try:
            from app.infrastructure.persistence.migration_validator import validate_migrations
            
            logger.info(f"Validating migration {migration_version}")
            report = await validate_migrations(migration_version)
            
            if report.has_critical_errors:
                logger.error(f"Migration {migration_version} validation failed: {report.summary}")
                # Don't raise exception here as migration is already committed
            else:
                logger.info(f"Migration {migration_version} validation passed: {report.summary}")
                
        except Exception as e:
            logger.warning(f"Migration validation failed for {migration_version}: {e}")
    
    async def _run_comprehensive_validation(self):
        """Run comprehensive validation after all migrations."""
        try:
            from app.infrastructure.persistence.migration_validator import validate_migrations
            
            logger.info("Running comprehensive migration validation")
            report = await validate_migrations()
            
            if report.has_critical_errors:
                logger.error(f"Comprehensive migration validation failed: {report.summary}")
                logger.error("Critical errors found - manual intervention may be required")
            else:
                logger.info(f"Comprehensive migration validation passed: {report.summary}")
                
        except Exception as e:
            logger.warning(f"Comprehensive migration validation failed: {e}")
    
    async def rollback_migration(self, version: str):
        """Rollback a specific migration by version."""
        logger.warning(f"Rolling back migration version {version}")
        
        async with db_manager.get_session() as session:
            # Find the migration to rollback
            migration_to_rollback = None
            for migration in self.migrations:
                if migration.version == version:
                    migration_to_rollback = migration
                    break
            
            if not migration_to_rollback:
                raise ValueError(f"Migration version {version} not found")
            
            # Check if migration was applied
            applied_migrations = await self._get_applied_migrations(session)
            if version not in applied_migrations:
                logger.warning(f"Migration {version} was not applied, nothing to rollback")
                return
            
            # Execute rollback
            try:
                await migration_to_rollback.rollback(session)
                
                # Remove from migration tracking
                await session.execute(text("""
                    DELETE FROM schema_migrations WHERE version = :version
                """), {"version": version})
                
                await session.commit()
                logger.warning(f"Migration {migration_to_rollback.name} rolled back successfully")
                
            except Exception as e:
                await session.rollback()
                logger.error(f"Failed to rollback migration {migration_to_rollback.name}: {e}")
                raise
    
    async def rollback_to_version(self, target_version: str):
        """Rollback all migrations after the target version."""
        logger.warning(f"Rolling back to version {target_version}")
        
        async with db_manager.get_session() as session:
            applied_migrations = await self._get_applied_migrations(session)
            
            # Find migrations to rollback (in reverse order)
            migrations_to_rollback = []
            for migration in reversed(self.migrations):
                if migration.version in applied_migrations:
                    if migration.version == target_version:
                        break
                    migrations_to_rollback.append(migration)
            
            # Execute rollbacks
            for migration in migrations_to_rollback:
                logger.warning(f"Rolling back migration: {migration.name}")
                try:
                    await migration.rollback(session)
                    
                    # Remove from migration tracking
                    await session.execute(text("""
                        DELETE FROM schema_migrations WHERE version = :version
                    """), {"version": migration.version})
                    
                    await session.commit()
                    logger.warning(f"Migration {migration.name} rolled back successfully")
                    
                except Exception as e:
                    await session.rollback()
                    logger.error(f"Failed to rollback migration {migration.name}: {e}")
                    raise
        
        logger.warning(f"Rollback to version {target_version} completed")
    
    async def _create_migration_table(self, session: AsyncSession):
        """Create migration tracking table."""
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        await session.commit()
    
    async def _get_applied_migrations(self, session: AsyncSession) -> set:
        """Get list of applied migration versions."""
        result = await session.execute(text("SELECT version FROM schema_migrations"))
        return {row[0] for row in result.fetchall()}
    
    async def _record_migration(self, session: AsyncSession, migration: "Migration"):
        """Record that a migration has been applied."""
        await session.execute(text("""
            INSERT INTO schema_migrations (version, name) VALUES (:version, :name)
        """), {"version": migration.version, "name": migration.name})


class Migration:
    """Base class for database migrations."""
    
    def __init__(self, version: str, name: str):
        self.version = version
        self.name = name
    
    async def apply(self, session: AsyncSession):
        """Apply the migration."""
        raise NotImplementedError
    
    async def rollback(self, session: AsyncSession):
        """Rollback the migration (optional)."""
        logger.warning(f"Rollback not implemented for migration {self.name}")
        raise NotImplementedError(f"Rollback not implemented for migration {self.name}")


class CreateTablesV1(Migration):
    """Initial table creation migration."""
    
    def __init__(self):
        super().__init__("001", "Create initial tables")
    
    async def apply(self, session: AsyncSession):
        """Create all tables using SQLModel metadata."""
        # Import all entities to ensure they're registered with SQLModel
        from app.domain.entities import Analysis, Client, Epic, Feature, Project, Story, Report, Base
        
        # Create all tables using raw SQL since the tables already exist
        # This migration is mainly for tracking purposes
        logger.info("Tables already exist, marking migration as applied")


class AddIndexesV1(Migration):
    """Add performance indexes."""
    
    def __init__(self):
        super().__init__("002", "Add performance indexes")
    
    async def apply(self, session: AsyncSession):
        """Add indexes for better query performance."""
        indexes = [
            # Stories table indexes
            "CREATE INDEX IF NOT EXISTS idx_stories_changed_date ON stories(changed_date)",
            "CREATE INDEX IF NOT EXISTS idx_stories_project_changed ON stories(project_id, changed_date)",
            "CREATE INDEX IF NOT EXISTS idx_stories_epic_id ON stories(epic_id)",
            
            # Analyses table indexes
            "CREATE INDEX IF NOT EXISTS idx_analyses_story_created ON analyses(story_id, created_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_analyses_model_created ON analyses(model_name, created_at DESC)",
            
            # Clients table indexes
            "CREATE INDEX IF NOT EXISTS idx_clients_active ON clients(is_active)",
            "CREATE INDEX IF NOT EXISTS idx_clients_last_sync ON clients(last_sync_at)",
            
            # Projects table indexes
            "CREATE INDEX IF NOT EXISTS idx_projects_client ON projects(client_id)",
            
            # Epics table indexes
            "CREATE INDEX IF NOT EXISTS idx_epics_project ON epics(project_id)",
        ]
        
        for index_sql in indexes:
            await session.execute(text(index_sql))


class MigrateEpicToFeatureV2(Migration):
    """Migrate Epic to Feature and add evolution tracking fields."""
    
    def __init__(self):
        super().__init__("003", "Migrate Epic to Feature and add evolution tracking")
    
    async def apply(self, session: AsyncSession):
        """Migrate Epic table to Feature and update related tables."""
        logger.info("Starting Epic to Feature migration")
        
        # Step 1: Create features table
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS features (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                ado_id VARCHAR(255) NOT NULL,
                title TEXT NOT NULL,
                state VARCHAR(100),
                url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id),
                CONSTRAINT uq_feature_project_ado UNIQUE (project_id, ado_id)
            )
        """))
        
        # Step 2: Copy data from epics to features
        await session.execute(text("""
            INSERT INTO features (id, project_id, ado_id, title, state, url, created_at, updated_at)
            SELECT id, project_id, ado_id, title, state, url, created_at, created_at
            FROM epics
        """))
        
        # Step 3: Add new columns to stories table
        try:
            await session.execute(text("ALTER TABLE stories ADD COLUMN feature_id INTEGER"))
        except Exception:
            logger.debug("feature_id column already exists")
        
        try:
            await session.execute(text("ALTER TABLE stories ADD COLUMN first_analysis_at TIMESTAMP"))
        except Exception:
            logger.debug("first_analysis_at column already exists")
        
        try:
            await session.execute(text("ALTER TABLE stories ADD COLUMN last_analysis_at TIMESTAMP"))
        except Exception:
            logger.debug("last_analysis_at column already exists")
        
        try:
            await session.execute(text("ALTER TABLE stories ADD COLUMN analysis_count INTEGER DEFAULT 0"))
        except Exception:
            logger.debug("analysis_count column already exists")
        
        # Step 4: Migrate epic_id to feature_id in stories
        await session.execute(text("""
            UPDATE stories 
            SET feature_id = epic_id 
            WHERE epic_id IS NOT NULL AND feature_id IS NULL
        """))
        
        # Step 5: Add new columns to analyses table
        try:
            await session.execute(text("ALTER TABLE analyses ADD COLUMN version INTEGER DEFAULT 1"))
        except Exception:
            logger.debug("version column already exists")
        
        try:
            await session.execute(text("ALTER TABLE analyses ADD COLUMN previous_score INTEGER"))
        except Exception:
            logger.debug("previous_score column already exists")
        
        try:
            await session.execute(text("ALTER TABLE analyses ADD COLUMN score_delta INTEGER"))
        except Exception:
            logger.debug("score_delta column already exists")
        
        try:
            await session.execute(text("ALTER TABLE analyses ADD COLUMN change_reason VARCHAR(100)"))
        except Exception:
            logger.debug("change_reason column already exists")
        
        try:
            await session.execute(text("ALTER TABLE analyses ADD COLUMN model_version VARCHAR(50)"))
        except Exception:
            logger.debug("model_version column already exists")
        
        try:
            await session.execute(text("ALTER TABLE analyses ADD COLUMN processing_time_ms INTEGER"))
        except Exception:
            logger.debug("processing_time_ms column already exists")
        
        # Step 6: Update story analysis tracking fields
        await session.execute(text("""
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
        """))
        
        # Step 7: Add indexes for new columns
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_stories_feature_id ON stories(feature_id)",
            "CREATE INDEX IF NOT EXISTS idx_stories_first_analysis ON stories(first_analysis_at)",
            "CREATE INDEX IF NOT EXISTS idx_stories_last_analysis ON stories(last_analysis_at)",
            "CREATE INDEX IF NOT EXISTS idx_analyses_version ON analyses(story_id, version DESC)",
            "CREATE INDEX IF NOT EXISTS idx_analyses_score_delta ON analyses(score_delta)",
            "CREATE INDEX IF NOT EXISTS idx_features_project ON features(project_id)",
            "CREATE INDEX IF NOT EXISTS idx_features_state ON features(state)",
        ]
        
        for index_sql in indexes:
            await session.execute(text(index_sql))
        
        logger.info("Epic to Feature migration completed successfully")
    
    async def rollback(self, session: AsyncSession):
        """Rollback Epic to Feature migration."""
        logger.warning("Rolling back Epic to Feature migration")
        
        # Step 1: Restore epic_id from feature_id in stories
        await session.execute(text("""
            UPDATE stories 
            SET epic_id = feature_id 
            WHERE feature_id IS NOT NULL
        """))
        
        # Step 2: Remove new columns from stories table (SQLite doesn't support DROP COLUMN easily)
        # We'll just clear the data for now
        await session.execute(text("""
            UPDATE stories 
            SET feature_id = NULL, 
                first_analysis_at = NULL, 
                last_analysis_at = NULL, 
                analysis_count = 0
        """))
        
        # Step 3: Remove new columns from analyses table
        await session.execute(text("""
            UPDATE analyses 
            SET version = 1, 
                previous_score = NULL, 
                score_delta = NULL, 
                change_reason = NULL, 
                model_version = NULL, 
                processing_time_ms = NULL
        """))
        
        # Step 4: Drop features table (this will cascade)
        await session.execute(text("DROP TABLE IF EXISTS features"))
        
        logger.warning("Epic to Feature migration rollback completed")


class CreateReportsTableV2(Migration):
    """Create reports table for report generation system."""
    
    def __init__(self):
        super().__init__("004", "Create reports table")
    
    async def apply(self, session: AsyncSession):
        """Create reports table with proper structure."""
        logger.info("Creating reports table")
        
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                report_type VARCHAR(50) NOT NULL,
                title VARCHAR(255) NOT NULL,
                description TEXT,
                filters_json TEXT,
                total_stories INTEGER NOT NULL,
                analyzed_stories INTEGER NOT NULL,
                avg_score FLOAT,
                file_path VARCHAR(500),
                file_size_bytes INTEGER,
                generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                generated_by VARCHAR(100),
                expires_at DATETIME,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                error_message TEXT,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                CHECK (status IN ('pending', 'generating', 'completed', 'failed', 'expired')),
                CHECK (report_type IN ('html', 'json', 'pdf', 'csv')),
                CHECK (total_stories >= 0),
                CHECK (analyzed_stories >= 0),
                CHECK (analyzed_stories <= total_stories),
                CHECK (avg_score IS NULL OR (avg_score >= 1.0 AND avg_score <= 5.0)),
                CHECK (file_size_bytes IS NULL OR file_size_bytes >= 0)
            )
        """))
        
        logger.info("Reports table created successfully")
    
    async def rollback(self, session: AsyncSession):
        """Rollback reports table creation."""
        logger.warning("Rolling back reports table creation")
        await session.execute(text("DROP TABLE IF EXISTS reports"))
        logger.warning("Reports table rollback completed")


class AddReportsIndexesV2(Migration):
    """Add performance indexes for reports table."""
    
    def __init__(self):
        super().__init__("005", "Add reports table indexes")
    
    async def apply(self, session: AsyncSession):
        """Add indexes for reports table performance."""
        logger.info("Adding reports table indexes")
        
        indexes = [
            # Primary lookup indexes
            "CREATE INDEX IF NOT EXISTS idx_reports_project_id ON reports(project_id)",
            "CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status)",
            "CREATE INDEX IF NOT EXISTS idx_reports_type ON reports(report_type)",
            
            # Time-based indexes
            "CREATE INDEX IF NOT EXISTS idx_reports_generated_at ON reports(generated_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_reports_expires_at ON reports(expires_at)",
            
            # Composite indexes for common queries
            "CREATE INDEX IF NOT EXISTS idx_reports_project_status ON reports(project_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_reports_project_generated ON reports(project_id, generated_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_reports_status_expires ON reports(status, expires_at)",
            
            # Performance indexes
            "CREATE INDEX IF NOT EXISTS idx_reports_generated_by ON reports(generated_by)",
            "CREATE INDEX IF NOT EXISTS idx_reports_file_path ON reports(file_path)",
            
            # Cleanup indexes
            "CREATE INDEX IF NOT EXISTS idx_reports_cleanup ON reports(status, expires_at, generated_at)",
        ]
        
        for index_sql in indexes:
            await session.execute(text(index_sql))
        
        logger.info("Reports table indexes created successfully")
    
    async def rollback(self, session: AsyncSession):
        """Rollback reports table indexes."""
        logger.warning("Rolling back reports table indexes")
        
        # Drop all reports-related indexes
        indexes_to_drop = [
            "idx_reports_project_id",
            "idx_reports_status", 
            "idx_reports_type",
            "idx_reports_generated_at",
            "idx_reports_expires_at",
            "idx_reports_project_status",
            "idx_reports_project_generated",
            "idx_reports_status_expires",
            "idx_reports_generated_by",
            "idx_reports_file_path",
            "idx_reports_cleanup"
        ]
        
        for index_name in indexes_to_drop:
            await session.execute(text(f"DROP INDEX IF EXISTS {index_name}"))
        
        logger.warning("Reports table indexes rollback completed")


# Global migration manager
migration_manager = MigrationManager()


async def run_migrations(validate_after: bool = True):
    """Run database migrations - called during application startup."""
    await migration_manager.run_migrations(validate_after=validate_after)


async def validate_database():
    """Validate database integrity - can be called independently."""
    from app.infrastructure.persistence.migration_validator import validate_migrations
    return await validate_migrations()


async def get_migration_status():
    """Get current migration status and validation report."""
    from app.infrastructure.persistence.migration_validator import validate_migrations
    
    async with db_manager.get_session() as session:
        # Get applied migrations
        result = await session.execute(text("""
            SELECT version, name, applied_at FROM schema_migrations ORDER BY version
        """))
        applied_migrations = [
            {
                "version": row[0],
                "name": row[1],
                "applied_at": row[2].isoformat() if row[2] else None
            }
            for row in result.fetchall()
        ]
        
        # Get validation report
        validation_report = await validate_migrations()
        
        return {
            "applied_migrations": applied_migrations,
            "total_migrations": len(migration_manager.migrations),
            "validation": {
                "total_checks": validation_report.total_checks,
                "passed_checks": validation_report.passed_checks,
                "failed_checks": validation_report.failed_checks,
                "warnings": validation_report.warnings,
                "success_rate": validation_report.success_rate,
                "has_critical_errors": validation_report.has_critical_errors,
                "summary": validation_report.summary
            }
        }


class AddINVESTFieldsV3(Migration):
    """Add INVEST fields to analyses table."""
    
    def __init__(self):
        super().__init__("006", "Add INVEST fields to analyses table")
    
    async def apply(self, session: AsyncSession):
        """Add INVEST score fields to analyses table."""
        logger.info("Adding INVEST fields to analyses table")
        
        # Add INVEST score columns
        invest_columns = [
            "ALTER TABLE analyses ADD COLUMN independent_score INTEGER",
            "ALTER TABLE analyses ADD COLUMN negotiable_score INTEGER", 
            "ALTER TABLE analyses ADD COLUMN valuable_score INTEGER",
            "ALTER TABLE analyses ADD COLUMN estimable_score INTEGER",
            "ALTER TABLE analyses ADD COLUMN small_score INTEGER",
            "ALTER TABLE analyses ADD COLUMN testable_score INTEGER",
        ]
        
        for column_sql in invest_columns:
            try:
                await session.execute(text(column_sql))
            except Exception as e:
                if "duplicate column name" in str(e).lower():
                    logger.debug(f"Column already exists: {column_sql}")
                else:
                    raise
        
        # Add acceptance criteria tracking columns
        criteria_columns = [
            "ALTER TABLE analyses ADD COLUMN has_acceptance_criteria BOOLEAN DEFAULT TRUE",
            "ALTER TABLE analyses ADD COLUMN penalty_reason VARCHAR(100)",
            "ALTER TABLE analyses ADD COLUMN invest_analysis_text TEXT",
        ]
        
        for column_sql in criteria_columns:
            try:
                await session.execute(text(column_sql))
            except Exception as e:
                if "duplicate column name" in str(e).lower():
                    logger.debug(f"Column already exists: {column_sql}")
                else:
                    raise
        
        # Add check constraints for INVEST scores (1-5 range)
        constraints = [
            ("ck_analyses_independent_score_range", "independent_score IS NULL OR (independent_score >= 1 AND independent_score <= 5)"),
            ("ck_analyses_negotiable_score_range", "negotiable_score IS NULL OR (negotiable_score >= 1 AND negotiable_score <= 5)"),
            ("ck_analyses_valuable_score_range", "valuable_score IS NULL OR (valuable_score >= 1 AND valuable_score <= 5)"),
            ("ck_analyses_estimable_score_range", "estimable_score IS NULL OR (estimable_score >= 1 AND estimable_score <= 5)"),
            ("ck_analyses_small_score_range", "small_score IS NULL OR (small_score >= 1 AND small_score <= 5)"),
            ("ck_analyses_testable_score_range", "testable_score IS NULL OR (testable_score >= 1 AND testable_score <= 5)"),
        ]
        
        for constraint_name, constraint_condition in constraints:
            try:
                # SQLite doesn't support adding check constraints to existing tables easily
                # We'll skip this for now and rely on application-level validation
                logger.debug(f"Skipping check constraint {constraint_name} (SQLite limitation)")
            except Exception as e:
                logger.warning(f"Failed to add constraint {constraint_name}: {e}")
        
        # Add indexes for INVEST fields
        invest_indexes = [
            "CREATE INDEX IF NOT EXISTS idx_analyses_invest_scores ON analyses(testable_score, has_acceptance_criteria)",
            "CREATE INDEX IF NOT EXISTS idx_analyses_penalty_reason ON analyses(penalty_reason)",
            "CREATE INDEX IF NOT EXISTS idx_analyses_has_criteria ON analyses(has_acceptance_criteria)",
            "CREATE INDEX IF NOT EXISTS idx_analyses_invest_overall ON analyses(story_id, independent_score, testable_score)",
        ]
        
        for index_sql in invest_indexes:
            await session.execute(text(index_sql))
        
        logger.info("INVEST fields added to analyses table successfully")
    
    async def rollback(self, session: AsyncSession):
        """Rollback INVEST fields addition."""
        logger.warning("Rolling back INVEST fields addition")
        
        # SQLite doesn't support DROP COLUMN easily, so we'll clear the data
        await session.execute(text("""
            UPDATE analyses 
            SET independent_score = NULL,
                negotiable_score = NULL,
                valuable_score = NULL,
                estimable_score = NULL,
                small_score = NULL,
                testable_score = NULL,
                has_acceptance_criteria = TRUE,
                penalty_reason = NULL,
                invest_analysis_text = NULL
        """))
        
        # Drop indexes
        invest_indexes = [
            "idx_analyses_invest_scores",
            "idx_analyses_penalty_reason", 
            "idx_analyses_has_criteria",
            "idx_analyses_invest_overall"
        ]
        
        for index_name in invest_indexes:
            await session.execute(text(f"DROP INDEX IF EXISTS {index_name}"))
        
        logger.warning("INVEST fields rollback completed")


class CreateSyncHistoryTableV3(Migration):
    """Create sync history table for incremental sync tracking."""
    
    def __init__(self):
        super().__init__("007", "Create sync history table")
    
    async def apply(self, session: AsyncSession):
        """Create sync history table."""
        logger.info("Creating sync history table")
        
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS sync_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                sync_type VARCHAR(20) NOT NULL,
                started_at DATETIME NOT NULL,
                completed_at DATETIME,
                items_checked INTEGER DEFAULT 0,
                items_changed INTEGER DEFAULT 0,
                items_processed INTEGER DEFAULT 0,
                errors_count INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'running',
                error_message TEXT,
                last_successful_sync DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                CHECK (sync_type IN ('full', 'incremental')),
                CHECK (status IN ('running', 'completed', 'failed', 'cancelled')),
                CHECK (items_checked >= 0),
                CHECK (items_changed >= 0),
                CHECK (items_processed >= 0),
                CHECK (errors_count >= 0),
                CHECK (items_changed <= items_checked),
                CHECK (items_processed <= items_checked)
            )
        """))
        
        # Add indexes for sync history
        sync_indexes = [
            "CREATE INDEX IF NOT EXISTS idx_sync_history_project_id ON sync_history(project_id)",
            "CREATE INDEX IF NOT EXISTS idx_sync_history_status ON sync_history(status)",
            "CREATE INDEX IF NOT EXISTS idx_sync_history_sync_type ON sync_history(sync_type)",
            "CREATE INDEX IF NOT EXISTS idx_sync_history_started_at ON sync_history(started_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_sync_history_project_success ON sync_history(project_id, status, completed_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_sync_history_cleanup ON sync_history(project_id, started_at, status)",
        ]
        
        for index_sql in sync_indexes:
            await session.execute(text(index_sql))
        
        logger.info("Sync history table created successfully")
    
    async def rollback(self, session: AsyncSession):
        """Rollback sync history table creation."""
        logger.warning("Rolling back sync history table creation")
        
        # Drop indexes first
        sync_indexes = [
            "idx_sync_history_project_id",
            "idx_sync_history_status",
            "idx_sync_history_sync_type", 
            "idx_sync_history_started_at",
            "idx_sync_history_project_success",
            "idx_sync_history_cleanup"
        ]
        
        for index_name in sync_indexes:
            await session.execute(text(f"DROP INDEX IF EXISTS {index_name}"))
        
        # Drop table
        await session.execute(text("DROP TABLE IF EXISTS sync_history"))
        
        logger.warning("Sync history table rollback completed")