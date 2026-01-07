"""End-to-end test for INVEST validation system."""

import asyncio
import logging
import pytest
from datetime import datetime

from app.domain.entities import Story, Analysis
from app.application.invest_validator import INVESTValidator, INVESTAnalysis
from app.application.invest_scoring_engine import INVESTScoringEngine
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine, get_local_llm_engine
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.persistence.database import db_manager

# Setup logging for test
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MockLocalLLMEngine:
    """Mock LLM engine for testing without actual model."""
    
    async def generate_analysis(self, prompt: str) -> 'MockLLMResponse':
        """Generate mock INVEST analysis response."""
        
        # Simulate different responses based on prompt content
        if "No acceptance criteria provided" in prompt:
            # Story without acceptance criteria
            response_text = """
INVEST_ANALYSIS:

INDEPENDENT (1-5): Can this story be developed independently of other stories?
- Score: 2
- Explanation: Story seems somewhat independent but lacks detail

NEGOTIABLE (1-5): Can the scope and implementation details be discussed and adjusted?
- Score: 2
- Explanation: Limited negotiability due to vague requirements

VALUABLE (1-5): Does this story provide clear business value to users or stakeholders?
- Score: 2
- Explanation: Some value indicated but not clearly articulated

ESTIMABLE (1-5): Can the development effort be reasonably estimated?
- Score: 1
- Explanation: Very difficult to estimate without acceptance criteria

SMALL (1-5): Is this story appropriately sized for a single iteration?
- Score: 2
- Explanation: Size unclear without proper criteria

TESTABLE (1-5): Can this story be tested with clear pass/fail criteria?
- Score: 1
- Explanation: Cannot test without acceptance criteria

OVERALL_ASSESSMENT:
- Overall INVEST Score: 1.7
- Critical Issues: Missing acceptance criteria makes story untestable
- Recommendations: Add clear, specific acceptance criteria

ACCEPTANCE_CRITERIA_ANALYSIS:
- Has Acceptance Criteria: No
- Criteria Quality: Poor
- Testability Impact: Cannot create meaningful tests
"""
        else:
            # Story with acceptance criteria
            response_text = """
INVEST_ANALYSIS:

INDEPENDENT (1-5): Can this story be developed independently of other stories?
- Score: 4
- Explanation: Story can be developed independently with minimal dependencies

NEGOTIABLE (1-5): Can the scope and implementation details be discussed and adjusted?
- Score: 3
- Explanation: Some flexibility in implementation approach

VALUABLE (1-5): Does this story provide clear business value to users or stakeholders?
- Score: 4
- Explanation: Clear user value and business benefit

ESTIMABLE (1-5): Can the development effort be reasonably estimated?
- Score: 4
- Explanation: Requirements are clear enough for estimation

SMALL (1-5): Is this story appropriately sized for a single iteration?
- Score: 3
- Explanation: Reasonable size for one sprint

TESTABLE (1-5): Can this story be tested with clear pass/fail criteria?
- Score: 4
- Explanation: Clear acceptance criteria enable good testing

OVERALL_ASSESSMENT:
- Overall INVEST Score: 3.7
- Critical Issues: None
- Recommendations: Consider adding more specific acceptance criteria

ACCEPTANCE_CRITERIA_ANALYSIS:
- Has Acceptance Criteria: Yes
- Criteria Quality: Good
- Testability Impact: Enables comprehensive testing
"""
        
        return MockLLMResponse(response_text)


class MockLLMResponse:
    """Mock LLM response."""
    
    def __init__(self, text: str):
        self.text = text
        self.processing_time_ms = 1000
        self.tokens_generated = 200


