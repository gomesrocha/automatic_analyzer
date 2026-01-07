#!/usr/bin/env python3
"""
Database migration script for ADO Sync Analyzer V2.

This script provides command-line interface for database migrations including:
- Running all pending migrations
- Rolling back specific migrations
- Rolling back to a specific version
- Listing migration status

Usage:
    python scripts/migrate.py migrate          # Run all pending migrations
    python scripts/migrate.py rollback 003    # Rollback specific migration
    python scripts/migrate.py rollback-to 002 # Rollback to specific version
    python scripts/migrate.py status          # Show migration status
    python scripts/migrate.py validate        # Validate database integrity
"""

import asyncio
import sys
from pathlib import Path
from typing import List

# Add app to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.infrastructure.persistence.database import db_manager
from app.infrastructure.persistence.migrations import migration_manager
from app.infrastructure.persistence.data_migration_service import get_data_migration_service
from app.infrastructure.persistence.migration_validator import migration_validator
from app.settings.config import settings
from sqlalchemy import text
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def run_migrations():
    """Run all pending migrations."""
    logger.info("Running database migrations...")
    try:
        # Run schema migrations first
        await migration_manager.run_migrations()
        logger.info("✅ Schema migrations completed successfully")
        
        # Run data migrations
        logger.info("Running data migrations...")
        data_service = get_data_migration_service()
        data_results = await data_service.run_all_data_migrations()
        
        # Check if data migrations were successful
        failed_data_migrations = [r for r in data_results if not r.success]
        if failed_data_migrations:
            logger.warning(f"⚠️  {len(failed_data_migrations)} data migrations had issues")
            for result in failed_data_migrations:
                logger.warning(f"  - {result.operation}: {len(result.errors)} errors")
        else:
            logger.info("✅ Data migrations completed successfully")
        
        logger.info("✅ All migrations completed successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}")
        return False


async def rollback_migration(version: str):
    """Rollback a specific migration."""
    logger.warning(f"Rolling back migration version {version}...")
    try:
        await migration_manager.rollback_migration(version)
        logger.warning("✅ Migration rollback completed successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Migration rollback failed: {e}")
        return False


async def rollback_to_version(version: str):
    """Rollback to a specific version."""
    logger.warning(f"Rolling back to version {version}...")
    try:
        await migration_manager.rollback_to_version(version)
        logger.warning("✅ Rollback to version completed successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Rollback to version failed: {e}")
        return False


async def show_migration_status():
    """Show current migration status."""
    logger.info("Checking migration status...")
    
    try:
        async with db_manager.get_session() as session:
            # Get applied migrations
            try:
                result = await session.execute(text("SELECT version, name, applied_at FROM schema_migrations ORDER BY version"))
                applied_migrations = result.fetchall()
            except Exception:
                logger.warning("Migration tracking table doesn't exist")
                applied_migrations = []
            
            # Show status
            print("\\n" + "="*60)
            print("DATABASE MIGRATION STATUS")
            print("="*60)
            print(f"Database URL: {settings.database_url.split('://')[0]}://***")
            print(f"Environment: {settings.environment}")
            print()
            
            print("Available Migrations:")
            print("-" * 40)
            
            applied_versions = {row[0] for row in applied_migrations}
            
            for migration in migration_manager.migrations:
                status = "✅ APPLIED" if migration.version in applied_versions else "⏳ PENDING"
                print(f"  {migration.version}: {migration.name} - {status}")
            
            print()
            print("Applied Migrations History:")
            print("-" * 40)
            
            if applied_migrations:
                for version, name, applied_at in applied_migrations:
                    print(f"  {version}: {name} - Applied at {applied_at}")
            else:
                print("  No migrations applied yet")
            
            print("\\n" + "="*60)
            
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to check migration status: {e}")
        return False


