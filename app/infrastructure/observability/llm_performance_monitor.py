"""LLM Performance Monitoring Service."""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from collections import deque, defaultdict

import psutil

from app.infrastructure.observability.metrics import MetricsCollector
from app.settings.config import settings

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetrics:
    """Performance metrics snapshot."""
    timestamp: datetime
    inference_time_ms: int
    memory_usage_mb: float
    cpu_usage_percent: float
    tokens_per_second: float
    context_length: int
    queue_size: int
    concurrent_requests: int
    error_rate: float


@dataclass
class PerformanceAlert:
    """Performance alert definition."""
    alert_type: str
    severity: str  # low, medium, high, critical
    message: str
    timestamp: datetime
    metrics: Dict
    threshold_exceeded: str


class LLMPerformanceMonitor:
    """Monitor LLM performance and generate alerts."""
    
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.metrics_history: deque = deque(maxlen=1000)  # Keep last 1000 metrics
        self.alerts_history: deque = deque(maxlen=100)    # Keep last 100 alerts
        self.performance_thresholds = {
            "max_inference_time_ms": 60000,      # 60 seconds
            "max_memory_usage_mb": 8192,         # 8GB
            "max_cpu_usage_percent": 90,         # 90%
            "min_tokens_per_second": 1.0,        # 1 token/second
            "max_queue_size": 10,                # 10 requests
            "max_concurrent_requests": 5,        # 5 concurrent
            "max_error_rate": 0.1                # 10% error rate
        }
        self.monitoring_enabled = False
        self.alert_cooldown = {}  # Prevent alert spam
        self.performance_baseline = None
        self._monitoring_task = None
        
        logger.info(
            "LLM Performance Monitor initialized",
            extra={
                "model_path": model_path,
                "thresholds": self.performance_thresholds
            }
        )
    
    async def start_monitoring(self, interval_seconds: int = 30):
        """Start continuous performance monitoring."""
        if self._monitoring_task is not None:
            logger.warning("Performance monitoring already running")
            return
        
        self.monitoring_enabled = True
        self._monitoring_task = asyncio.create_task(
            self._monitoring_loop(interval_seconds)
        )
        
        logger.info(
            "Started LLM performance monitoring",
            extra={"interval_seconds": interval_seconds}
        )
    
    async def stop_monitoring(self):
        """Stop performance monitoring."""
        self.monitoring_enabled = False
        
        if self._monitoring_task is not None:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
            self._monitoring_task = None
        
        logger.info("Stopped LLM performance monitoring")
    
    async def _monitoring_loop(self, interval_seconds: int):
        """Main monitoring loop."""
        while self.monitoring_enabled:
            try:
                await self._collect_and_analyze_metrics()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(
                    "Error in performance monitoring loop",
                    extra={"error": str(e)}
                )
                await asyncio.sleep(interval_seconds)
    
    async def _collect_and_analyze_metrics(self):
        """Collect current metrics and analyze for alerts."""
        try:
            # Get current system metrics
            process = psutil.Process()
            memory_info = process.memory_info()
            cpu_percent = process.cpu_percent()
            
            # Get LLM-specific metrics from Prometheus metrics
            # This would typically query the metrics registry
            current_metrics = PerformanceMetrics(
                timestamp=datetime.utcnow(),
                inference_time_ms=self._get_avg_inference_time(),
                memory_usage_mb=memory_info.rss / (1024 * 1024),
                cpu_usage_percent=cpu_percent,
                tokens_per_second=self._calculate_tokens_per_second(),
                context_length=self._get_avg_context_length(),
                queue_size=self._get_current_queue_size(),
                concurrent_requests=self._get_concurrent_requests(),
                error_rate=self._calculate_error_rate()
            )
            
            # Store metrics
            self.metrics_history.append(current_metrics)
            
            # Update Prometheus metrics
            self._update_performance_metrics(current_metrics)
            
            # Analyze for alerts
            await self._analyze_performance_alerts(current_metrics)
            
            # Update baseline if needed
            self._update_performance_baseline(current_metrics)
            
        except Exception as e:
            logger.error(
                "Failed to collect performance metrics",
                extra={"error": str(e)}
            )
    
    def _get_avg_inference_time(self) -> int:
        """Get average inference time from recent metrics."""
        if len(self.metrics_history) < 5:
            return 0
        
        recent_metrics = list(self.metrics_history)[-5:]
        return int(sum(m.inference_time_ms for m in recent_metrics) / len(recent_metrics))
    
    def _calculate_tokens_per_second(self) -> float:
        """Calculate tokens per second from recent metrics."""
        if len(self.metrics_history) < 2:
            return 0.0
        
        recent_metrics = list(self.metrics_history)[-10:]  # Last 10 measurements
        total_time = 0
        total_tokens = 0
        
        for metrics in recent_metrics:
            if metrics.inference_time_ms > 0:
                # Estimate tokens based on typical generation
                estimated_tokens = max(1, metrics.context_length // 10)  # Rough estimate
                total_tokens += estimated_tokens
                total_time += metrics.inference_time_ms
        
        if total_time > 0:
            return (total_tokens * 1000) / total_time  # Convert ms to seconds
        return 0.0
    
    def _get_avg_context_length(self) -> int:
        """Get average context length from recent metrics."""
        if len(self.metrics_history) < 5:
            return 0
        
        recent_metrics = list(self.metrics_history)[-5:]
        return int(sum(m.context_length for m in recent_metrics) / len(recent_metrics))
    
    def _get_current_queue_size(self) -> int:
        """Get current queue size (would integrate with actual queue)."""
        # This would integrate with the actual LLM request queue
        return 0
    
    def _get_concurrent_requests(self) -> int:
        """Get current concurrent requests (would integrate with actual counter)."""
        # This would integrate with the actual concurrent request counter
        return 0
    
    def _calculate_error_rate(self) -> float:
        """Calculate error rate from recent metrics."""
        if len(self.metrics_history) < 10:
            return 0.0
        
        # This would calculate based on actual error tracking
        # For now, return a placeholder
        return 0.0
    
    def _update_performance_metrics(self, metrics: PerformanceMetrics):
        """Update Prometheus metrics with performance data."""
        try:
            from prometheus_client import Gauge, CollectorRegistry, REGISTRY
            
            # Use existing metrics from the main metrics module
            from app.infrastructure.observability.metrics import (
                llm_model_memory_usage_bytes,
                llm_inference_duration_seconds,
                llm_concurrent_requests,
                llm_errors_total
            )
            
            # Update existing metrics
            llm_model_memory_usage_bytes.labels(
                model_path=self.model_path
            ).set(metrics.memory_usage_mb * 1024 * 1024)  # Convert to bytes
            
            # Create additional performance gauges if they don't exist
            try:
                # Try to get existing gauges first
                if not hasattr(self, '_performance_gauges'):
                    self._performance_gauges = {
                        'cpu_usage': Gauge(
                            'llm_performance_cpu_usage_percent',
                            'LLM process CPU usage percentage',
                            ['model_path'],
                            registry=REGISTRY
                        ),
                        'tokens_per_second': Gauge(
                            'llm_performance_tokens_per_second',
                            'LLM tokens generated per second',
                            ['model_path'],
                            registry=REGISTRY
                        ),
                        'error_rate': Gauge(
                            'llm_performance_error_rate',
                            'LLM error rate (0.0 to 1.0)',
                            ['model_path'],
                            registry=REGISTRY
                        )
                    }
                
                # Update gauge values
                self._performance_gauges['cpu_usage'].labels(
                    model_path=self.model_path
                ).set(metrics.cpu_usage_percent)
                
                self._performance_gauges['tokens_per_second'].labels(
                    model_path=self.model_path
                ).set(metrics.tokens_per_second)
                
                self._performance_gauges['error_rate'].labels(
                    model_path=self.model_path
                ).set(metrics.error_rate)
                
            except ValueError as e:
                # Metric already exists, just update it
                logger.debug(f"Performance metric already exists: {e}")
                
        except Exception as e:
            logger.warning(f"Failed to update performance metrics: {e}")
    
    async def _analyze_performance_alerts(self, metrics: PerformanceMetrics):
        """Analyze metrics for performance alerts."""
        alerts = []
        
        # Check inference time
        if metrics.inference_time_ms > self.performance_thresholds["max_inference_time_ms"]:
            alerts.append(PerformanceAlert(
                alert_type="high_inference_time",
                severity="high",
                message=f"LLM inference time ({metrics.inference_time_ms}ms) exceeds threshold ({self.performance_thresholds['max_inference_time_ms']}ms)",
                timestamp=metrics.timestamp,
                metrics={"inference_time_ms": metrics.inference_time_ms},
                threshold_exceeded="max_inference_time_ms"
            ))
        
        # Check memory usage
        if metrics.memory_usage_mb > self.performance_thresholds["max_memory_usage_mb"]:
            alerts.append(PerformanceAlert(
                alert_type="high_memory_usage",
                severity="critical",
                message=f"LLM memory usage ({metrics.memory_usage_mb:.1f}MB) exceeds threshold ({self.performance_thresholds['max_memory_usage_mb']}MB)",
                timestamp=metrics.timestamp,
                metrics={"memory_usage_mb": metrics.memory_usage_mb},
                threshold_exceeded="max_memory_usage_mb"
            ))
        
        # Check CPU usage
        if metrics.cpu_usage_percent > self.performance_thresholds["max_cpu_usage_percent"]:
            alerts.append(PerformanceAlert(
                alert_type="high_cpu_usage",
                severity="medium",
                message=f"LLM CPU usage ({metrics.cpu_usage_percent:.1f}%) exceeds threshold ({self.performance_thresholds['max_cpu_usage_percent']}%)",
                timestamp=metrics.timestamp,
                metrics={"cpu_usage_percent": metrics.cpu_usage_percent},
                threshold_exceeded="max_cpu_usage_percent"
            ))
        
        # Check tokens per second (performance degradation)
        if (metrics.tokens_per_second > 0 and 
            metrics.tokens_per_second < self.performance_thresholds["min_tokens_per_second"]):
            alerts.append(PerformanceAlert(
                alert_type="low_throughput",
                severity="medium",
                message=f"LLM throughput ({metrics.tokens_per_second:.2f} tokens/s) below threshold ({self.performance_thresholds['min_tokens_per_second']} tokens/s)",
                timestamp=metrics.timestamp,
                metrics={"tokens_per_second": metrics.tokens_per_second},
                threshold_exceeded="min_tokens_per_second"
            ))
        
        # Check error rate
        if metrics.error_rate > self.performance_thresholds["max_error_rate"]:
            alerts.append(PerformanceAlert(
                alert_type="high_error_rate",
                severity="high",
                message=f"LLM error rate ({metrics.error_rate:.1%}) exceeds threshold ({self.performance_thresholds['max_error_rate']:.1%})",
                timestamp=metrics.timestamp,
                metrics={"error_rate": metrics.error_rate},
                threshold_exceeded="max_error_rate"
            ))
        
        # Process alerts
        for alert in alerts:
            await self._process_alert(alert)
    
    async def _process_alert(self, alert: PerformanceAlert):
        """Process and potentially send an alert."""
        # Check cooldown to prevent spam
        cooldown_key = f"{alert.alert_type}_{alert.threshold_exceeded}"
        now = datetime.utcnow()
        
        if cooldown_key in self.alert_cooldown:
            last_alert_time = self.alert_cooldown[cooldown_key]
            if now - last_alert_time < timedelta(minutes=5):  # 5-minute cooldown
                return
        
        # Store alert
        self.alerts_history.append(alert)
        self.alert_cooldown[cooldown_key] = now
        
        # Log alert
        logger.warning(
            f"LLM Performance Alert: {alert.message}",
            extra={
                "alert_type": alert.alert_type,
                "severity": alert.severity,
                "metrics": alert.metrics,
                "model_path": self.model_path
            }
        )
        
        # Update alert metrics
        try:
            from prometheus_client import Counter, REGISTRY
            
            # Create alert counter if it doesn't exist
            if not hasattr(self, '_alert_counter'):
                self._alert_counter = Counter(
                    'llm_performance_alerts_total',
                    'Total number of LLM performance alerts',
                    ['model_path', 'alert_type', 'severity'],
                    registry=REGISTRY
                )
            
            self._alert_counter.labels(
                model_path=self.model_path,
                alert_type=alert.alert_type,
                severity=alert.severity
            ).inc()
            
        except ValueError as e:
            # Counter already exists, just use it
            logger.debug(f"Alert counter already exists: {e}")
        
        # Here you could integrate with external alerting systems
        # like Slack, email, PagerDuty, etc.
        await self._send_external_alert(alert)
    
    async def _send_external_alert(self, alert: PerformanceAlert):
        """Send alert to external systems (placeholder)."""
        # This would integrate with external alerting systems
        # For now, just log the alert
        logger.info(
            f"External alert would be sent: {alert.alert_type}",
            extra={"alert": alert}
        )
    
    def _update_performance_baseline(self, metrics: PerformanceMetrics):
        """Update performance baseline for comparison."""
        if self.performance_baseline is None:
            self.performance_baseline = metrics
        else:
            # Update baseline with exponential moving average
            alpha = 0.1  # Smoothing factor
            self.performance_baseline = PerformanceMetrics(
                timestamp=metrics.timestamp,
                inference_time_ms=int(
                    alpha * metrics.inference_time_ms + 
                    (1 - alpha) * self.performance_baseline.inference_time_ms
                ),
                memory_usage_mb=alpha * metrics.memory_usage_mb + (1 - alpha) * self.performance_baseline.memory_usage_mb,
                cpu_usage_percent=alpha * metrics.cpu_usage_percent + (1 - alpha) * self.performance_baseline.cpu_usage_percent,
                tokens_per_second=alpha * metrics.tokens_per_second + (1 - alpha) * self.performance_baseline.tokens_per_second,
                context_length=int(
                    alpha * metrics.context_length + 
                    (1 - alpha) * self.performance_baseline.context_length
                ),
                queue_size=metrics.queue_size,  # Current value
                concurrent_requests=metrics.concurrent_requests,  # Current value
                error_rate=alpha * metrics.error_rate + (1 - alpha) * self.performance_baseline.error_rate
            )
    
    def get_performance_summary(self) -> Dict:
        """Get performance summary for the last period."""
        if not self.metrics_history:
            return {"status": "no_data"}
        
        recent_metrics = list(self.metrics_history)[-10:]  # Last 10 measurements
        
        return {
            "status": "healthy" if len(self.alerts_history) == 0 else "degraded",
            "metrics_count": len(self.metrics_history),
            "recent_alerts": len([a for a in self.alerts_history if a.timestamp > datetime.utcnow() - timedelta(hours=1)]),
            "avg_inference_time_ms": sum(m.inference_time_ms for m in recent_metrics) / len(recent_metrics),
            "avg_memory_usage_mb": sum(m.memory_usage_mb for m in recent_metrics) / len(recent_metrics),
            "avg_cpu_usage_percent": sum(m.cpu_usage_percent for m in recent_metrics) / len(recent_metrics),
            "avg_tokens_per_second": sum(m.tokens_per_second for m in recent_metrics) / len(recent_metrics),
            "current_error_rate": recent_metrics[-1].error_rate if recent_metrics else 0.0,
            "baseline": self.performance_baseline.__dict__ if self.performance_baseline else None,
            "thresholds": self.performance_thresholds
        }
    
    def get_recent_alerts(self, hours: int = 24) -> List[PerformanceAlert]:
        """Get recent alerts within the specified time window."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        return [alert for alert in self.alerts_history if alert.timestamp > cutoff_time]
    
    def update_thresholds(self, new_thresholds: Dict):
        """Update performance thresholds."""
        self.performance_thresholds.update(new_thresholds)
        logger.info(
            "Updated LLM performance thresholds",
            extra={"new_thresholds": new_thresholds}
        )


# Global performance monitor instance
_performance_monitor: Optional[LLMPerformanceMonitor] = None


def get_llm_performance_monitor(model_path: str = None) -> LLMPerformanceMonitor:
    """Get or create global LLM performance monitor."""
    global _performance_monitor
    
    if _performance_monitor is None:
        model_path = model_path or settings.llm_model_path
        _performance_monitor = LLMPerformanceMonitor(model_path)
    
    return _performance_monitor


async def start_llm_performance_monitoring(interval_seconds: int = 30):
    """Start global LLM performance monitoring."""
    monitor = get_llm_performance_monitor()
    await monitor.start_monitoring(interval_seconds)


async def stop_llm_performance_monitoring():
    """Stop global LLM performance monitoring."""
    global _performance_monitor
    
    if _performance_monitor is not None:
        await _performance_monitor.stop_monitoring()
        _performance_monitor = None