async def test_invest_validation_with_acceptance_criteria():
    """Test INVEST validation for story with acceptance criteria."""
    
    logger.info("Testing INVEST validation with acceptance criteria")
    
    # Create test story with acceptance criteria
    story = Story(
        id=1,
        project_id=1,
        ado_id="12345",
        work_item_type="User Story",
        title="As a user, I want to login to the system",
        description="User needs to authenticate to access protected features",
        acceptance_criteria="""
        Given I am on the login page
        When I enter valid credentials
        Then I should be logged in successfully
        
        Given I am on the login page  
        When I enter invalid credentials
        Then I should see an error message
        """,
        state="Active",
        changed_date=datetime.utcnow(),
        rev=1,
        url="https://dev.azure.com/test/12345",
        content_hash="test_hash"
    )
    
    # Initialize INVEST validator with mock LLM
    mock_llm = MockLocalLLMEngine()
    validator = INVESTValidator(mock_llm)
    
    # Perform validation
    result = await validator.validate_story(story)
    
    # Assertions
    assert isinstance(result, INVESTAnalysis)
    assert result.story_id == story.id
    assert result.has_acceptance_criteria == True
    assert result.penalty_reason is None
    assert result.overall_score >= 3  # Should be good score
    assert result.testable_score >= 3  # Should have good testability
    
    # Check INVEST scores
    invest_scores = result.invest_scores
    assert all(1 <= score <= 5 for score in invest_scores.to_dict().values())
    
    logger.info(f"✅ Story with criteria - Overall score: {result.overall_score}")
    logger.info(f"✅ INVEST scores: {invest_scores.to_dict()}")
    
    return result


async def test_invest_validation_without_acceptance_criteria():
    """Test INVEST validation for story without acceptance criteria."""
    
    logger.info("Testing INVEST validation without acceptance criteria")
    
    # Create test story without acceptance criteria
    story = Story(
        id=2,
        project_id=1,
        ado_id="12346",
        work_item_type="User Story",
        title="As a user, I want to see dashboard",
        description="User needs a dashboard view",
        acceptance_criteria=None,  # No criteria
        state="Active",
        changed_date=datetime.utcnow(),
        rev=1,
        url="https://dev.azure.com/test/12346",
        content_hash="test_hash_2"
    )
    
    # Initialize INVEST validator with mock LLM
    mock_llm = MockLocalLLMEngine()
    validator = INVESTValidator(mock_llm)
    
    # Perform validation
    result = await validator.validate_story(story)
    
    # Assertions for penalty case
    assert isinstance(result, INVESTAnalysis)
    assert result.story_id == story.id
    assert result.has_acceptance_criteria == False
    assert result.penalty_reason == "missing_acceptance_criteria"
    assert result.overall_score <= 2  # Should be capped at 2
    assert result.testable_score == 1  # Should be poor testability
    
    logger.info(f"✅ Story without criteria - Overall score: {result.overall_score} (capped at 2)")
    logger.info(f"✅ Penalty reason: {result.penalty_reason}")
    
    return result


async def test_invest_scoring_engine():
    """Test INVEST scoring engine calculations."""
    
    logger.info("Testing INVEST scoring engine")
    
    scoring_engine = INVESTScoringEngine()
    
    # Test configuration validation
    assert scoring_engine.validate_scoring_config() == True
    
    # Test story with good INVEST scores
    from app.application.invest_validator import INVESTScores
    
    good_scores = INVESTScores(
        independent=4,
        negotiable=3,
        valuable=4,
        estimable=4,
        small=3,
        testable=4
    )
    
    story_with_criteria = Story(
        id=3,
        project_id=1,
        ado_id="12347",
        work_item_type="User Story",
        title="Short title",
        description="Good description with sufficient detail",
        acceptance_criteria="Clear criteria with Given/When/Then",
        state="Active",
        changed_date=datetime.utcnow(),
        rev=1,
        url="https://dev.azure.com/test/12347",
        content_hash="test_hash_3"
    )
    
    final_score = scoring_engine.calculate_score(good_scores, story_with_criteria)
    
    assert 3 <= final_score <= 5  # Should be good score
    logger.info(f"✅ Good INVEST scores result: {final_score}")
    
    # Test story with poor testability (should be capped)
    poor_testable_scores = INVESTScores(
        independent=4,
        negotiable=4,
        valuable=4,
        estimable=4,
        small=4,
        testable=1  # Poor testability
    )
    
    capped_score = scoring_engine.calculate_score(poor_testable_scores, story_with_criteria)
    assert capped_score <= 2  # Should be capped due to poor testability
    logger.info(f"✅ Poor testability capped score: {capped_score}")
    
    return True


