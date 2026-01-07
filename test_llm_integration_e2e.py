#!/usr/bin/env python3
"""End-to-end integration tests for LLM functionality."""

import asyncio
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / 'app'))

from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine, LLMConfig
from app.infrastructure.analysis.service import AnalysisEngine
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.domain.entities import Story
from app.infrastructure.observability.metrics import MetricsCollector, get_metrics_summary

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LLMIntegrationTester:
    """Comprehensive LLM integration tester."""
    
    def __init__(self):
        self.test_results = {
            "model_loading": {"status": "not_tested", "duration": 0, "error": None},
            "basic_inference": {"status": "not_tested", "duration": 0, "error": None},
            "analysis_quality": {"status": "not_tested", "scores": [], "error": None},
            "performance_load": {"status": "not_tested", "avg_duration": 0, "error": None},
            "error_handling": {"status": "not_tested", "error_types": [], "error": None},
            "metrics_collection": {"status": "not_tested", "metrics_count": 0, "error": None},
            "memory_usage": {"status": "not_tested", "memory_mb": 0, "error": None}
        }
    
    async def run_all_tests(self) -> dict:
        """Run all LLM integration tests."""
        logger.info("🚀 Starting comprehensive LLM integration tests...")
        
        # Test 1: Model Loading
        await self.test_model_loading()
        
        # Test 2: Basic Inference
        await self.test_basic_inference()
        
        # Test 3: Analysis Quality
        await self.test_analysis_quality()
        
        # Test 4: Performance Under Load
        await self.test_performance_load()
        
        # Test 5: Error Handling
        await self.test_error_handling()
        
        # Test 6: Metrics Collection
        await self.test_metrics_collection()
        
        # Test 7: Memory Usage
        await self.test_memory_usage()
        
        # Generate summary report
        return self.generate_test_report()
    
    async def test_model_loading(self):
        """Test 1: Verify model loading and initialization."""
        logger.info("🔄 Test 1: Model Loading and Initialization")
        
        try:
            start_time = time.time()
            
            # Create LLM engine
            llm_engine = LocalLLMEngine()
            
            # Initialize model
            await llm_engine.initialize()
            
            duration = time.time() - start_time
            
            # Verify model is loaded
            model_info = llm_engine.get_model_info()
            
            if model_info["model_loaded"]:
                self.test_results["model_loading"] = {
                    "status": "passed",
                    "duration": duration,
                    "model_info": model_info,
                    "error": None
                }
                logger.info(f"✅ Model loaded successfully in {duration:.2f}s")
                logger.info(f"   Model size: {model_info.get('file_size_mb', 'unknown')} MB")
            else:
                raise Exception("Model not loaded after initialization")
                
        except Exception as e:
            self.test_results["model_loading"] = {
                "status": "failed",
                "duration": 0,
                "error": str(e)
            }
            logger.error(f"❌ Model loading failed: {e}")
    
    async def test_basic_inference(self):
        """Test 2: Basic inference functionality."""
        logger.info("🔄 Test 2: Basic Inference")
        
        try:
            start_time = time.time()
            
            llm_engine = LocalLLMEngine()
            await llm_engine.initialize()
            
            # Test basic inference
            test_prompt = """
            Analyze this user story for quality:
            
            Title: User Login
            Description: As a user, I want to log in to the system so that I can access my account.
            
            Please provide a quality score from 1-5 and brief feedback.
            """
            
            response = await llm_engine.generate_analysis(test_prompt, max_tokens=200)
            
            duration = time.time() - start_time
            
            if response and response.text and len(response.text) > 10:
                self.test_results["basic_inference"] = {
                    "status": "passed",
                    "duration": duration,
                    "response_length": len(response.text),
                    "tokens_generated": response.tokens_generated,
                    "processing_time_ms": response.processing_time_ms,
                    "error": None
                }
                logger.info(f"✅ Basic inference successful in {duration:.2f}s")
                logger.info(f"   Generated {response.tokens_generated} tokens")
                logger.info(f"   Response length: {len(response.text)} chars")
            else:
                raise Exception("Invalid or empty response from LLM")
                
        except Exception as e:
            self.test_results["basic_inference"] = {
                "status": "failed",
                "duration": 0,
                "error": str(e)
            }
            logger.error(f"❌ Basic inference failed: {e}")
    
    async def test_analysis_quality(self):
        """Test 3: Analysis quality with real stories."""
        logger.info("🔄 Test 3: Analysis Quality Assessment")
        
        try:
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
            
            scores = []
            analysis_times = []
            
            async for session in get_db_session():
                repository_factory = RepositoryFactory(session)
                analysis_engine = AnalysisEngine(
                    analysis_repository=repository_factory.analysis_repository(),
                    story_repository=repository_factory.story_repository()
                )
                
                for i, test_story in enumerate(test_stories):
                    try:
                        # Create a mock story object
                        story = Story(
                            id=1000 + i,
                            project_id=1,
                            ado_id=f"test-{i}",
                            work_item_type="User Story",
                            title=test_story["title"],
                            description=test_story["description"],
                            acceptance_criteria=test_story["acceptance_criteria"],
                            state="New",
                            changed_date=datetime.utcnow(),
                            rev=1,
                            url=f"https://test.com/{i}",
                            content_hash="test-hash"
                        )
                        
                        start_time = time.time()
                        analysis = await analysis_engine.analyze_story(story, force_reanalysis=True)
                        analysis_time = time.time() - start_time
                        
                        analysis_times.append(analysis_time)
                        
                        if analysis and analysis.overall_score:
                            scores.append({
                                "story_title": test_story["title"],
                                "score": analysis.overall_score,
                                "expected_range": test_story["expected_score_range"],
                                "in_range": test_story["expected_range"][0] <= analysis.overall_score <= test_story["expected_range"][1],
                                "analysis_time": analysis_time
                            })
                            
                            logger.info(f"   Story '{test_story['title']}': Score {analysis.overall_score} "
                                      f"(expected {test_story['expected_range']}) - "
                                      f"{'✅' if test_story['expected_range'][0] <= analysis.overall_score <= test_story['expected_range'][1] else '⚠️'}")
                        
                    except Exception as e:
                        logger.warning(f"   Failed to analyze story '{test_story['title']}': {e}")
                
                break  # Exit after first session
            
            # Evaluate results
            if scores:
                in_range_count = sum(1 for s in scores if s["in_range"])
                quality_ratio = in_range_count / len(scores)
                avg_analysis_time = sum(analysis_times) / len(analysis_times)
                
                self.test_results["analysis_quality"] = {
                    "status": "passed" if quality_ratio >= 0.6 else "warning",
                    "scores": scores,
                    "quality_ratio": quality_ratio,
                    "avg_analysis_time": avg_analysis_time,
                    "total_stories_tested": len(scores),
                    "error": None
                }
                
                logger.info(f"✅ Analysis quality test completed")
                logger.info(f"   Quality ratio: {quality_ratio:.1%} ({in_range_count}/{len(scores)} in expected range)")
                logger.info(f"   Average analysis time: {avg_analysis_time:.2f}s")
            else:
                raise Exception("No successful analyses completed")
                
        except Exception as e:
            self.test_results["analysis_quality"] = {
                "status": "failed",
                "scores": [],
                "error": str(e)
            }
            logger.error(f"❌ Analysis quality test failed: {e}")
    
    async def test_performance_load(self):
        """Test 4: Performance under concurrent load."""
        logger.info("🔄 Test 4: Performance Under Load")
        
        try:
            concurrent_requests = 3  # Reduced for testing
            test_prompt = "Analyze this simple user story: As a user, I want to see my profile."
            
            llm_engine = LocalLLMEngine()
            await llm_engine.initialize()
            
            async def single_request():
                start_time = time.time()
                response = await llm_engine.generate_analysis(test_prompt, max_tokens=100)
                return time.time() - start_time, response
            
            # Run concurrent requests
            start_time = time.time()
            tasks = [single_request() for _ in range(concurrent_requests)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            total_time = time.time() - start_time
            
            # Analyze results
            successful_requests = [r for r in results if not isinstance(r, Exception)]
            failed_requests = [r for r in results if isinstance(r, Exception)]
            
            if successful_requests:
                durations = [r[0] for r in successful_requests]
                avg_duration = sum(durations) / len(durations)
                
                self.test_results["performance_load"] = {
                    "status": "passed",
                    "concurrent_requests": concurrent_requests,
                    "successful_requests": len(successful_requests),
                    "failed_requests": len(failed_requests),
                    "avg_duration": avg_duration,
                    "total_time": total_time,
                    "throughput": len(successful_requests) / total_time,
                    "error": None
                }
                
                logger.info(f"✅ Performance test completed")
                logger.info(f"   {len(successful_requests)}/{concurrent_requests} requests successful")
                logger.info(f"   Average duration: {avg_duration:.2f}s")
                logger.info(f"   Throughput: {len(successful_requests) / total_time:.2f} req/s")
            else:
                raise Exception("All concurrent requests failed")
                
        except Exception as e:
            self.test_results["performance_load"] = {
                "status": "failed",
                "avg_duration": 0,
                "error": str(e)
            }
            logger.error(f"❌ Performance test failed: {e}")
    
    async def test_error_handling(self):
        """Test 5: Error handling and recovery."""
        logger.info("🔄 Test 5: Error Handling and Recovery")
        
        try:
            llm_engine = LocalLLMEngine()
            await llm_engine.initialize()
            
            error_tests = []
            
            # Test 1: Empty prompt
            try:
                await llm_engine.generate_analysis("", max_tokens=10)
                error_tests.append({"test": "empty_prompt", "handled": False})
            except Exception as e:
                error_tests.append({"test": "empty_prompt", "handled": True, "error": str(e)})
            
            # Test 2: Very long prompt (context overflow)
            try:
                long_prompt = "Test " * 2000  # Very long prompt
                await llm_engine.generate_analysis(long_prompt, max_tokens=10)
                error_tests.append({"test": "long_prompt", "handled": False})
            except Exception as e:
                error_tests.append({"test": "long_prompt", "handled": True, "error": str(e)})
            
            # Test 3: Invalid max_tokens
            try:
                await llm_engine.generate_analysis("Test prompt", max_tokens=-1)
                error_tests.append({"test": "invalid_max_tokens", "handled": False})
            except Exception as e:
                error_tests.append({"test": "invalid_max_tokens", "handled": True, "error": str(e)})
            
            # Test 4: Health check after errors
            health_status = await llm_engine.health_check()
            
            handled_errors = sum(1 for test in error_tests if test["handled"])
            
            self.test_results["error_handling"] = {
                "status": "passed" if handled_errors >= 2 else "warning",
                "error_types": error_tests,
                "handled_errors": handled_errors,
                "total_tests": len(error_tests),
                "health_after_errors": health_status,
                "error": None
            }
            
            logger.info(f"✅ Error handling test completed")
            logger.info(f"   {handled_errors}/{len(error_tests)} error types handled correctly")
            logger.info(f"   Health status after errors: {'✅' if health_status else '❌'}")
            
        except Exception as e:
            self.test_results["error_handling"] = {
                "status": "failed",
                "error_types": [],
                "error": str(e)
            }
            logger.error(f"❌ Error handling test failed: {e}")
    
    async def test_metrics_collection(self):
        """Test 6: Metrics collection during LLM operations."""
        logger.info("🔄 Test 6: Metrics Collection")
        
        try:
            # Get initial metrics
            initial_metrics = get_metrics_summary()
            initial_llm_metrics = {k: v for k, v in initial_metrics.items() if k.startswith('llm_')}
            
            # Perform some LLM operations
            llm_engine = LocalLLMEngine()
            await llm_engine.initialize()
            
            # Generate a few analyses to trigger metrics
            for i in range(3):
                await llm_engine.generate_analysis(f"Test analysis {i}", max_tokens=50)
            
            # Get final metrics
            final_metrics = get_metrics_summary()
            final_llm_metrics = {k: v for k, v in final_metrics.items() if k.startswith('llm_')}
            
            # Compare metrics
            metrics_changed = 0
            for metric_name in final_llm_metrics:
                if metric_name in initial_llm_metrics:
                    initial_value = initial_llm_metrics[metric_name].get('total', 0) or initial_llm_metrics[metric_name].get('current', 0)
                    final_value = final_llm_metrics[metric_name].get('total', 0) or final_llm_metrics[metric_name].get('current', 0)
                    if final_value != initial_value:
                        metrics_changed += 1
            
            self.test_results["metrics_collection"] = {
                "status": "passed" if metrics_changed > 0 else "warning",
                "metrics_count": len(final_llm_metrics),
                "metrics_changed": metrics_changed,
                "llm_metrics": list(final_llm_metrics.keys()),
                "error": None
            }
            
            logger.info(f"✅ Metrics collection test completed")
            logger.info(f"   {len(final_llm_metrics)} LLM metrics available")
            logger.info(f"   {metrics_changed} metrics changed during operations")
            
        except Exception as e:
            self.test_results["metrics_collection"] = {
                "status": "failed",
                "metrics_count": 0,
                "error": str(e)
            }
            logger.error(f"❌ Metrics collection test failed: {e}")
    
    async def test_memory_usage(self):
        """Test 7: Memory usage monitoring."""
        logger.info("🔄 Test 7: Memory Usage Monitoring")
        
        try:
            import psutil
            
            # Get initial memory
            process = psutil.Process()
            initial_memory = process.memory_info().rss / (1024 * 1024)  # MB
            
            # Load model and perform operations
            llm_engine = LocalLLMEngine()
            await llm_engine.initialize()
            
            # Get memory after model loading
            after_loading_memory = process.memory_info().rss / (1024 * 1024)  # MB
            
            # Perform several operations
            for i in range(5):
                await llm_engine.generate_analysis(f"Memory test {i}", max_tokens=100)
            
            # Get final memory
            final_memory = process.memory_info().rss / (1024 * 1024)  # MB
            
            model_memory_usage = after_loading_memory - initial_memory
            operation_memory_growth = final_memory - after_loading_memory
            
            self.test_results["memory_usage"] = {
                "status": "passed",
                "initial_memory_mb": initial_memory,
                "after_loading_memory_mb": after_loading_memory,
                "final_memory_mb": final_memory,
                "model_memory_usage_mb": model_memory_usage,
                "operation_memory_growth_mb": operation_memory_growth,
                "error": None
            }
            
            logger.info(f"✅ Memory usage test completed")
            logger.info(f"   Model memory usage: {model_memory_usage:.1f} MB")
            logger.info(f"   Operation memory growth: {operation_memory_growth:.1f} MB")
            logger.info(f"   Final memory usage: {final_memory:.1f} MB")
            
        except Exception as e:
            self.test_results["memory_usage"] = {
                "status": "failed",
                "memory_mb": 0,
                "error": str(e)
            }
            logger.error(f"❌ Memory usage test failed: {e}")
    
    def generate_test_report(self) -> dict:
        """Generate comprehensive test report."""
        passed_tests = sum(1 for result in self.test_results.values() if result["status"] == "passed")
        warning_tests = sum(1 for result in self.test_results.values() if result["status"] == "warning")
        failed_tests = sum(1 for result in self.test_results.values() if result["status"] == "failed")
        total_tests = len(self.test_results)
        
        overall_status = "passed" if failed_tests == 0 else "failed"
        if failed_tests == 0 and warning_tests > 0:
            overall_status = "warning"
        
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": overall_status,
            "summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "warnings": warning_tests,
                "failed": failed_tests,
                "success_rate": passed_tests / total_tests if total_tests > 0 else 0
            },
            "test_results": self.test_results
        }
        
        logger.info("📊 Test Summary:")
        logger.info(f"   Overall Status: {'✅' if overall_status == 'passed' else '⚠️' if overall_status == 'warning' else '❌'} {overall_status.upper()}")
        logger.info(f"   Tests: {passed_tests} passed, {warning_tests} warnings, {failed_tests} failed")
        logger.info(f"   Success Rate: {passed_tests / total_tests:.1%}")
        
        return report


async def main():
    """Run the LLM integration tests."""
    tester = LLMIntegrationTester()
    report = await tester.run_all_tests()
    
    # Save report to file
    report_file = Path("llm_integration_test_report.json")
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"📄 Test report saved to: {report_file}")
    
    # Exit with appropriate code
    if report["overall_status"] == "failed":
        sys.exit(1)
    elif report["overall_status"] == "warning":
        sys.exit(2)
    else:
        sys.exit(0)


if __name__ == "__main__":
    asyncio.run(main())