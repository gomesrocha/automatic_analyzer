"""Migration validation system for ensuring data integrity after migrations."""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.database import db_manager

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of a validation check."""
    check_name: str
    status: bool
    message: str
    details: Optional[Dict[str, Any]] = None
    severity: str = "error"  # error, warning, info


@dataclass
class ValidationReport:
    """Complete validation report."""
    migration_version: Optional[str]
    validation_time: datetime
    total_checks: int
    passed_checks: int
    failed_checks: int
    warnings: int
    results: List[ValidationResult]
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        if self.total_checks == 0:
            return 100.0
        return (self.passed_checks / self.total_checks) * 100.0
    
    @property
    def has_critical_errors(self) -> bool:
        """Check if there are any critical errors."""
        return any(r.severity == "error" and not r.status for r in self.results)
    
    @property
    def summary(self) -> str:
        """Generate a summary string."""
        return (
            f"Validation Report: {self.passed_checks}/{self.total_checks} checks passed "
            f"({self.success_rate:.1f}%), {self.warnings} warnings"
        )


class MigrationValidator:
    """Validates database integrity after migrations."""
    
    def __init__(self):
        self.validation_checks = [
            self._validate_table_existence,
            self._validate_foreign_key_integrity,
            self._validate_data_consistency,
            self._validate_index_existence,
            self._validate_epic_to_feature_migration,
            self._validate_analysis_tracking_fields,
            self._validate_reports_table_structure,
            self._validate_data_completeness,
            self._validate_constraint_integrity,
            self._validate_migration_tracking,
        ]
    
    async def validate_all(self, migration_version: Optional[str] = None) -> ValidationReport:
        """Run all validation checks and return a comprehensive report."""
        logger.info("Starting comprehensive migration validation")
        
        results = []
        
        async with db_manager.get_session() as session:
            for check in self.validation_checks:
                try:
                    result = await check(session)
                    results.append(result)
                    
                    if result.status:
                        logger.debug(f"✅ {result.check_name}: {result.message}")
                    else:
                        if result.severity == "error":
                            logger.error(f"❌ {result.check_name}: {result.message}")
                        else:
                            logger.warning(f"⚠️  {result.check_name}: {result.message}")
                            
                except Exception as e:
                    error_result = ValidationResult(
                        check_name=check.__name__,
                        status=False,
                        message=f"Validation check failed: {str(e)}",
                        severity="error"
                    )
                    results.append(error_result)
                    logger.error(f"❌ {check.__name__} failed: {e}")
        
        # Generate report
        passed_checks = sum(1 for r in results if r.status)
        failed_checks = sum(1 for r in results if not r.status)
        warnings = sum(1 for r in results if r.severity == "warning")
        
        report = ValidationReport(
            migration_version=migration_version,
            validation_time=datetime.utcnow(),
            total_checks=len(results),
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            warnings=warnings,
            results=results
        )
        
        logger.info(f"Migration validation completed: {report.summary}")
        
        if report.has_critical_errors:
            logger.error("❌ Critical errors found in migration validation!")
        
        return report
    
    async def validate_specific_migration(self, migration_version: str) -> ValidationReport:
        """Validate a specific migration."""
        logger.info(f"Validating migration version {migration_version}")
        
        # Run targeted validation based on migration version
        if migration_version == "003":  # Epic to Feature migration
            return await self._validate_epic_feature_migration_specific()
        elif migration_version == "004":  # Reports table
            return await self._validate_reports_migration_specific()
        else:
            # Run all validations for unknown migrations
            return await self.validate_all(migration_version)
    
    async def _validate_table_existence(self, session: AsyncSession) -> ValidationResult:
        """Validate that all required tables exist."""
        required_tables = [
            "clients", "projects", "features", "epics", "stories", 
            "analyses", "reports", "schema_migrations"
        ]
        
        missing_tables = []
        
        for table in required_tables:
            result = await session.execute(text(f"""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='{table}'
            """))
            
            if not result.fetchone():
                missing_tables.append(table)
        
        if missing_tables:
            return ValidationResult(
                check_name="Table Existence",
                status=False,
                message=f"Missing tables: {', '.join(missing_tables)}",
                details={"missing_tables": missing_tables}
            )
        
        return ValidationResult(
            check_name="Table Existence",
            status=True,
            message=f"All {len(required_tables)} required tables exist"
        )
    
    async def _validate_foreign_key_integrity(self, session: AsyncSession) -> ValidationResult:
        """Validate foreign key relationships."""
        integrity_checks = [
            {
                "name": "Projects → Clients",
                "query": """
                    SELECT COUNT(*) FROM projects p 
                    LEFT JOIN clients c ON p.client_id = c.id 
                    WHERE c.id IS NULL
                """,
                "description": "Projects without valid client references"
            },
            {
                "name": "Stories → Projects",
                "query": """
                    SELECT COUNT(*) FROM stories s 
                    LEFT JOIN projects p ON s.project_id = p.id 
                    WHERE p.id IS NULL
                """,
                "description": "Stories without valid project references"
            },
            {
                "name": "Stories → Features",
                "query": """
                    SELECT COUNT(*) FROM stories s 
                    LEFT JOIN features f ON s.feature_id = f.id 
                    WHERE s.feature_id IS NOT NULL AND f.id IS NULL
                """,
                "description": "Stories with invalid feature references"
            },
            {
                "name": "Features → Projects",
                "query": """
                    SELECT COUNT(*) FROM features f 
                    LEFT JOIN projects p ON f.project_id = p.id 
                    WHERE p.id IS NULL
                """,
                "description": "Features without valid project references"
            },
            {
                "name": "Analyses → Stories",
                "query": """
                    SELECT COUNT(*) FROM analyses a 
                    LEFT JOIN stories s ON a.story_id = s.id 
                    WHERE s.id IS NULL
                """,
                "description": "Analyses without valid story references"
            },
            {
                "name": "Reports → Projects",
                "query": """
                    SELECT COUNT(*) FROM reports r 
                    LEFT JOIN projects p ON r.project_id = p.id 
                    WHERE p.id IS NULL
                """,
                "description": "Reports without valid project references"
            }
        ]
        
        violations = []
        
        for check in integrity_checks:
            result = await session.execute(text(check["query"]))
            count = result.scalar()
            
            if count > 0:
                violations.append({
                    "check": check["name"],
                    "count": count,
                    "description": check["description"]
                })
        
        if violations:
            return ValidationResult(
                check_name="Foreign Key Integrity",
                status=False,
                message=f"Found {len(violations)} foreign key violations",
                details={"violations": violations}
            )
        
        return ValidationResult(
            check_name="Foreign Key Integrity",
            status=True,
            message="All foreign key relationships are valid"
        )
    
    async def _validate_data_consistency(self, session: AsyncSession) -> ValidationResult:
        """Validate data consistency across tables."""
        consistency_checks = [
            {
                "name": "Story Analysis Count",
                "query": """
                    SELECT COUNT(*) FROM stories s
                    WHERE s.analysis_count != (
                        SELECT COUNT(*) FROM analyses a WHERE a.story_id = s.id
                    )
                """,
                "description": "Stories with incorrect analysis_count"
            },
            {
                "name": "Story First Analysis Date",
                "query": """
                    SELECT COUNT(*) FROM stories s
                    WHERE s.first_analysis_at IS NOT NULL 
                    AND s.first_analysis_at != (
                        SELECT MIN(created_at) FROM analyses a WHERE a.story_id = s.id
                    )
                """,
                "description": "Stories with incorrect first_analysis_at"
            },
            {
                "name": "Story Last Analysis Date",
                "query": """
                    SELECT COUNT(*) FROM stories s
                    WHERE s.last_analysis_at IS NOT NULL 
                    AND s.last_analysis_at != (
                        SELECT MAX(created_at) FROM analyses a WHERE a.story_id = s.id
                    )
                """,
                "description": "Stories with incorrect last_analysis_at"
            },
            {
                "name": "Analysis Version Sequence",
                "query": """
                    SELECT COUNT(*) FROM (
                        SELECT story_id, version, 
                               ROW_NUMBER() OVER (PARTITION BY story_id ORDER BY created_at) as expected_version
                        FROM analyses
                    ) WHERE version != expected_version
                """,
                "description": "Analyses with incorrect version numbers"
            }
        ]
        
        inconsistencies = []
        
        for check in consistency_checks:
            result = await session.execute(text(check["query"]))
            count = result.scalar()
            
            if count > 0:
                inconsistencies.append({
                    "check": check["name"],
                    "count": count,
                    "description": check["description"]
                })
        
        if inconsistencies:
            return ValidationResult(
                check_name="Data Consistency",
                status=False,
                message=f"Found {len(inconsistencies)} data consistency issues",
                details={"inconsistencies": inconsistencies},
                severity="warning"  # These can often be auto-corrected
            )
        
        return ValidationResult(
            check_name="Data Consistency",
            status=True,
            message="All data consistency checks passed"
        )
    
    async def _validate_index_existence(self, session: AsyncSession) -> ValidationResult:
        """Validate that required indexes exist."""
        required_indexes = [
            "idx_stories_changed_date",
            "idx_stories_project_changed",
            "idx_stories_feature_id",
            "idx_analyses_story_created",
            "idx_clients_active",
            "idx_projects_client",
            "idx_features_project",
            "idx_reports_project_id",
            "idx_reports_status"
        ]
        
        missing_indexes = []
        
        for index in required_indexes:
            result = await session.execute(text(f"""
                SELECT name FROM sqlite_master 
                WHERE type='index' AND name='{index}'
            """))
            
            if not result.fetchone():
                missing_indexes.append(index)
        
        if missing_indexes:
            return ValidationResult(
                check_name="Index Existence",
                status=False,
                message=f"Missing indexes: {', '.join(missing_indexes)}",
                details={"missing_indexes": missing_indexes},
                severity="warning"  # Missing indexes affect performance, not functionality
            )
        
        return ValidationResult(
            check_name="Index Existence",
            status=True,
            message=f"All {len(required_indexes)} required indexes exist"
        )
    
    async def _validate_epic_to_feature_migration(self, session: AsyncSession) -> ValidationResult:
        """Validate Epic to Feature migration specifically."""
        checks = []
        
        # Check if features table exists and has data
        result = await session.execute(text("SELECT COUNT(*) FROM features"))
        feature_count = result.scalar()
        
        # Check if epics table exists and compare counts
        try:
            result = await session.execute(text("SELECT COUNT(*) FROM epics"))
            epic_count = result.scalar()
            
            if epic_count > 0 and feature_count == 0:
                return ValidationResult(
                    check_name="Epic to Feature Migration",
                    status=False,
                    message="Epic table has data but Features table is empty - migration incomplete"
                )
            
            if epic_count > 0 and feature_count != epic_count:
                return ValidationResult(
                    check_name="Epic to Feature Migration",
                    status=False,
                    message=f"Data count mismatch: {epic_count} epics vs {feature_count} features",
                    severity="warning"
                )
        
        except Exception:
            # Epics table might not exist, which is fine if migration completed
            pass
        
        # Check if stories have been migrated from epic_id to feature_id
        result = await session.execute(text("""
            SELECT COUNT(*) FROM stories 
            WHERE epic_id IS NOT NULL AND feature_id IS NULL
        """))
        unmigrated_stories = result.scalar()
        
        if unmigrated_stories > 0:
            return ValidationResult(
                check_name="Epic to Feature Migration",
                status=False,
                message=f"{unmigrated_stories} stories still reference epic_id instead of feature_id"
            )
        
        return ValidationResult(
            check_name="Epic to Feature Migration",
            status=True,
            message="Epic to Feature migration completed successfully"
        )
    
    async def _validate_analysis_tracking_fields(self, session: AsyncSession) -> ValidationResult:
        """Validate analysis tracking fields are properly populated."""
        # Check for stories with analyses but missing tracking fields
        result = await session.execute(text("""
            SELECT COUNT(*) FROM stories s
            WHERE EXISTS (SELECT 1 FROM analyses a WHERE a.story_id = s.id)
            AND (s.first_analysis_at IS NULL OR s.last_analysis_at IS NULL OR s.analysis_count = 0)
        """))
        
        missing_tracking = result.scalar()
        
        if missing_tracking > 0:
            return ValidationResult(
                check_name="Analysis Tracking Fields",
                status=False,
                message=f"{missing_tracking} stories have analyses but missing tracking fields",
                severity="warning"
            )
        
        return ValidationResult(
            check_name="Analysis Tracking Fields",
            status=True,
            message="All analysis tracking fields are properly populated"
        )
    
    async def _validate_reports_table_structure(self, session: AsyncSession) -> ValidationResult:
        """Validate reports table structure and constraints."""
        try:
            # Check table structure
            result = await session.execute(text("PRAGMA table_info(reports)"))
            columns = {row[1]: row[2] for row in result.fetchall()}
            
            required_columns = {
                "id": "INTEGER",
                "project_id": "INTEGER",
                "report_type": "VARCHAR(50)",
                "title": "VARCHAR(255)",
                "status": "VARCHAR(20)",
                "generated_at": "DATETIME"
            }
            
            missing_columns = []
            for col, col_type in required_columns.items():
                if col not in columns:
                    missing_columns.append(col)
            
            if missing_columns:
                return ValidationResult(
                    check_name="Reports Table Structure",
                    status=False,
                    message=f"Missing columns in reports table: {', '.join(missing_columns)}"
                )
            
            # Check for invalid data
            result = await session.execute(text("""
                SELECT COUNT(*) FROM reports 
                WHERE status NOT IN ('pending', 'generating', 'completed', 'failed', 'expired')
            """))
            
            invalid_status = result.scalar()
            
            if invalid_status > 0:
                return ValidationResult(
                    check_name="Reports Table Structure",
                    status=False,
                    message=f"{invalid_status} reports have invalid status values",
                    severity="warning"
                )
            
            return ValidationResult(
                check_name="Reports Table Structure",
                status=True,
                message="Reports table structure is valid"
            )
            
        except Exception as e:
            return ValidationResult(
                check_name="Reports Table Structure",
                status=False,
                message=f"Failed to validate reports table: {str(e)}"
            )
    
    async def _validate_data_completeness(self, session: AsyncSession) -> ValidationResult:
        """Validate data completeness and identify potential issues."""
        completeness_checks = []
        
        # Check for stories without content
        result = await session.execute(text("""
            SELECT COUNT(*) FROM stories 
            WHERE title IS NULL OR title = '' OR description IS NULL OR description = ''
        """))
        incomplete_stories = result.scalar()
        
        if incomplete_stories > 0:
            completeness_checks.append(f"{incomplete_stories} stories with missing title/description")
        
        # Check for analyses without scores
        result = await session.execute(text("""
            SELECT COUNT(*) FROM analyses 
            WHERE overall_score IS NULL
        """))
        incomplete_analyses = result.scalar()
        
        if incomplete_analyses > 0:
            completeness_checks.append(f"{incomplete_analyses} analyses without scores")
        
        # Check for clients without recent sync
        result = await session.execute(text("""
            SELECT COUNT(*) FROM clients 
            WHERE is_active = 1 AND (last_sync_at IS NULL OR last_sync_at < datetime('now', '-7 days'))
        """))
        stale_clients = result.scalar()
        
        if stale_clients > 0:
            completeness_checks.append(f"{stale_clients} active clients haven't synced in 7+ days")
        
        if completeness_checks:
            return ValidationResult(
                check_name="Data Completeness",
                status=True,  # These are warnings, not errors
                message=f"Data completeness issues found: {'; '.join(completeness_checks)}",
                severity="warning",
                details={"issues": completeness_checks}
            )
        
        return ValidationResult(
            check_name="Data Completeness",
            status=True,
            message="Data completeness validation passed"
        )
    
    async def _validate_constraint_integrity(self, session: AsyncSession) -> ValidationResult:
        """Validate database constraints and business rules."""
        constraint_violations = []
        
        # Check score ranges
        result = await session.execute(text("""
            SELECT COUNT(*) FROM analyses 
            WHERE overall_score IS NOT NULL AND (overall_score < 1 OR overall_score > 5)
        """))
        invalid_scores = result.scalar()
        
        if invalid_scores > 0:
            constraint_violations.append(f"{invalid_scores} analyses with invalid scores (not 1-5)")
        
        # Check report constraints
        result = await session.execute(text("""
            SELECT COUNT(*) FROM reports 
            WHERE analyzed_stories > total_stories
        """))
        invalid_reports = result.scalar()
        
        if invalid_reports > 0:
            constraint_violations.append(f"{invalid_reports} reports with analyzed_stories > total_stories")
        
        # Check date constraints
        result = await session.execute(text("""
            SELECT COUNT(*) FROM stories 
            WHERE first_analysis_at > last_analysis_at
        """))
        invalid_dates = result.scalar()
        
        if invalid_dates > 0:
            constraint_violations.append(f"{invalid_dates} stories with first_analysis_at > last_analysis_at")
        
        if constraint_violations:
            return ValidationResult(
                check_name="Constraint Integrity",
                status=False,
                message=f"Constraint violations found: {'; '.join(constraint_violations)}",
                details={"violations": constraint_violations}
            )
        
        return ValidationResult(
            check_name="Constraint Integrity",
            status=True,
            message="All constraint integrity checks passed"
        )
    
    async def _validate_migration_tracking(self, session: AsyncSession) -> ValidationResult:
        """Validate migration tracking table and applied migrations."""
        try:
            # Check if migration tracking table exists
            result = await session.execute(text("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='schema_migrations'
            """))
            
            if not result.fetchone():
                return ValidationResult(
                    check_name="Migration Tracking",
                    status=False,
                    message="Migration tracking table (schema_migrations) does not exist"
                )
            
            # Check applied migrations
            result = await session.execute(text("""
                SELECT version, name, applied_at FROM schema_migrations ORDER BY version
            """))
            migrations = result.fetchall()
            
            if not migrations:
                return ValidationResult(
                    check_name="Migration Tracking",
                    status=False,
                    message="No migrations recorded in tracking table"
                )
            
            # Validate migration sequence
            expected_migrations = ["001", "002", "003", "004", "005"]
            applied_versions = [m[0] for m in migrations]
            
            missing_migrations = [v for v in expected_migrations if v not in applied_versions]
            
            if missing_migrations:
                return ValidationResult(
                    check_name="Migration Tracking",
                    status=False,
                    message=f"Missing migrations: {', '.join(missing_migrations)}",
                    details={"missing": missing_migrations, "applied": applied_versions}
                )
            
            return ValidationResult(
                check_name="Migration Tracking",
                status=True,
                message=f"Migration tracking is valid ({len(migrations)} migrations applied)",
                details={"applied_migrations": [{"version": m[0], "name": m[1]} for m in migrations]}
            )
            
        except Exception as e:
            return ValidationResult(
                check_name="Migration Tracking",
                status=False,
                message=f"Failed to validate migration tracking: {str(e)}"
            )
    
    async def _validate_epic_feature_migration_specific(self) -> ValidationReport:
        """Specific validation for Epic to Feature migration."""
        logger.info("Running specific validation for Epic to Feature migration")
        
        results = []
        
        async with db_manager.get_session() as session:
            # Run Epic to Feature specific checks
            results.append(await self._validate_epic_to_feature_migration(session))
            results.append(await self._validate_analysis_tracking_fields(session))
            results.append(await self._validate_foreign_key_integrity(session))
            results.append(await self._validate_data_consistency(session))
        
        passed_checks = sum(1 for r in results if r.status)
        failed_checks = sum(1 for r in results if not r.status)
        warnings = sum(1 for r in results if r.severity == "warning")
        
        return ValidationReport(
            migration_version="003",
            validation_time=datetime.utcnow(),
            total_checks=len(results),
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            warnings=warnings,
            results=results
        )
    
    async def _validate_reports_migration_specific(self) -> ValidationReport:
        """Specific validation for Reports table migration."""
        logger.info("Running specific validation for Reports table migration")
        
        results = []
        
        async with db_manager.get_session() as session:
            # Run Reports specific checks
            results.append(await self._validate_reports_table_structure(session))
            results.append(await self._validate_index_existence(session))
            results.append(await self._validate_constraint_integrity(session))
        
        passed_checks = sum(1 for r in results if r.status)
        failed_checks = sum(1 for r in results if not r.status)
        warnings = sum(1 for r in results if r.severity == "warning")
        
        return ValidationReport(
            migration_version="004",
            validation_time=datetime.utcnow(),
            total_checks=len(results),
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            warnings=warnings,
            results=results
        )
    
    async def repair_data_inconsistencies(self) -> Dict[str, int]:
        """Attempt to repair common data inconsistencies."""
        logger.info("Starting data inconsistency repair")
        
        repairs = {
            "analysis_count_fixed": 0,
            "first_analysis_date_fixed": 0,
            "last_analysis_date_fixed": 0,
            "version_sequence_fixed": 0
        }
        
        async with db_manager.get_session() as session:
            # Fix analysis count
            result = await session.execute(text("""
                UPDATE stories 
                SET analysis_count = (
                    SELECT COUNT(*) FROM analyses WHERE story_id = stories.id
                )
                WHERE analysis_count != (
                    SELECT COUNT(*) FROM analyses WHERE story_id = stories.id
                )
            """))
            repairs["analysis_count_fixed"] = result.rowcount
            
            # Fix first analysis date
            result = await session.execute(text("""
                UPDATE stories 
                SET first_analysis_at = (
                    SELECT MIN(created_at) FROM analyses WHERE story_id = stories.id
                )
                WHERE EXISTS (SELECT 1 FROM analyses WHERE story_id = stories.id)
                AND (first_analysis_at IS NULL OR first_analysis_at != (
                    SELECT MIN(created_at) FROM analyses WHERE story_id = stories.id
                ))
            """))
            repairs["first_analysis_date_fixed"] = result.rowcount
            
            # Fix last analysis date
            result = await session.execute(text("""
                UPDATE stories 
                SET last_analysis_at = (
                    SELECT MAX(created_at) FROM analyses WHERE story_id = stories.id
                )
                WHERE EXISTS (SELECT 1 FROM analyses WHERE story_id = stories.id)
                AND (last_analysis_at IS NULL OR last_analysis_at != (
                    SELECT MAX(created_at) FROM analyses WHERE story_id = stories.id
                ))
            """))
            repairs["last_analysis_date_fixed"] = result.rowcount
            
            await session.commit()
        
        logger.info(f"Data repair completed: {repairs}")
        return repairs


# Global validator instance
migration_validator = MigrationValidator()


async def validate_migrations(migration_version: Optional[str] = None) -> ValidationReport:
    """Validate database migrations - can be called after migrations."""
    if migration_version:
        return await migration_validator.validate_specific_migration(migration_version)
    else:
        return await migration_validator.validate_all()


async def repair_migration_issues() -> Dict[str, int]:
    """Repair common migration issues."""
    return await migration_validator.repair_data_inconsistencies()