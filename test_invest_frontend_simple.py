#!/usr/bin/env python3
"""
Simple test script to validate INVEST frontend integration.

This script tests the frontend templates and basic structure without
requiring full application dependencies.
"""

import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_template_invest_integration():
    """Test INVEST integration in templates."""
    logger.info("🧪 Testing INVEST template integration")
    
    template_tests = {
        "app/web/templates/analysis_results.html": [
            "invest_total_score",
            "INVEST Score", 
            "Independent",
            "Negotiable",
            "Valuable", 
            "Estimable",
            "Small",
            "Testable",
            "penalty_reason",
            "has_acceptance_criteria"
        ],
        "app/web/templates/analysis.html": [
            "INVEST Criteria",
            "Independent",
            "Negotiable", 
            "Valuable",
            "Estimable",
            "Small",
            "Testable",
            "badge bg-info",
            "badge bg-success"
        ],
        "app/web/templates/stories.html": [
            "reanalyzeWithInvest",
            "invest_total_score",
            "INVEST Criteria Analysis",
            "Independent",
            "Negotiable",
            "Valuable",
            "Estimable", 
            "Small",
            "Testable"
        ],
        "app/web/templates/dashboard.html": [
            "runInvestAnalysis",
            "migrateToInvest",
            "INVEST Criteria Analysis",
            "Upgrade Legacy Analyses"
        ]
    }
    
    results = {}
    
    for template_file, expected_content in template_tests.items():
        template_path = Path(template_file)
        
        if not template_path.exists():
            logger.error(f"❌ {template_file}: Template file not found")
            results[template_file] = {"status": "missing", "found": 0, "expected": len(expected_content)}
            continue
        
        content = template_path.read_text()
        found_content = []
        
        for expected in expected_content:
            if expected in content:
                found_content.append(expected)
        
        coverage = len(found_content) / len(expected_content) * 100
        
        if coverage >= 80:
            logger.info(f"✅ {template_file}: INVEST integration found ({coverage:.1f}% coverage)")
            results[template_file] = {"status": "good", "found": len(found_content), "expected": len(expected_content)}
        elif coverage >= 50:
            logger.warning(f"⚠️  {template_file}: Partial INVEST integration ({coverage:.1f}% coverage)")
            results[template_file] = {"status": "partial", "found": len(found_content), "expected": len(expected_content)}
        else:
            logger.error(f"❌ {template_file}: Poor INVEST integration ({coverage:.1f}% coverage)")
            results[template_file] = {"status": "poor", "found": len(found_content), "expected": len(expected_content)}
        
        # Log missing content for debugging
        missing_content = [item for item in expected_content if item not in found_content]
        if missing_content:
            logger.debug(f"   Missing: {missing_content}")
    
    return results


def test_api_endpoint_structure():
    """Test API endpoint structure for INVEST compatibility."""
    logger.info("🔌 Testing API endpoint structure")
    
    api_files = [
        "app/api/simple_endpoints.py",
        "app/api/sync_endpoints.py", 
        "app/api/health.py"
    ]
    
    invest_indicators = [
        "invest_total_score",
        "independent_score",
        "negotiable_score", 
        "valuable_score",
        "estimable_score",
        "small_score",
        "testable_score",
        "has_acceptance_criteria"
    ]
    
    results = {}
    
    for api_file in api_files:
        api_path = Path(api_file)
        
        if not api_path.exists():
            logger.error(f"❌ {api_file}: API file not found")
            results[api_file] = {"status": "missing", "found": 0}
            continue
        
        content = api_path.read_text()
        found_indicators = [indicator for indicator in invest_indicators if indicator in content]
        
        coverage = len(found_indicators) / len(invest_indicators) * 100
        
        if coverage >= 60:
            logger.info(f"✅ {api_file}: INVEST support found ({coverage:.1f}% coverage)")
            results[api_file] = {"status": "good", "found": len(found_indicators)}
        elif coverage >= 30:
            logger.warning(f"⚠️  {api_file}: Partial INVEST support ({coverage:.1f}% coverage)")
            results[api_file] = {"status": "partial", "found": len(found_indicators)}
        else:
            logger.error(f"❌ {api_file}: Poor INVEST support ({coverage:.1f}% coverage)")
            results[api_file] = {"status": "poor", "found": len(found_indicators)}
    
    return results