async def validate_database_integrity():
    """Validate database integrity after migrations using comprehensive validator."""
    logger.info("Validating database integrity...")
    
    try:
        report = await migration_validator.validate_all()
        
        print("\\n" + "="*60)
        print("COMPREHENSIVE MIGRATION VALIDATION")
        print("="*60)
        
        # Summary
        print(f"\\nValidation Summary:")
        print(f"  Total checks: {report.total_checks}")
        print(f"  Passed: {report.passed_checks}")
        print(f"  Failed: {report.failed_checks}")
        print(f"  Success rate: {report.success_rate:.1f}%")
        
        # Show validation details
        print(f"\\nValidation Details:")
        for result in report.results:
            status_icon = "✅" if result.status else ("❌" if result.severity == "error" else "⚠️")
            print(f"  {status_icon} {result.check_name}: {result.message}")
            
            if result.details and not result.status:
                print(f"      Details: {result.details}")
        
        # Show failed checks
        failed_results = [r for r in report.results if not r.status]
        if failed_results:
            print(f"\\nFailed Checks:")
            for result in failed_results:
                severity_icon = "❌" if result.severity == "error" else "⚠️"
                print(f"  {severity_icon} {result.check_name}: {result.message}")
                if result.details:
                    print(f"      Details: {result.details}")
        else:
            print("\\n✅ All validation checks passed!")
        
        print("\\n" + "="*60)
        
        # Overall result
        if report.has_critical_issues:
            print("🔴 CRITICAL ISSUES FOUND - System may not function properly")
            return False
        elif report.has_errors:
            print("❌ ERRORS FOUND - Some functionality may be impacted")
            return False
        elif report.has_warnings:
            print("⚠️  WARNINGS FOUND - System functional but improvements recommended")
            return True
        else:
            print("✅ ALL VALIDATIONS PASSED - System is healthy")
            return True
            
    except Exception as e:
        logger.error(f"❌ Migration validation failed: {e}")
        print(f"\\n❌ Validation failed with error: {e}")
        return False


async def run_data_migrations():
    """Run only data migrations."""
    logger.info("Running data migrations...")
    try:
        data_service = get_data_migration_service()
        results = await data_service.run_all_data_migrations()
        
        # Check results
        failed_migrations = [r for r in results if not r.success]
        if failed_migrations:
            logger.error(f"❌ {len(failed_migrations)} data migrations failed")
            for result in failed_migrations:
                logger.error(f"  - {result.operation}: {len(result.errors)} errors")
            return False
        else:
            logger.info("✅ All data migrations completed successfully")
            return True
            
    except Exception as e:
        logger.error(f"❌ Data migration failed: {e}")
        return False


async def get_data_migration_status():
    """Get data migration status and statistics."""
    logger.info("Getting data migration status...")
    try:
        data_service = get_data_migration_service()
        status = await data_service.get_migration_status()
        
        print("\\n" + "="*60)
        print("DATA MIGRATION STATUS")
        print("="*60)
        
        # Basic statistics
        stats = status.get("basic_stats", {})
        print("\\nDatabase Statistics:")
        print("-" * 30)
        print(f"  Total stories: {stats.get('total_stories', 0)}")
        print(f"  Stories with analysis: {stats.get('stories_with_analysis', 0)}")
        print(f"  Total analyses: {stats.get('total_analyses', 0)}")
        print(f"  Analyses with versions: {stats.get('analyses_with_versions', 0)}")
        print(f"  Analyses with model version: {stats.get('analyses_with_model_version', 0)}")
        print(f"  Total features: {stats.get('total_features', 0)}")
        print(f"  Total reports: {stats.get('total_reports', 0)}")
        
        # Version distribution
        version_dist = status.get("version_distribution", {})
        if version_dist:
            print("\\nAnalysis Version Distribution:")
            print("-" * 30)
            for version, count in sorted(version_dist.items()):
                print(f"  Version {version}: {count} analyses")
        
        # Model version distribution
        model_dist = status.get("model_version_distribution", {})
        if model_dist:
            print("\\nModel Version Distribution:")
            print("-" * 30)
            for model_version, count in list(model_dist.items())[:5]:  # Top 5
                print(f"  {model_version}: {count} analyses")
            if len(model_dist) > 5:
                print(f"  ... and {len(model_dist) - 5} more model versions")
        
        # Migration results
        migration_results = status.get("migration_results", [])
        if migration_results:
            print("\\nLast Migration Results:")
            print("-" * 30)
            for result in migration_results:
                status_icon = "✅" if result.get("success") else "❌"
                operation = result.get("operation", "unknown")
                processed = result.get("records_processed", 0)
                updated = result.get("records_updated", 0)
                duration = result.get("duration_seconds", 0)
                
                print(f"  {status_icon} {operation}: {updated}/{processed} records in {duration:.2f}s")
                
                errors = result.get("errors", [])
                if errors:
                    for error in errors[:2]:  # Show first 2 errors
                        print(f"    Error: {error}")
                    if len(errors) > 2:
                        print(f"    ... and {len(errors) - 2} more errors")
        
        print("\\n" + "="*60)
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to get data migration status: {e}")
        return False


