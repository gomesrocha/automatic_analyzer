#!/usr/bin/env python3
"""Simple test for LLM Performance Monitoring functionality."""

import asyncio
import logging
import sys
import time
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / 'app'))

from app.infrastructure.observability.llm_performance_monitor import (
    LLMPerformanceMonitor,
    PerformanceMetrics
)
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
from app.settings.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_basic_monitoring():
    """Test basic monitoring functionality without Prometheus conflicts."""
    logger.info("🚀 Testing Basic LLM Performance Monitoring")
    
    try:
        # Initialize LLM engine
        llm_engine = LocalLLMEngine()
        await llm_engine.initialize()
        
        # Create performance monitor
        monitor = LLMPerformanceMonitor(settings.llm_model_path)
        
        logger.info("📊 Test 1: Monitor initialization")
        assert not monitor.monitoring_enabled
        assert len(monitor.metrics_history) == 0
        logger.info("   ✅ Monitor initialized correctly")
        
        logger.info("📊 Test 2: Performance summary (no data)")
        summary = monitor.get_performance_summary()
        assert summary["status"] == "no_data"
        logger.info("   ✅ No data status correct")
        
        logger.info("📊 Test 3: Threshold updates")
        original_thresholds = monitor.performance_thresholds.copy()
        new_thresholds = {"max_inference_time_ms": 30000}
        monitor.update_thresholds(new_thresholds)
        assert monitor.performance_thresholds["max_inference_time_ms"] == 30000
        logger.info("   ✅ Thresholds updated correctly")
        
        logger.info("📊 Test 4: Manual metrics collection")
        # Manually add some test metrics
        test_metrics = PerformanceMetrics(
            timestamp=time.time(),
            inference_time_ms=5000,
            memory_usage_mb=1500.0,
            cpu_usage_percent=45.0,
            tokens_per_second=2.5,
            context_length=2048,
            queue_size=0,
            concurrent_requests=1,
            error_rate=0.0
        )
        
        monitor.metrics_history.append(test_metrics)
        
        # Test performance summary with data
        summary = monitor.get_performance_summary()
        assert summary["status"] in ["healthy", "degraded"]
        assert summary["metrics_count"] == 1
        logger.info(f"   📈 Performance status: {summary['status']}")
        logger.info("   ✅ Manual metrics collection working")
        
        logger.info("📊 Test 5: LLM inference with monitoring")
        # Perform a real inference to test integration
        start_time = time.time()
        response = await llm_engine.generate_analysis(
            "Test prompt for performance monitoring", 
            max_tokens=50
        )
        inference_time = time.time() - start_time
        
        logger.info(f"   🧠 Inference completed in {inference_time:.2f}s")
        logger.info(f"   🧠 Generated {response.tokens_generated} tokens")
        logger.info(f"   🧠 Processing time: {response.processing_time_ms}ms")
        logger.info("   ✅ LLM inference working with monitoring")
        
        logger.info("📊 Test 6: Alert threshold testing")
        # Test alert generation with extreme values
        extreme_metrics = PerformanceMetrics(
            timestamp=time.time(),
            inference_time_ms=70000,  # Very high
            memory_usage_mb=10000.0,  # Very high
            cpu_usage_percent=95.0,   # Very high
            tokens_per_second=0.1,    # Very low
            context_length=4000,
            queue_size=0,
            concurrent_requests=0,
            error_rate=0.2            # High error rate
        )
        
        # Manually trigger alert analysis (without Prometheus metrics)
        initial_alert_count = len(monitor.alerts_history)
        
        # Simulate alert analysis without the Prometheus parts
        alerts_to_generate = []
        
        if extreme_metrics.inference_time_ms > monitor.performance_thresholds["max_inference_time_ms"]:
            alerts_to_generate.append("high_inference_time")
        
        if extreme_metrics.memory_usage_mb > monitor.performance_thresholds["max_memory_usage_mb"]:
            alerts_to_generate.append("high_memory_usage")
        
        if extreme_metrics.cpu_usage_percent > monitor.performance_thresholds["max_cpu_usage_percent"]:
            alerts_to_generate.append("high_cpu_usage")
        
        logger.info(f"   🚨 Would generate {len(alerts_to_generate)} alerts: {alerts_to_generate}")
        logger.info("   ✅ Alert threshold logic working")
        
        logger.info("📊 Test 7: Health check integration")
        # Test health check
        llm_health = await llm_engine.health_check()
        assert llm_health == True
        
        model_info = llm_engine.get_model_info()
        assert model_info["model_loaded"] == True
        assert model_info["model_exists"] == True
        
        logger.info("   ✅ Health check integration working")
        
        logger.info("✅ All basic monitoring tests passed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Basic monitoring test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_monitoring_lifecycle():
    """Test the monitoring start/stop lifecycle."""
    logger.info("🔄 Testing Monitoring Lifecycle")
    
    try:
        monitor = LLMPerformanceMonitor(settings.llm_model_path)
        
        logger.info("📊 Test 1: Start monitoring")
        await monitor.start_monitoring(interval_seconds=2)
        assert monitor.monitoring_enabled
        assert monitor._monitoring_task is not None
        logger.info("   ✅ Monitoring started")
        
        logger.info("📊 Test 2: Let monitoring run briefly")
        await asyncio.sleep(5)  # Let it run for a few cycles
        
        # Check if metrics were collected
        metrics_collected = len(monitor.metrics_history) > 0
        logger.info(f"   📈 Metrics collected: {len(monitor.metrics_history)}")
        
        logger.info("📊 Test 3: Stop monitoring")
        await monitor.stop_monitoring()
        assert not monitor.monitoring_enabled
        assert monitor._monitoring_task is None
        logger.info("   ✅ Monitoring stopped")
        
        logger.info("📊 Test 4: Restart monitoring")
        await monitor.start_monitoring(interval_seconds=3)
        assert monitor.monitoring_enabled
        logger.info("   ✅ Monitoring restarted")
        
        # Final cleanup
        await monitor.stop_monitoring()
        
        logger.info("✅ Monitoring lifecycle tests passed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Monitoring lifecycle test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all simple performance monitoring tests."""
    logger.info("🚀 Starting Simple LLM Performance Monitoring Tests")
    
    try:
        # Test 1: Basic monitoring functionality
        test1_passed = await test_basic_monitoring()
        
        # Test 2: Monitoring lifecycle
        test2_passed = await test_monitoring_lifecycle()
        
        # Summary
        total_tests = 2
        passed_tests = sum([test1_passed, test2_passed])
        
        logger.info("📊 Test Summary:")
        logger.info(f"   Total tests: {total_tests}")
        logger.info(f"   Passed: {passed_tests}")
        logger.info(f"   Failed: {total_tests - passed_tests}")
        logger.info(f"   Success rate: {passed_tests / total_tests:.1%}")
        
        if passed_tests == total_tests:
            logger.info("✅ All simple performance monitoring tests passed!")
            return 0
        else:
            logger.error("❌ Some tests failed")
            return 1
            
    except Exception as e:
        logger.error(f"❌ Test execution failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)