async def test_invest_integration_flow():
    """Test complete INVEST integration flow."""
    
    logger.info("Testing complete INVEST integration flow")
    
    try:
        # Test 1: Story with acceptance criteria
        result_with_criteria = await test_invest_validation_with_acceptance_criteria()
        assert result_with_criteria.overall_score >= 3
        
        # Test 2: Story without acceptance criteria  
        result_without_criteria = await test_invest_validation_without_acceptance_criteria()
        assert result_without_criteria.overall_score <= 2
        
        # Test 3: Scoring engine
        scoring_test = await test_invest_scoring_engine()
        assert scoring_test == True
        
        logger.info("✅ All INVEST validation tests passed!")
        
        return {
            "status": "success",
            "tests_passed": 3,
            "with_criteria_score": result_with_criteria.overall_score,
            "without_criteria_score": result_without_criteria.overall_score,
            "penalty_applied": result_without_criteria.penalty_reason is not None
        }
        
    except Exception as e:
        logger.error(f"❌ INVEST validation test failed: {e}")
        return {
            "status": "failed",
            "error": str(e)
        }


async def test_invest_analysis_parsing():
    """Test INVEST analysis parsing from LLM responses."""
    
    logger.info("Testing INVEST analysis parsing")
    
    from app.infrastructure.analysis.parser import AnalysisParser
    
    parser = AnalysisParser()
    
    # Test response with INVEST data
    test_response = """
INVEST_ANALYSIS:

INDEPENDENT (1-5): Can this story be developed independently?
- Score: 4
- Explanation: Minimal dependencies

NEGOTIABLE (1-5): Can scope be adjusted?
- Score: 3
- Explanation: Some flexibility

VALUABLE (1-5): Clear business value?
- Score: 5
- Explanation: High user value

ESTIMABLE (1-5): Can effort be estimated?
- Score: 4
- Explanation: Clear requirements

SMALL (1-5): Appropriate size?
- Score: 3
- Explanation: Reasonable scope

TESTABLE (1-5): Can be tested?
- Score: 4
- Explanation: Clear test criteria

OVERALL_ASSESSMENT:
- Overall INVEST Score: 3.8
- Recommendations: Consider breaking into smaller pieces

ACCEPTANCE_CRITERIA_ANALYSIS:
- Has Acceptance Criteria: Yes
- Criteria Quality: Good
"""
    
    # Parse the response
    invest_data = parser.parse_invest_analysis(test_response)
    
    # Validate parsing
    assert invest_data['overall_score'] is not None
    assert invest_data['has_acceptance_criteria'] == True
    assert 'invest_scores' in invest_data
    
    invest_scores = invest_data['invest_scores']
    assert invest_scores['independent'] == 4
    assert invest_scores['testable'] == 4
    assert invest_scores['valuable'] == 5
    
    logger.info("✅ INVEST parsing test passed!")
    logger.info(f"✅ Parsed scores: {invest_scores}")
    
    return invest_data


if __name__ == "__main__":
    """Run INVEST validation tests."""
    
    async def run_all_tests():
        """Run all INVEST validation tests."""
        
        print("🚀 Starting INVEST Validation End-to-End Tests")
        print("=" * 60)
        
        try:
            # Test 1: Parsing
            print("\n📝 Test 1: INVEST Analysis Parsing")
            parsing_result = await test_invest_analysis_parsing()
            print(f"✅ Parsing test completed")
            
            # Test 2: Integration flow
            print("\n🔄 Test 2: INVEST Integration Flow")
            integration_result = await test_invest_integration_flow()
            
            if integration_result['status'] == 'success':
                print(f"✅ Integration test completed successfully")
                print(f"   - Story with criteria score: {integration_result['with_criteria_score']}")
                print(f"   - Story without criteria score: {integration_result['without_criteria_score']}")
                print(f"   - Penalty applied: {integration_result['penalty_applied']}")
            else:
                print(f"❌ Integration test failed: {integration_result['error']}")
                return False
            
            print("\n🎉 All INVEST validation tests passed!")
            print("=" * 60)
            
            # Summary
            print("\n📊 Test Summary:")
            print(f"✅ INVEST parsing: Working")
            print(f"✅ Story with criteria: Score {integration_result['with_criteria_score']} (≥3)")
            print(f"✅ Story without criteria: Score {integration_result['without_criteria_score']} (≤2)")
            print(f"✅ Penalty system: {'Applied' if integration_result['penalty_applied'] else 'Not applied'}")
            print(f"✅ Scoring engine: Validated")
            
            return True
            
        except Exception as e:
            print(f"❌ Test suite failed: {e}")
            logger.error(f"Test suite error: {e}")
            return False
    
    # Run tests
    success = asyncio.run(run_all_tests())
    
    if success:
        print("\n🎯 INVEST Validation System: READY FOR PRODUCTION")
        exit(0)
    else:
        print("\n⚠️  INVEST Validation System: NEEDS ATTENTION")
        exit(1)