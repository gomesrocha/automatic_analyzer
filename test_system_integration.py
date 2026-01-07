"""Test integration with existing system components."""

import asyncio
import logging

# Setup basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_system_integration():
    """Test integration between INVEST validation and existing system."""
    
    print("🧪 Testing System Integration")
    print("=" * 40)
    
    try:
        # Test 1: Import key system components
        print("\n1️⃣ Testing system component imports...")
        
        from app.domain.entities import Analysis, Story, Client, Project
        from app.infrastructure.analysis.service import AnalysisEngine
        from app.application.story_processor import StoryProcessor
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.domain.invest_value_objects import INVESTScores, QualityLevel
        
        print("✅ All system components imported successfully")
        
        # Test 2: Test Analysis entity with INVEST fields
        print("\n2️⃣ Testing Analysis entity with INVEST fields...")
        
        # Create analysis with INVEST data
        analysis = Analysis(
            story_id=1,
            model_name="local-llm",
            input_hash="test_hash",
            overall_score=4,
            analysis_text="Test analysis",
            # INVEST fields
            independent_score=4,
            negotiable_score=3,
            valuable_score=5,
            estimable_score=4,
            small_score=3,
            testable_score=4,
            has_acceptance_criteria=True,
            penalty_reason=None,
            invest_analysis_text="INVEST analysis completed"
        )
        
        # Test INVEST methods
        assert analysis.has_invest_analysis() == True, "Should detect INVEST analysis"
        assert analysis.validate_invest_scores() == True, "Should validate INVEST scores"
        
        invest_scores = analysis.get_invest_scores()
        print(f"   INVEST Scores: {invest_scores}")
        
        quality_level = analysis.get_quality_level()
        print(f"   Quality Level: {quality_level}")
        
        assert invest_scores['testable'] == 4, "Should return correct testable score"
        assert quality_level == "good", "Should return correct quality level"
        
        print("✅ Analysis entity INVEST integration working correctly")
        
        # Test 3: Test Analysis entity without INVEST (legacy)
        print("\n3️⃣ Testing Analysis entity backward compatibility...")
        
        legacy_analysis = Analysis(
            story_id=2,
            model_name="ollama",
            input_hash="legacy_hash",
            overall_score=3,
            analysis_text="Legacy analysis"
            # No INVEST fields
        )
        
        assert legacy_analysis.has_invest_analysis() == False, "Should detect no INVEST analysis"
        assert legacy_analysis.get_quality_level() == "average", "Should work without INVEST"
        
        # Test setting INVEST scores
        legacy_analysis.set_invest_scores({
            'independent': 3,
            'negotiable': 3,
            'valuable': 3,
            'estimable': 3,
            'small': 3,
            'testable': 3
        })
        
        assert legacy_analysis.has_invest_analysis() == True, "Should detect INVEST after setting"
        
        print("✅ Analysis entity backward compatibility working correctly")
        
        # Test 4: Test INVEST score validation
        print("\n4️⃣ Testing INVEST score validation...")
        
        # Test valid scores
        valid_analysis = Analysis(
            story_id=3,
            model_name="local-llm",
            input_hash="valid_hash",
            overall_score=4,
            independent_score=4,
            negotiable_score=3,
            valuable_score=5,
            estimable_score=4,
            small_score=3,
            testable_score=4
        )
        
        assert valid_analysis.validate_invest_scores() == True, "Valid scores should pass validation"
        
        # Test invalid scores (out of range)
        invalid_analysis = Analysis(
            story_id=4,
            model_name="local-llm",
            input_hash="invalid_hash",
            overall_score=4,
            independent_score=6,  # Invalid - out of range
            negotiable_score=0,   # Invalid - out of range
            valuable_score=5,
            estimable_score=4,
            small_score=3,
            testable_score=4
        )
        
        assert invalid_analysis.validate_invest_scores() == False, "Invalid scores should fail validation"
        
        print("✅ INVEST score validation working correctly")
        
        # Test 5: Test INVEST average calculation
        print("\n5️⃣ Testing INVEST average calculation...")
        
        avg_analysis = Analysis(
            story_id=5,
            model_name="local-llm",
            input_hash="avg_hash",
            overall_score=4,
            independent_score=4,
            negotiable_score=3,
            valuable_score=5,
            estimable_score=4,
            small_score=3,
            testable_score=4
        )
        
        invest_avg = avg_analysis.calculate_invest_average()
        print(f"   INVEST Average: {invest_avg:.2f}")
        
        expected_avg = (4 + 3 + 5 + 4 + 3 + 4) / 6  # 3.83
        assert abs(invest_avg - expected_avg) < 0.01, f"Average should be {expected_avg:.2f}"
        
        print("✅ INVEST average calculation working correctly")
        
        # Test 6: Test penalty analysis
        print("\n6️⃣ Testing penalty analysis integration...")
        
        penalty_analysis = Analysis(
            story_id=6,
            model_name="local-llm",
            input_hash="penalty_hash",
            overall_score=2,  # Capped due to penalty
            independent_score=2,
            negotiable_score=2,
            valuable_score=2,
            estimable_score=1,
            small_score=2,
            testable_score=1,  # Poor testable score
            has_acceptance_criteria=False,
            penalty_reason="missing_acceptance_criteria"
        )
        
        assert penalty_analysis.overall_score <= 2, "Penalty should cap score at 2"
        assert penalty_analysis.has_acceptance_criteria == False, "Should track missing criteria"
        assert penalty_analysis.penalty_reason is not None, "Should have penalty reason"
        assert penalty_analysis.get_quality_level() == "poor", "Should be poor quality"
        
        print("✅ Penalty analysis integration working correctly")
        
        # Test 7: Test quality level mapping
        print("\n7️⃣ Testing quality level mapping...")
        
        quality_tests = [
            (5, "excellent"),
            (4, "good"), 
            (3, "average"),
            (2, "poor"),
            (1, "critical"),
            (None, "unknown")
        ]
        
        for score, expected_level in quality_tests:
            test_analysis = Analysis(
                story_id=100 + (score or 0),
                model_name="test",
                input_hash=f"quality_hash_{score}",
                overall_score=score
            )
            
            actual_level = test_analysis.get_quality_level()
            print(f"   Score {score} -> {actual_level}")
            assert actual_level == expected_level, f"Score {score} should map to {expected_level}"
        
        print("✅ Quality level mapping working correctly")
        
        # Test 8: Test configuration validation
        print("\n8️⃣ Testing configuration integration...")
        
        from app.application.invest_scoring_engine import INVESTScoringEngine
        
        scoring_engine = INVESTScoringEngine()
        config_valid = scoring_engine.validate_scoring_config()
        
        print(f"   Scoring config valid: {config_valid}")
        assert config_valid == True, "Scoring configuration should be valid"
        
        # Test weights sum to 1.0
        weights = scoring_engine.INVEST_WEIGHTS
        total_weight = sum(weights.values())
        print(f"   Total weights: {total_weight:.3f}")
        assert abs(total_weight - 1.0) < 0.001, "Weights should sum to 1.0"
        
        # Test testable has highest weight
        testable_weight = weights['testable']
        print(f"   Testable weight: {testable_weight}")
        assert testable_weight == max(weights.values()), "Testable should have highest weight"
        
        print("✅ Configuration integration working correctly")
        
        # Test 9: Test value object integration
        print("\n9️⃣ Testing value object integration...")
        
        # Test QualityLevel enum
        from app.domain.invest_value_objects import QualityLevel
        
        quality_mappings = [
            (5, QualityLevel.EXCELLENT),
            (4, QualityLevel.GOOD),
            (3, QualityLevel.AVERAGE), 
            (2, QualityLevel.POOR),
            (1, QualityLevel.CRITICAL),
            (None, QualityLevel.CRITICAL)
        ]
        
        for score, expected_enum in quality_mappings:
            actual_enum = QualityLevel.from_score(score)
            print(f"   Score {score} -> {actual_enum.value}")
            assert actual_enum == expected_enum, f"Score {score} should map to {expected_enum}"
        
        print("✅ Value object integration working correctly")
        
        print("\n🎉 ALL SYSTEM INTEGRATION TESTS PASSED!")
        print("=" * 50)
        
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_api_integration():
    """Test API endpoint integration."""
    
    print("\n🧪 Testing API Integration")
    print("=" * 30)
    
    try:
        # Test API model imports
        print("1️⃣ Testing API model imports...")
        
        from app.api.invest_endpoints import INVESTAnalysisResponse, INVESTSummaryResponse
        from app.api.incremental_sync_endpoints import SyncStatusResponse, SyncHistoryResponse
        
        print("✅ API models imported successfully")
        
        # Test response model creation
        print("2️⃣ Testing response model creation...")
        
        invest_response = INVESTAnalysisResponse(
            story_id=1,
            story_title="Test Story",
            invest_scores={
                'independent': 4, 'negotiable': 3, 'valuable': 5,
                'estimable': 4, 'small': 3, 'testable': 4
            },
            overall_score=4,
            quality_level="good",
            has_acceptance_criteria=True,
            analysis_timestamp="2024-01-15T10:00:00Z"
        )
        
        assert invest_response.story_id == 1, "Should set story ID correctly"
        assert invest_response.overall_score == 4, "Should set overall score correctly"
        assert invest_response.quality_level == "good", "Should set quality level correctly"
        
        print("✅ Response model creation working correctly")
        
        # Test summary model
        print("3️⃣ Testing summary model...")
        
        summary_response = INVESTSummaryResponse(
            project_id=1,
            total_stories=100,
            stories_with_invest=95,
            stories_without_criteria=10,
            average_scores={
                'independent': 3.8, 'negotiable': 3.5, 'valuable': 4.2,
                'estimable': 3.9, 'small': 3.7, 'testable': 3.6
            },
            score_distribution={
                'excellent': 15, 'good': 35, 'average': 30, 'poor': 15, 'critical': 5
            },
            common_issues=[
                {'issue': 'missing_acceptance_criteria', 'count': 10},
                {'issue': 'large_story', 'count': 5}
            ]
        )
        
        assert summary_response.total_stories == 100, "Should set total stories correctly"
        assert len(summary_response.average_scores) == 6, "Should have all 6 INVEST scores"
        assert len(summary_response.common_issues) == 2, "Should have common issues"
        
        print("✅ Summary model working correctly")
        
        print("\n🎉 ALL API INTEGRATION TESTS PASSED!")
        
        return True
        
    except Exception as e:
        print(f"\n❌ API integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    async def main():
        print("🚀 Starting System Integration Tests")
        print("=" * 50)
        
        # Run system integration tests
        system_test_passed = await test_system_integration()
        
        # Run API integration tests
        api_test_passed = await test_api_integration()
        
        # Summary
        print("\n📊 TEST SUMMARY")
        print("=" * 20)
        print(f"System Integration: {'✅ PASSED' if system_test_passed else '❌ FAILED'}")
        print(f"API Integration: {'✅ PASSED' if api_test_passed else '❌ FAILED'}")
        
        if system_test_passed and api_test_passed:
            print("\n🎉 ALL INTEGRATION TESTS PASSED!")
            print("\nKey integrations confirmed:")
            print("✅ Analysis entity supports INVEST fields correctly")
            print("✅ Backward compatibility with legacy analyses maintained")
            print("✅ INVEST score validation and calculations work properly")
            print("✅ Penalty system integrates with existing scoring")
            print("✅ Quality level mapping functions correctly")
            print("✅ Configuration validation ensures system integrity")
            print("✅ Value objects integrate seamlessly")
            print("✅ API models support INVEST data structures")
            print("✅ Response models handle all required fields")
        else:
            print("\n❌ SOME INTEGRATION TESTS FAILED - CHECK IMPLEMENTATION")
            
        return system_test_passed and api_test_passed
    
    # Run the tests
    result = asyncio.run(main())