def test_health_check_endpoints():
    """Test health check endpoint structure."""
    logger.info("🏥 Testing health check endpoints")
    
    health_file = Path("app/api/health.py")
    
    if not health_file.exists():
        logger.error("❌ Health check file not found")
        return {"status": "missing"}
    
    content = health_file.read_text()
    
    expected_endpoints = [
        "/invest",
        "/sync", 
        "/health/detailed",
        "invest_health_check",
        "sync_health_check"
    ]
    
    found_endpoints = [endpoint for endpoint in expected_endpoints if endpoint in content]
    coverage = len(found_endpoints) / len(expected_endpoints) * 100
    
    if coverage >= 80:
        logger.info(f"✅ Health endpoints: INVEST support found ({coverage:.1f}% coverage)")
        return {"status": "good", "found": len(found_endpoints), "expected": len(expected_endpoints)}
    elif coverage >= 50:
        logger.warning(f"⚠️  Health endpoints: Partial INVEST support ({coverage:.1f}% coverage)")
        return {"status": "partial", "found": len(found_endpoints), "expected": len(expected_endpoints)}
    else:
        logger.error(f"❌ Health endpoints: Poor INVEST support ({coverage:.1f}% coverage)")
        return {"status": "poor", "found": len(found_endpoints), "expected": len(expected_endpoints)}


def test_javascript_functionality():
    """Test JavaScript functionality for INVEST."""
    logger.info("⚡ Testing JavaScript functionality")
    
    js_functions = [
        "reanalyzeWithInvest",
        "migrateToInvest",
        "runInvestAnalysis"
    ]
    
    template_files = [
        "app/web/templates/stories.html",
        "app/web/templates/dashboard.html"
    ]
    
    results = {}
    
    for template_file in template_files:
        template_path = Path(template_file)
        
        if not template_path.exists():
            logger.error(f"❌ {template_file}: Template file not found")
            results[template_file] = {"status": "missing", "found": 0}
            continue
        
        content = template_path.read_text()
        found_functions = [func for func in js_functions if func in content]
        
        if found_functions:
            logger.info(f"✅ {template_file}: JavaScript INVEST functions found: {found_functions}")
            results[template_file] = {"status": "good", "found": len(found_functions)}
        else:
            logger.warning(f"⚠️  {template_file}: No INVEST JavaScript functions found")
            results[template_file] = {"status": "poor", "found": 0}
    
    return results


def main():
    """Main test function."""
    logger.info("🚀 Starting INVEST Frontend Integration Tests (Simple)")
    
    # Run tests
    template_results = test_template_invest_integration()
    api_results = test_api_endpoint_structure()
    health_results = test_health_check_endpoints()
    js_results = test_javascript_functionality()
    
    # Calculate overall results
    all_results = {
        "templates": template_results,
        "api_endpoints": api_results, 
        "health_checks": health_results,
        "javascript": js_results
    }
    
    # Count successes
    good_count = 0
    total_count = 0
    
    for category, results in all_results.items():
        if category == "health_checks":
            if results["status"] == "good":
                good_count += 1
            total_count += 1
        else:
            for file_result in results.values():
                if file_result["status"] == "good":
                    good_count += 1
                total_count += 1
    
    success_rate = (good_count / total_count * 100) if total_count > 0 else 0
    
    # Final summary
    logger.info("📋 Test Summary:")
    logger.info(f"   Success Rate: {success_rate:.1f}% ({good_count}/{total_count})")
    
    if success_rate >= 80:
        logger.info("🎉 INVEST frontend integration looks good!")
        return 0
    elif success_rate >= 60:
        logger.warning("⚠️  INVEST frontend integration needs some work")
        return 1
    else:
        logger.error("❌ INVEST frontend integration has significant issues")
        return 2


if __name__ == "__main__":
    exit_code = main()
    exit(exit_code)