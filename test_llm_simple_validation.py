#!/usr/bin/env python3
"""Simple LLM validation test without database dependencies."""

import asyncio
import logging
import sys
import time
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / 'app'))

from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
from app.infrastructure.analysis.parser import AnalysisParser
from app.infrastructure.analysis.prompts import AnalysisPromptGenerator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_llm_analysis_pipeline():
    """Test the complete LLM analysis pipeline without database."""
    logger.info("🚀 Testing LLM Analysis Pipeline")
    
    # Test stories with different quality levels
    test_stories = [
        {
            "title": "User Authentication",
            "description": "As a user, I want to authenticate with the system using my email and password so that I can securely access my personal dashboard and manage my account settings.",
            "acceptance_criteria": "Given valid credentials, when I log in, then I should be redirected to my dashboard.",
            "expected_score_range": (3, 5)
        },
        {
            "title": "Login",
            "description": "User needs to login",
            "acceptance_criteria": "",
            "expected_score_range": (1, 3)
        },
        {
            "title": "Advanced User Profile Management",
            "description": "As a registered user, I want to comprehensively manage my profile information including personal details, preferences, notification settings, and privacy controls so that I can customize my experience and maintain control over my data.",
            "acceptance_criteria": "Given I am logged in, when I access profile settings, then I can update all personal information, configure notification preferences, set privacy levels, and save changes with confirmation.",
            "expected_score_range": (4, 5)
        }
    ]
    
    # Initialize components
    llm_engine = LocalLLMEngine()
    prompt_generator = AnalysisPromptGenerator()
    parser = AnalysisParser()
    
    # Initialize LLM
    logger.info("Initializing LLM...")
    await llm_engine.initialize()
    
    results = []
    
    for i, story in enumerate(test_stories):
        logger.info(f"📝 Analyzing story {i+1}: '{story['title']}'")
        
        try:
            # Generate prompt
            prompt = prompt_generator.generate_analysis_prompt(
                story["title"],
                story["description"],
                story["acceptance_criteria"]
            )
            
            # Generate analysis
            start_time = time.time()
            response = await llm_engine.generate_analysis(prompt)
            analysis_time = time.time() - start_time
            
            # Parse response
            components = parser.parse_analysis_response(response.text)
            
            # Validate parsing completeness
            completeness = parser.validate_parsing_completeness(components)
            
            # Check if score is in expected range
            in_range = (story["expected_score_range"][0] <= components.overall_score <= story["expected_score_range"][1]) if components.overall_score else False
            
            result = {
                "story_title": story["title"],
                "analysis_time": analysis_time,
                "tokens_generated": response.tokens_generated,
                "processing_time_ms": response.processing_time_ms,
                "overall_score": components.overall_score,
                "expected_range": story["expected_score_range"],
                "in_range": in_range,
                "parsing_completeness": completeness,
                "has_smart_analysis": bool(components.smart_analysis),
                "has_feasibility": bool(components.feasibility_analysis),
                "has_testability": bool(components.testability_analysis),
                "success": True
            }
            
            results.append(result)
            
            logger.info(f"   ✅ Score: {components.overall_score} (expected {story['expected_range']}) - "
                       f"{'✅' if in_range else '⚠️'}")
            logger.info(f"   📊 Completeness: {completeness:.1%}, Tokens: {response.tokens_generated}, "
                       f"Time: {analysis_time:.2f}s")
            
        except Exception as e:
            logger.error(f"   ❌ Failed to analyze story '{story['title']}': {e}")
            results.append({
                "story_title": story["title"],
                "error": str(e),
                "success": False
            })
    
    # Generate summary
    successful_analyses = [r for r in results if r.get("success", False)]
    in_range_count = sum(1 for r in successful_analyses if r.get("in_range", False))
    
    logger.info("📊 Test Summary:")
    logger.info(f"   Total stories: {len(test_stories)}")
    logger.info(f"   Successful analyses: {len(successful_analyses)}")
    logger.info(f"   Scores in expected range: {in_range_count}/{len(successful_analyses)}")
    
    if successful_analyses:
        avg_time = sum(r["analysis_time"] for r in successful_analyses) / len(successful_analyses)
        avg_tokens = sum(r["tokens_generated"] for r in successful_analyses) / len(successful_analyses)
        avg_completeness = sum(r["parsing_completeness"] for r in successful_analyses) / len(successful_analyses)
        
        logger.info(f"   Average analysis time: {avg_time:.2f}s")
        logger.info(f"   Average tokens generated: {avg_tokens:.0f}")
        logger.info(f"   Average parsing completeness: {avg_completeness:.1%}")
        
        # Test passes if at least 60% of scores are in expected range
        quality_ratio = in_range_count / len(successful_analyses)
        test_passed = quality_ratio >= 0.6 and len(successful_analyses) >= 2
        
        logger.info(f"   Quality ratio: {quality_ratio:.1%}")
        logger.info(f"   Overall result: {'✅ PASSED' if test_passed else '❌ FAILED'}")
        
        return test_passed
    else:
        logger.error("   ❌ No successful analyses completed")
        return False


async def test_llm_performance():
    """Test LLM performance characteristics."""
    logger.info("🚀 Testing LLM Performance")
    
    llm_engine = LocalLLMEngine()
    await llm_engine.initialize()
    
    # Test different prompt sizes
    test_prompts = [
        ("Short", "Analyze this user story: Login feature"),
        ("Medium", "Analyze this user story: " + "A" * 200),
        ("Long", "Analyze this user story: " + "A" * 1000)
    ]
    
    for prompt_type, prompt in test_prompts:
        try:
            start_time = time.time()
            response = await llm_engine.generate_analysis(prompt, max_tokens=100)
            duration = time.time() - start_time
            
            logger.info(f"   {prompt_type} prompt: {duration:.2f}s, {response.tokens_generated} tokens")
            
        except Exception as e:
            logger.error(f"   {prompt_type} prompt failed: {e}")
    
    # Test model info
    model_info = llm_engine.get_model_info()
    logger.info(f"   Model loaded: {model_info['model_loaded']}")
    logger.info(f"   Model size: {model_info.get('file_size_mb', 'unknown')} MB")
    
    return True


async def main():
    """Run all LLM validation tests."""
    logger.info("🚀 Starting LLM Validation Tests")
    
    try:
        # Test 1: Analysis Pipeline
        pipeline_passed = await test_llm_analysis_pipeline()
        
        # Test 2: Performance
        performance_passed = await test_llm_performance()
        
        # Overall result
        overall_passed = pipeline_passed and performance_passed
        
        logger.info("📊 Final Results:")
        logger.info(f"   Analysis Pipeline: {'✅ PASSED' if pipeline_passed else '❌ FAILED'}")
        logger.info(f"   Performance Test: {'✅ PASSED' if performance_passed else '❌ FAILED'}")
        logger.info(f"   Overall: {'✅ PASSED' if overall_passed else '❌ FAILED'}")
        
        return 0 if overall_passed else 1
        
    except Exception as e:
        logger.error(f"❌ Test execution failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)