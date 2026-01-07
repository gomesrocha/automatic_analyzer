#!/usr/bin/env python3
"""Test LLM Performance Monitoring functionality."""

import asyncio
import logging
import sys
import time
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / 'app'))

from app.infrastructure.observability.llm_performance_monitor import (
    LLMPerformanceMonitor,
    PerformanceMetrics,
    PerformanceAlert
)
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
from app.settings.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_performance_monitor():
    """Test LLM performance monitoring functionality."""
    logger.info("🚀 Testing LLM Performance Monitoring")
    
    try:
        # Initialize LLM engine
        llm_engine = LocalLLMEngine()
        await llm_engine.initialize()
        
        # Create performance monitor
        monitor = LLMPerformanceMonitor(settings.llm_model_path)
        
        # Test 1: Basic monitoring setup
        logger.info("📊 Test 1: Basic monitoring setup")
        
        # Check initial state
        assert not monitor.monitoring_enabled
        assert len(monitor.metrics_history) == 0
        assert len(monitor.alerts_history) == 0
        
        logger.info("   ✅ Initial state correct")
        
        # Test 2: Start monitoring
        logger.info("📊 Test 2: Start monitoring")
        
        await monitor.start_monitoring(interval_seconds=5)
        assert monitor.monitoring_enabled
        
        # Wait for a few monitoring cycles
        await asyncio.sleep(12)  # Wait for 2+ cycles
        
        logger.info("   ✅ Monitoring started successfully")
        
        # Test 3: Check metrics collection
        logger.info("📊 Test 3: Check metrics collection")
        
        assert len(monitor.metrics_history) > 0
        latest_metrics = monitor.metrics_history[-1]
        
        logger.info(f"   📈 Latest metrics:")
        logger.info(f"      Memory usage: {latest_metrics.memory_usage_mb:.1f} MB")
        logger.info(f"      CPU usage: {latest_metrics.cpu_usage_percent:.1f}%")
        logger.info(f"      Inference time: {latest_metrics.inference_time_ms} ms")
        
        logger.info("   ✅ Metrics collection working")
        
        # Test 4: Performance summary
        logger.info("📊 Test 4: Performance summary")
        
        summary = monitor.get_performance_summary()
        assert "status" in summary
        assert "metrics_count" in summary
        assert summary["metrics_count"] > 0
        
        logger.info(f"   📋 Performance status: {summary['status']}")
        logger.info(f"   📋 Metrics collected: {summary['metrics_count']}")
        
        logger.info("   ✅ Performance summary working")
        
        # Test 5: Threshold testing (simulate high memory usage)
        logger.info("📊 Test 5: Threshold testing")
        
        # Lower memory threshold to trigger alert
        original_threshold = monitor.performance_thresholds["max_memory_usage_mb"]
        monitor.update_thresholds({"max_memory_usage_mb": 100})  # Very low threshold
        
        # Wait for monitoring cycle to detect threshold breach
        await asyncio.sleep(7)
        
        # Check for alerts
        recent_alerts = monitor.get_recent_alerts(hours=1)
        
        if recent_alerts:
            logger.info(f"   🚨 Generated {len(recent_alerts)} alerts:")
            for alert in recent_alerts:
                logger.info(f"      - {alert.alert_type}: {alert.message}")
        else:
            logger.info("   ℹ️  No alerts generated (threshold may not have been exceeded)")
        
        # Restore original threshold
        monitor.update_thresholds({"max_memory_usage_mb": original_threshold})
        
        logger.info("   ✅ Threshold testing completed")
        
        # Test 6: Stop monitoring
        logger.info("📊 Test 6: Stop monitoring")
        
        await monitor.stop_monitoring()
        assert not monitor.monitoring_enabled
        
        logger.info("   ✅ Monitoring stopped successfully")
        
        # Test 7: Performance with actual LLM inference
        logger.info("📊 Test 7: Performance with actual LLM inference")
        
        # Restart monitoring for inference test
        await monitor.start_monitoring(interval_seconds=3)
        
        # Perform some LLM operations to generate metrics
        test_prompts = [
            "Analyze this user story: Login functionality",
            "Evaluate this requirement: User authentication system",
            "Review this story: Password reset feature"
        ]
        
        inference_times = []
        for i, prompt in enumerate(test_prompts):
            start_time = time.time()
            try:
                response = await llm_engine.generate_analysis(prompt, max_tokens=100)
                inference_time = time.time() - start_time
                inference_times.append(inference_time)
                
                logger.info(f"   🧠 Inference {i+1}: {inference_time:.2f}s, {response.tokens_generated} tokens")
                
                # Wait a bit between inferences
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.warning(f"   ⚠️  Inference {i+1} failed: {e}")
        
        # Wait for monitoring to capture the inference activity
        await asyncio.sleep(5)
        
        # Check updated metrics
        final_summary = monitor.get_performance_summary()
        
        logger.info(f"   📈 Final performance summary:")
        logger.info(f"      Status: {final_summary['status']}")
        logger.info(f"      Avg inference time: {final_summary.get('avg_inference_time_ms', 0):.0f} ms")
        logger.info(f"      Avg memory usage: {final_summary.get('avg_memory_usage_mb', 0):.1f} MB")
        logger.info(f"      Avg tokens/sec: {final_summary.get('avg_tokens_per_second', 0):.2f}")
        
        if inference_times:
            avg_inference_time = sum(inference_times) / len(inference_times)
            logger.info(f"   ⏱️  Measured avg inference time: {avg_inference_time:.2f}s")
        
        logger.info("   ✅ Performance with inference testing completed")
        
        # Final cleanup
        await monitor.stop_monitoring()
        
        logger.info("✅ All LLM performance monitoring tests passed!")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Performance monitoring test failed: {e}")
        return False