async def validate_migration_comprehensive():
    """Run comprehensive migration validation."""
    logger.info("Running comprehensive migration validation...")
    try:
        report = await migration_validator.validate_all()
        
        print("\\n" + "="*60)
        print("COMPREHENSIVE MIGRATION VALIDATION REPORT")
        print("="*60)
        print(f"Generated: {report.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        # Executive Summary
        print(f"\\n📊 EXECUTIVE SUMMARY")
        print(f"  Overall Health: {'🔴 CRITICAL' if report.has_critical_issues else '❌ ERRORS' if report.has_errors else '⚠️ WARNINGS' if report.has_warnings else '✅ HEALTHY'}")
        print(f"  Success Rate: {report.success_rate:.1f}% ({report.passed_checks}/{report.total_checks} checks passed)")
        print(f"  Issues Found: {len(report.issues)} total")
        
        # Validation Results Overview
        print(f"\\n📈 VALIDATION RESULTS")
        print(f"  Checks Passed: {report.passed_checks}/{report.total_checks}")
        print(f"  Success Rate: {report.success_rate:.1f}%")
        print(f"  Warnings: {report.warnings}")
        print(f"  Critical Issues: {'Yes' if report.has_critical_errors else 'No'}")
        
        # Show individual results
        print(f"\\n🔍 DETAILED RESULTS")
        for result in report.results:
            status_icon = "✅" if result.status else ("❌" if result.severity == "error" else "⚠️")
            print(f"  {status_icon} {result.check_name}: {result.message}")
            
            if result.details and not result.status:
                # Show key details
                for key, value in result.details.items():
                    if isinstance(value, (int, str)) and key != 'error':
                        print(f"      {key}: {value}")
                    elif isinstance(value, list) and len(value) <= 3:
                        print(f"      {key}: {value}")
        
        # Show failed checks in detail
        failed_results = [r for r in report.results if not r.status]
        if failed_results:
            print(f"\\n🔍 FAILED CHECKS DETAILS")
            
            for i, result in enumerate(failed_results, 1):
                severity_icon = "❌" if result.severity == "error" else "⚠️"
                print(f"\\n  {i}. {severity_icon} {result.check_name}")
                print(f"     Message: {result.message}")
                
                if result.details:
                    print(f"     Details:")
                    for key, value in result.details.items():
                        if isinstance(value, (int, str)):
                            print(f"       - {key}: {value}")
                        elif isinstance(value, list) and len(value) <= 5:
                            print(f"       - {key}: {value}")
        else:
            print(f"\\n✅ NO ISSUES FOUND - All validation checks passed!")
        
        # Recommendations
        print(f"\\n💡 RECOMMENDATIONS")
        if report.has_critical_issues:
            print("  🔴 IMMEDIATE ACTION REQUIRED:")
            print("    - Address critical issues before using the system")
            print("    - Consider restoring from backup if data integrity is compromised")
        elif report.has_errors:
            print("  ❌ ACTION RECOMMENDED:")
            print("    - Fix errors to ensure full system functionality")
            print("    - Monitor system behavior closely")
        elif report.has_warnings:
            print("  ⚠️ IMPROVEMENTS SUGGESTED:")
            print("    - Address warnings to optimize system performance")
            print("    - Schedule maintenance window for fixes")
        else:
            print("  ✅ SYSTEM HEALTHY:")
            print("    - No immediate action required")
            print("    - Continue regular monitoring")
        
        print("\\n" + "="*60)
        
        # Return success based on severity
        return not (report.has_critical_issues or report.has_errors)
        
    except Exception as e:
        logger.error(f"❌ Comprehensive validation failed: {e}")
        print(f"\\n❌ Validation failed with error: {e}")
        return False


async def create_backup():
    """Create a backup of the current database."""
    if not settings.database_url.startswith("sqlite"):
        logger.warning("Backup only supported for SQLite databases")
        return False
    
    try:
        from shutil import copy2
        from datetime import datetime
        
        # Extract database path
        db_path = settings.database_url.replace("sqlite:///", "").replace("sqlite://", "")
        db_file = Path(db_path)
        
        if not db_file.exists():
            logger.warning(f"Database file not found: {db_file}")
            return False
        
        # Create backup
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = db_file.parent / f"{db_file.stem}_backup_{timestamp}.db"
        
        copy2(db_file, backup_path)
        logger.info(f"✅ Database backup created: {backup_path}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Backup failed: {e}")
        return False


def print_usage():
    """Print usage information."""
    print("""
ADO Sync Analyzer V2 - Database Migration Tool

Usage:
    python scripts/migrate.py <command> [arguments]

Commands:
    migrate              Run all pending migrations (schema + data)
    migrate-data         Run only data migrations
    rollback <version>   Rollback specific migration version
    rollback-to <version> Rollback to specific version (inclusive)
    status               Show migration status
    data-status          Show data migration status and statistics
    validate             Validate database integrity (basic)
    validate-full        Run comprehensive migration validation
    backup               Create database backup (SQLite only)
    help                 Show this help message

Examples:
    python scripts/migrate.py migrate
    python scripts/migrate.py migrate-data
    python scripts/migrate.py rollback 003
    python scripts/migrate.py rollback-to 002
    python scripts/migrate.py status
    python scripts/migrate.py data-status
    python scripts/migrate.py validate
    python scripts/migrate.py validate-full
    python scripts/migrate.py backup

Migration Versions:
    001 - Create initial tables
    002 - Add performance indexes
    003 - Migrate Epic to Feature and add evolution tracking
    004 - Create reports table
    005 - Add reports table indexes

Data Migrations:
    - Analysis version numbering
    - Story analysis tracking fields
    - Model version updates
    - Data cleanup and validation

Validation Features:
    - Table structure verification
    - Referential integrity checks
    - Data consistency validation
    - Migration tracking verification
    - Evolution data validation
    - Report system validation
    - Index and constraint checks
    - Data completeness analysis
""")


async def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    # Initialize database connection
    try:
        await db_manager.initialize()
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        sys.exit(1)
    
    try:
        if command == "migrate":
            success = await run_migrations()
            
        elif command == "migrate-data":
            success = await run_data_migrations()
            
        elif command == "data-status":
            success = await get_data_migration_status()
            
        elif command == "rollback":
            if len(sys.argv) < 3:
                logger.error("Please specify migration version to rollback")
                sys.exit(1)
            version = sys.argv[2]
            success = await rollback_migration(version)
            
        elif command == "rollback-to":
            if len(sys.argv) < 3:
                logger.error("Please specify target version")
                sys.exit(1)
            version = sys.argv[2]
            success = await rollback_to_version(version)
            
        elif command == "status":
            success = await show_migration_status()
            
        elif command == "validate":
            success = await validate_database_integrity()
            
        elif command == "validate-full":
            success = await validate_migration_comprehensive()
            
        elif command == "backup":
            success = await create_backup()
            
        elif command in ["help", "--help", "-h"]:
            print_usage()
            success = True
            
        else:
            logger.error(f"Unknown command: {command}")
            print_usage()
            success = False
        
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)
    finally:
        await db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())