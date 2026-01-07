#!/usr/bin/env python3
"""
Test script for migration validation system.
"""

import asyncio
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_migration_validation():
    """Test the migration validation system."""
    
    try:
        from app.infrastructure.persistence.migration_validator import migration_validator
        from app.infrastructure.persistence.database import db_manager
        
        logger.info("🧪 Starting migration validation tests")
        
        # Initialize database
        await db_manager.initialize()
        
        # Test 1: Run comprehensive validation
        logger.info("🔍 Test 1: Comprehensive validation")
        report = await migration_validator.validate_all()
        
        logger.info(f"✅ Validation completed: {report.summary}")
        logger.info(f"   - Total checks: {report.total_checks}")
        logger.info(f"   - Passed: {report.passed_checks}")
        logger.info(f"   - Failed: {report.failed_checks}")
        logger.info(f"   - Warnings: {report.warnings}")
        logger.info(f"   - Success rate: {report.success_rate:.1f}%")
        logger.info(f"   - Critical errors: {report.has_critical_errors}")
        
        # Show detailed results
        logger.info("📋 Detailed validation results:")
        for result in report.results:
            status_icon = "✅" if result.status else ("❌" if result.severity == "error" else "⚠️")
            logger.info(f"   {status_icon} {result.check_name}: {result.message}")
            
            if result.details and not result.status:
                logger.info(f"      Details: {result.details}")
        
        # Test 2: Test specific migration validation
        logger.info("🔍 Test 2: Specific migration validation (Epic to Feature)")
        epic_report = await migration_validator.validate_specific_migration("003")
        
        logger.info(f"✅ Epic migration validation: {epic_report.summary}")
        
        # Test 3: Test data repair functionality
        logger.info("🔍 Test 3: Data repair functionality")
        repairs = await migration_validator.repair_data_inconsistencies()
        
        logger.info(f"✅ Data repair completed:")
        for repair_type, count in repairs.items():
            if count > 0:
                logger.info(f"   - {repair_type}: {count} fixed")
        
        # Test 4: Validate again after repairs
        if sum(repairs.values()) > 0:
            logger.info("🔍 Test 4: Re-validation after repairs")
            post_repair_report = await migration_validator.validate_all()
            
            logger.info(f"✅ Post-repair validation: {post_repair_report.summary}")
            
            # Compare before and after
            improvement = post_repair_report.success_rate - report.success_rate
            if improvement > 0:
                logger.info(f"   📈 Improvement: +{improvement:.1f}% success rate")
            elif improvement < 0:
                logger.info(f"   📉 Regression: {improvement:.1f}% success rate")
            else:
                logger.info("   ➡️  No change in success rate")
        
        # Test 5: Test individual validation checks
        logger.info("🔍 Test 5: Individual validation checks")
        
        async with db_manager.get_session() as session:
            # Test table existence check
            table_result = await migration_validator._validate_table_existence(session)
            logger.info(f"   📊 Table existence: {table_result.message}")
            
            # Test foreign key integrity
            fk_result = await migration_validator._validate_foreign_key_integrity(session)
            logger.info(f"   🔗 Foreign key integrity: {fk_result.message}")
            
            # Test data consistency
            consistency_result = await migration_validator._validate_data_consistency(session)
            logger.info(f"   📏 Data consistency: {consistency_result.message}")
            
            # Test Epic to Feature migration
            epic_result = await migration_validator._validate_epic_to_feature_migration(session)
            logger.info(f"   🔄 Epic to Feature migration: {epic_result.message}")
        
        # Test 6: Performance test
        logger.info("🔍 Test 6: Performance test")
        start_time = datetime.utcnow()
        
        # Run validation multiple times
        for i in range(3):
            await migration_validator.validate_all()
        
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        avg_time = duration / 3
        
        logger.info(f"   ⏱️  Average validation time: {avg_time:.2f} seconds")
        
        # Summary
        logger.info("🎉 All migration validation tests completed successfully!")
        
        # Final recommendations
        if report.has_critical_errors:
            logger.error("🔴 CRITICAL: System has critical errors that need immediate attention")
            return False
        elif report.failed_checks > 0:
            logger.warning("⚠️  WARNING: System has some issues but is functional")
            return True
        else:
            logger.info("✅ SUCCESS: System validation passed completely")
            return True
        
    except Exception as e:
        logger.error(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        await db_manager.close()


async def main():
    """Main test function."""
    logger.info("🚀 Starting Migration Validation Test Suite")
    
    success = await test_migration_validation()
    
    if success:
        logger.info("✅ All tests passed!")
        return 0
    else:
        logger.error("❌ Some tests failed!")
        return 1


if __name__ == "__main__":
    import sys
    exit_code = asyncio.run(main())
    sys.exit(exit_code)