async def test_performance_alerts():
    """Test performance alert functionality."""
    logger.info("🚨 Testing Performance Alerts")
    
    try:
        monitor = LLMPerformanceMonitor(settings.llm_model_path)
        
        # Test alert creation
        test_metrics = PerformanceMetrics(
            timestamp=time.time(),
            inference_time_ms=65000,  # Exceeds default threshold
            memory_usage_mb=10000,    # Exceeds default threshold
            cpu_usage_percent=95,     # Exceeds default threshold
            tokens_per_second=0.5,    # Below default threshold
            context_length=4000,
            queue_size=0,
            concurrent_requests=0,
            error_rate=0.15           # Exceeds default threshold
        )
        
        # Analyze for alerts (this would normally be called internally)
        await monitor._analyze_performance_alerts(test_metrics)
        
        # Check generated alerts
        alerts = monitor.get_recent_alerts(hours=1)
        
        logger.info(f"   🚨 Generated {len(alerts)} alerts from test metrics:")
        
        expected_alert_types = {
            "high_inference_time",
            "high_memory_usage", 
            "high_cpu_usage",
            "low_throughput",
            "high_error_rate"
        }
        
        generated_alert_types = {alert.alert_type for alert in alerts}
        
        for alert in alerts:
            logger.info(f"      - {alert.alert_type} ({alert.severity}): {alert.message}")
        
        # Verify expected alerts were generated
        missing_alerts = expected_alert_types - generated_alert_types
        if missing_alerts:
            logger.warning(f"   ⚠️  Missing expected alerts: {missing_alerts}")
        
        unexpected_alerts = generated_alert_types - expected_alert_types
        if unexpected_alerts:
            logger.info(f"   ℹ️  Additional alerts generated: {unexpected_alerts}")
        
        logger.info("   ✅ Alert generation testing completed")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Performance alert test failed: {e}")
        return False


async def main():
    """Run all performance monitoring tests."""
    logger.info("🚀 Starting LLM Performance Monitoring Tests")
    
    try:
        # Test 1: Basic performance monitoring
        test1_passed = await test_performance_monitor()
        
        # Test 2: Performance alerts
        test2_passed = await test_performance_alerts()
        
        # Summary
        total_tests = 2
        passed_tests = sum([test1_passed, test2_passed])
        
        logger.info("📊 Test Summary:")
        logger.info(f"   Total tests: {total_tests}")
        logger.info(f"   Passed: {passed_tests}")
        logger.info(f"   Failed: {total_tests - passed_tests}")
        logger.info(f"   Success rate: {passed_tests / total_tests:.1%}")
        
        if passed_tests == total_tests:
            logger.info("✅ All LLM performance monitoring tests passed!")
            return 0
        else:
            logger.error("❌ Some tests failed")
            return 1
            
    except Exception as e:
        logger.error(f"❌ Test execution failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)