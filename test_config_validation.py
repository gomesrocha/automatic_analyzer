#!/usr/bin/env python3

"""
Test script for Configuration Validation.
"""

import asyncio
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add app to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from app.infrastructure.validation import (
    ConfigValidator,
    ValidationLevel,
    ValidationResult,
    get_config_validator,
    validate_startup_configuration
)


async def test_config_validation():
    """Test configuration validation functionality."""
    print("Testing Configuration Validation...")
    print("=" * 60)
    
    # Test 1: ConfigValidator Initialization
    print("🔍 Test 1: ConfigValidator Initialization")
    
    try:
        validator = ConfigValidator()
        
        assert hasattr(validator, 'results')
        assert hasattr(validator, 'validate_all')
        assert hasattr(validator, 'get_summary')
        assert isinstance(validator.results, list)
        assert len(validator.results) == 0  # Should start empty
        
        print("✅ ConfigValidator initialized correctly")
        print("   - Has required attributes")
        print("   - Results list is empty initially")
        
    except Exception as e:
        print(f"❌ ConfigValidator initialization failed: {e}")
        return False
    
    # Test 2: ValidationResult Structure
    print("\\n🔍 Test 2: ValidationResult Structure")
    
    try:
        result = ValidationResult(
            component="test",
            check="test_check",
            level=ValidationLevel.INFO,
            status=True,
            message="Test message",
            details={"key": "value"}
        )
        
        assert result.component == "test"
        assert result.check == "test_check"
        assert result.level == ValidationLevel.INFO
        assert result.status == True
        assert result.message == "Test message"
        assert result.details == {"key": "value"}
        
        print("✅ ValidationResult structure correct")
        print(f"   - Component: {result.component}")
        print(f"   - Level: {result.level.value}")
        print(f"   - Status: {result.status}")
        
    except Exception as e:
        print(f"❌ ValidationResult structure test failed: {e}")
        return False
    
    # Test 3: ValidationLevel Enum
    print("\\n🔍 Test 3: ValidationLevel Enum")
    
    try:
        levels = [ValidationLevel.INFO, ValidationLevel.WARNING, ValidationLevel.ERROR, ValidationLevel.CRITICAL]
        level_values = [level.value for level in levels]
        
        expected_values = ["info", "warning", "error", "critical"]
        assert level_values == expected_values
        
        print("✅ ValidationLevel enum correct")
        print(f"   - Levels: {level_values}")
        
    except Exception as e:
        print(f"❌ ValidationLevel enum test failed: {e}")
        return False
    
    # Test 4: Global Validator Instance
    print("\\n🔍 Test 4: Global Validator Instance")
    
    try:
        validator1 = get_config_validator()
        validator2 = get_config_validator()
        
        # Should be the same instance (singleton behavior)
        assert validator1 is validator2
        assert isinstance(validator1, ConfigValidator)
        
        print("✅ Global validator instance working")
        print("   - Singleton behavior confirmed")
        print("   - Returns ConfigValidator instance")
        
    except Exception as e:
        print(f"❌ Global validator instance test failed: {e}")
        return False
    
    # Test 5: Validation Methods
    print("\\n🔍 Test 5: Validation Methods")
    
    try:
        validator = ConfigValidator()
        
        # Check if all validation methods exist
        validation_methods = [
            '_validate_directories',
            '_validate_llm_configuration',
            '_validate_database_configuration',
            '_validate_report_templates',
            '_validate_system_resources',
            '_validate_dependencies',
            '_validate_security_settings',
            '_validate_feature_compatibility'
        ]
        
        for method_name in validation_methods:
            assert hasattr(validator, method_name)
            method = getattr(validator, method_name)
            assert callable(method)
        
        print("✅ All validation methods present")
        print(f"   - Found {len(validation_methods)} validation methods")
        
    except Exception as e:
        print(f"❌ Validation methods test failed: {e}")
        return False
    
    # Test 6: Summary Generation
    print("\\n🔍 Test 6: Summary Generation")
    
    try:
        validator = ConfigValidator()
        
        # Add some mock results
        validator.results = [
            ValidationResult("test", "check1", ValidationLevel.INFO, True, "OK"),
            ValidationResult("test", "check2", ValidationLevel.WARNING, False, "Warning"),
            ValidationResult("test", "check3", ValidationLevel.ERROR, False, "Error"),
            ValidationResult("test", "check4", ValidationLevel.CRITICAL, False, "Critical")
        ]
        
        summary = validator.get_summary()
        
        # Check summary structure
        expected_keys = {
            'total_checks', 'passed', 'failed', 'success_rate',
            'level_counts', 'component_counts', 'has_critical_issues',
            'has_errors', 'has_warnings'
        }
        
        assert set(summary.keys()) == expected_keys
        assert summary['total_checks'] == 4
        assert summary['passed'] == 1
        assert summary['failed'] == 3
        assert summary['success_rate'] == 25.0
        assert summary['has_critical_issues'] == True
        assert summary['has_errors'] == True
        assert summary['has_warnings'] == True
        
        print("✅ Summary generation working correctly")
        print(f"   - Total checks: {summary['total_checks']}")
        print(f"   - Success rate: {summary['success_rate']}%")
        print(f"   - Has critical issues: {summary['has_critical_issues']}")
        
    except Exception as e:
        print(f"❌ Summary generation test failed: {e}")
        return False
    
    # Test 7: Startup Validation Function
    print("\\n🔍 Test 7: Startup Validation Function")
    
    try:
        # Mock the validator to avoid actual system checks
        with patch('app.infrastructure.validation.config_validator.get_config_validator') as mock_get_validator:
            mock_validator = MagicMock()
            mock_validator.validate_all.return_value = [
                ValidationResult("test", "check1", ValidationLevel.INFO, True, "OK"),
                ValidationResult("test", "check2", ValidationLevel.WARNING, False, "Warning")
            ]
            mock_get_validator.return_value = mock_validator
            
            # Should return True (no critical issues)
            result = validate_startup_configuration()
            assert result == True
            
            print("✅ Startup validation (no critical issues) working")
            
            # Test with critical issues
            mock_validator.validate_all.return_value = [
                ValidationResult("test", "check1", ValidationLevel.CRITICAL, False, "Critical error")
            ]
            
            result = validate_startup_configuration()
            assert result == False
            
            print("✅ Startup validation (with critical issues) working")
        
    except Exception as e:
        print(f"❌ Startup validation function test failed: {e}")
        return False
    
    # Test 8: Result Addition Method
    print("\\n🔍 Test 8: Result Addition Method")
    
    try:
        validator = ConfigValidator()
        
        # Test _add_result method
        validator._add_result(
            component="test_component",
            check="test_check",
            level=ValidationLevel.INFO,
            status=True,
            message="Test message",
            details={"test": "data"}
        )
        
        assert len(validator.results) == 1
        result = validator.results[0]
        
        assert result.component == "test_component"
        assert result.check == "test_check"
        assert result.level == ValidationLevel.INFO
        assert result.status == True
        assert result.message == "Test message"
        assert result.details == {"test": "data"}
        
        print("✅ Result addition method working")
        print(f"   - Added result: {result.component}.{result.check}")
        print(f"   - Status: {result.status}")
        
    except Exception as e:
        print(f"❌ Result addition method test failed: {e}")
        return False
    
    # Test 9: Component Grouping
    print("\\n🔍 Test 9: Component Grouping")
    
    try:
        validator = ConfigValidator()
        
        # Add results for different components
        validator.results = [
            ValidationResult("directories", "check1", ValidationLevel.INFO, True, "OK"),
            ValidationResult("directories", "check2", ValidationLevel.WARNING, False, "Warning"),
            ValidationResult("llm", "check1", ValidationLevel.INFO, True, "OK"),
            ValidationResult("database", "check1", ValidationLevel.ERROR, False, "Error")
        ]
        
        summary = validator.get_summary()
        component_counts = summary['component_counts']
        
        assert 'directories' in component_counts
        assert 'llm' in component_counts
        assert 'database' in component_counts
        
        assert component_counts['directories']['passed'] == 1
        assert component_counts['directories']['failed'] == 1
        assert component_counts['llm']['passed'] == 1
        assert component_counts['llm']['failed'] == 0
        assert component_counts['database']['passed'] == 0
        assert component_counts['database']['failed'] == 1
        
        print("✅ Component grouping working correctly")
        print(f"   - Components found: {list(component_counts.keys())}")
        print(f"   - Directories: {component_counts['directories']}")
        
    except Exception as e:
        print(f"❌ Component grouping test failed: {e}")
        return False
    
    # Test 10: Integration Test
    print("\\n🔍 Test 10: Integration Test")
    
    try:
        # Test the full validation flow with mocked dependencies
        with patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk, \
             patch('psutil.cpu_count') as mock_cpu, \
             patch('pathlib.Path.exists') as mock_exists, \
             patch('pathlib.Path.mkdir') as mock_mkdir:
            
            # Mock system resources
            mock_memory.return_value = MagicMock(available=8*1024**3, total=16*1024**3)  # 8GB available, 16GB total
            mock_disk.return_value = MagicMock(free=100*1024**3, total=500*1024**3)  # 100GB free
            mock_cpu.return_value = 8  # 8 CPU cores
            
            # Mock directory existence
            mock_exists.return_value = True
            
            validator = ConfigValidator()
            
            # Run a subset of validations to test integration
            validator._validate_system_resources()
            
            # Should have some results
            assert len(validator.results) > 0
            
            # Check that we have resource-related results
            resource_results = [r for r in validator.results if r.component == "resources"]
            assert len(resource_results) > 0
            
            print("✅ Integration test passed")
            print(f"   - Generated {len(validator.results)} validation results")
            print(f"   - Resource checks: {len(resource_results)}")
        
    except Exception as e:
        print(f"❌ Integration test failed: {e}")
        return False
    
    print("\\n" + "=" * 60)
    print("✅ Configuration Validation tests completed successfully!")
    
    return True


if __name__ == "__main__":
    success = asyncio.run(test_config_validation())
    sys.exit(0 if success else 1)