"""Monitoring and observability for incremental sync operations."""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from contextlib import asynccontextmanager

from app.domain.sync_entities import SyncHistory, SyncStatus, SyncType
from app.infrastructure.observability.metrics import MetricsCollector

logger = logging.getLogger(__name__)


@dataclass
class SyncMetrics:
    """Metrics for sync operations."""
    sync_id: str
    project_id: int
    sync_type: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    total_items: int = 0
    processed_items: int = 0
    new_items: int = 0
    updated_items: int = 0
    unchanged_items: int = 0
    error_items: int = 0
    items_per_second: float = 0.0
    api_calls: int = 0
    avg_response_time_ms: float = 0.0
    cache_hit_rate: float = 0.0
    memory_usage_mb: float = 0.0
    error_rate: float = 0.0
    change_detection_accuracy: float = 0.0


@dataclass
class SyncPerformanceMetrics:
    """Performance metrics for sync operations."""
    total_syncs: int
    successful_syncs: int
    failed_syncs: int
    avg_duration_seconds: float
    avg_items_per_second: float
    avg_api_calls_per_sync: float
    avg_cache_hit_rate: float
    success_rate: float
    error_rate: float
    change_detection_accuracy: float


class SyncMonitor:
    """Monitor and collect metrics for sync operations."""
    
    def __init__(self):
        self.active_syncs: Dict[str, SyncMetrics] = {}
        self.completed_syncs: List[SyncMetrics] = []
        self.max_completed_history = 1000  # Keep last 1000 completed syncs
    
    @asynccontextmanager
    async def monitor_sync(
        self,
        sync_id: str,
        project_id: int,
        sync_type: SyncType,
        total_items: int = 0
    ):
        """
        Context manager to monitor a sync operation.
        
        Usage:
            async with sync_monitor.monitor_sync("sync_123", 1, SyncType.INCREMENTAL) as metrics:
                # Perform sync operations
                metrics.processed_items += 1
        """
        # Create metrics object
        metrics = SyncMetrics(
            sync_id=sync_id,
            project_id=project_id,
            sync_type=sync_type.value,
            status=SyncStatus.RUNNING.value,
            started_at=datetime.utcnow(),
            total_items=total_items
        )
        
        # Add to active syncs
        self.active_syncs[sync_id] = metrics
        
        # Record sync start
        MetricsCollector.record_sync_started(project_id, sync_type.value)
        
        start_time = time.time()
        
        try:
            logger.info(
                f"Started monitoring sync {sync_id}",
                extra={
                    "sync_id": sync_id,
                    "project_id": project_id,
                    "sync_type": sync_type.value,
                    "total_items": total_items
                }
            )
            
            yield metrics
            
            # Sync completed successfully
            end_time = time.time()
            metrics.completed_at = datetime.utcnow()
            metrics.duration_seconds = end_time - start_time
            metrics.status = SyncStatus.COMPLETED.value
            
            # Calculate performance metrics
            if metrics.duration_seconds > 0:
                metrics.items_per_second = metrics.processed_items / metrics.duration_seconds
            
            if metrics.total_items > 0:
                metrics.error_rate = metrics.error_items / metrics.total_items
            
            # Record completion metrics
            MetricsCollector.record_sync_completed(
                project_id, 
                sync_type.value, 
                metrics.duration_seconds,
                metrics.processed_items,
                metrics.error_items
            )
            
            logger.info(
                f"Sync {sync_id} completed successfully",
                extra={
                    "sync_id": sync_id,
                    "duration_seconds": metrics.duration_seconds,
                    "processed_items": metrics.processed_items,
                    "items_per_second": metrics.items_per_second,
                    "error_rate": metrics.error_rate
                }
            )
            
        except Exception as e:
            # Sync failed
            end_time = time.time()
            metrics.completed_at = datetime.utcnow()
            metrics.duration_seconds = end_time - start_time
            metrics.status = SyncStatus.FAILED.value
            
            # Record failure
            MetricsCollector.record_sync_failed(project_id, sync_type.value, str(e))
            
            logger.error(
                f"Sync {sync_id} failed",
                extra={
                    "sync_id": sync_id,
                    "error": str(e),
                    "duration_seconds": metrics.duration_seconds,
                    "processed_items": metrics.processed_items
                }
            )
            
            raise
            
        finally:
            # Move from active to completed
            if sync_id in self.active_syncs:
                completed_metrics = self.active_syncs.pop(sync_id)
                self.completed_syncs.append(completed_metrics)
                
                # Keep only recent completed syncs
                if len(self.completed_syncs) > self.max_completed_history:
                    self.completed_syncs = self.completed_syncs[-self.max_completed_history:]
    
    def update_sync_progress(
        self,
        sync_id: str,
        processed_items: Optional[int] = None,
        new_items: Optional[int] = None,
        updated_items: Optional[int] = None,
        unchanged_items: Optional[int] = None,
        error_items: Optional[int] = None
    ):
        """Update progress for an active sync."""
        if sync_id not in self.active_syncs:
            logger.warning(f"Attempted to update progress for unknown sync {sync_id}")
            return
        
        metrics = self.active_syncs[sync_id]
        
        if processed_items is not None:
            metrics.processed_items = processed_items
        if new_items is not None:
            metrics.new_items = new_items
        if updated_items is not None:
            metrics.updated_items = updated_items
        if unchanged_items is not None:
            metrics.unchanged_items = unchanged_items
        if error_items is not None:
            metrics.error_items = error_items
        
        # Calculate current performance
        if metrics.started_at:
            elapsed = (datetime.utcnow() - metrics.started_at).total_seconds()
            if elapsed > 0:
                metrics.items_per_second = metrics.processed_items / elapsed
    
    def update_sync_api_metrics(
        self,
        sync_id: str,
        api_calls: Optional[int] = None,
        avg_response_time_ms: Optional[float] = None,
        cache_hit_rate: Optional[float] = None
    ):
        """Update API-related metrics for a sync."""
        if sync_id not in self.active_syncs:
            return
        
        metrics = self.active_syncs[sync_id]
        
        if api_calls is not None:
            metrics.api_calls = api_calls
        if avg_response_time_ms is not None:
            metrics.avg_response_time_ms = avg_response_time_ms
        if cache_hit_rate is not None:
            metrics.cache_hit_rate = cache_hit_rate
    
    def update_sync_change_detection(
        self,
        sync_id: str,
        change_detection_accuracy: float
    ):
        """Update change detection accuracy for a sync."""
        if sync_id not in self.active_syncs:
            return
        
        metrics = self.active_syncs[sync_id]
        metrics.change_detection_accuracy = change_detection_accuracy
    
    def get_active_syncs(self) -> List[SyncMetrics]:
        """Get all currently active syncs."""
        return list(self.active_syncs.values())
    
    def get_sync_metrics(self, sync_id: str) -> Optional[SyncMetrics]:
        """Get metrics for a specific sync (active or completed)."""
        # Check active syncs first
        if sync_id in self.active_syncs:
            return self.active_syncs[sync_id]
        
        # Check completed syncs
        for metrics in self.completed_syncs:
            if metrics.sync_id == sync_id:
                return metrics
        
        return None
    
    def get_project_sync_history(
        self,
        project_id: int,
        limit: int = 50,
        sync_type: Optional[SyncType] = None
    ) -> List[SyncMetrics]:
        """Get sync history for a project."""
        # Filter completed syncs for the project
        project_syncs = [
            metrics for metrics in self.completed_syncs
            if metrics.project_id == project_id
        ]
        
        # Filter by sync type if specified
        if sync_type:
            project_syncs = [
                metrics for metrics in project_syncs
                if metrics.sync_type == sync_type.value
            ]
        
        # Sort by start time (most recent first) and limit
        project_syncs.sort(key=lambda x: x.started_at, reverse=True)
        return project_syncs[:limit]
    
    def get_sync_performance_metrics(
        self,
        project_id: Optional[int] = None,
        sync_type: Optional[SyncType] = None,
        hours: int = 24
    ) -> SyncPerformanceMetrics:
        """Get aggregated performance metrics for syncs."""
        # Filter syncs by criteria
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        filtered_syncs = [
            metrics for metrics in self.completed_syncs
            if metrics.started_at >= cutoff_time
        ]
        
        if project_id:
            filtered_syncs = [
                metrics for metrics in filtered_syncs
                if metrics.project_id == project_id
            ]
        
        if sync_type:
            filtered_syncs = [
                metrics for metrics in filtered_syncs
                if metrics.sync_type == sync_type.value
            ]
        
        if not filtered_syncs:
            return SyncPerformanceMetrics(
                total_syncs=0,
                successful_syncs=0,
                failed_syncs=0,
                avg_duration_seconds=0.0,
                avg_items_per_second=0.0,
                avg_api_calls_per_sync=0.0,
                avg_cache_hit_rate=0.0,
                success_rate=0.0,
                error_rate=0.0,
                change_detection_accuracy=0.0
            )
        
        # Calculate aggregated metrics
        total_syncs = len(filtered_syncs)
        successful_syncs = len([s for s in filtered_syncs if s.status == SyncStatus.COMPLETED.value])
        failed_syncs = len([s for s in filtered_syncs if s.status == SyncStatus.FAILED.value])
        
        # Calculate averages for completed syncs only
        completed_syncs = [s for s in filtered_syncs if s.duration_seconds is not None]
        
        if completed_syncs:
            avg_duration = sum(s.duration_seconds for s in completed_syncs) / len(completed_syncs)
            avg_items_per_second = sum(s.items_per_second for s in completed_syncs) / len(completed_syncs)
            avg_api_calls = sum(s.api_calls for s in completed_syncs) / len(completed_syncs)
            avg_cache_hit_rate = sum(s.cache_hit_rate for s in completed_syncs) / len(completed_syncs)
            
            # Calculate change detection accuracy (only for syncs that have this metric)
            syncs_with_accuracy = [s for s in completed_syncs if s.change_detection_accuracy > 0]
            if syncs_with_accuracy:
                avg_change_detection_accuracy = sum(s.change_detection_accuracy for s in syncs_with_accuracy) / len(syncs_with_accuracy)
            else:
                avg_change_detection_accuracy = 0.0
        else:
            avg_duration = 0.0
            avg_items_per_second = 0.0
            avg_api_calls = 0.0
            avg_cache_hit_rate = 0.0
            avg_change_detection_accuracy = 0.0
        
        success_rate = successful_syncs / total_syncs if total_syncs > 0 else 0.0
        
        # Calculate overall error rate
        total_items = sum(s.total_items for s in completed_syncs)
        total_errors = sum(s.error_items for s in completed_syncs)
        error_rate = total_errors / total_items if total_items > 0 else 0.0
        
        return SyncPerformanceMetrics(
            total_syncs=total_syncs,
            successful_syncs=successful_syncs,
            failed_syncs=failed_syncs,
            avg_duration_seconds=avg_duration,
            avg_items_per_second=avg_items_per_second,
            avg_api_calls_per_sync=avg_api_calls,
            avg_cache_hit_rate=avg_cache_hit_rate,
            success_rate=success_rate,
            error_rate=error_rate,
            change_detection_accuracy=avg_change_detection_accuracy
        )
    
    def get_sync_efficiency_report(self, project_id: int, days: int = 7) -> Dict[str, Any]:
        """Generate a comprehensive sync efficiency report for a project."""
        # Get metrics for different time periods
        performance_24h = self.get_sync_performance_metrics(project_id, hours=24)
        performance_7d = self.get_sync_performance_metrics(project_id, hours=24*days)
        
        # Get incremental vs full sync comparison
        incremental_metrics = self.get_sync_performance_metrics(
            project_id, SyncType.INCREMENTAL, hours=24*days
        )
        full_metrics = self.get_sync_performance_metrics(
            project_id, SyncType.FULL, hours=24*days
        )
        
        # Calculate efficiency gains
        efficiency_gain = 0.0
        if full_metrics.avg_duration_seconds > 0 and incremental_metrics.avg_duration_seconds > 0:
            efficiency_gain = (
                (full_metrics.avg_duration_seconds - incremental_metrics.avg_duration_seconds) /
                full_metrics.avg_duration_seconds * 100
            )
        
        # Get recent sync history
        recent_syncs = self.get_project_sync_history(project_id, limit=20)
        
        # Identify trends
        trends = self._analyze_sync_trends(recent_syncs)
        
        return {
            "project_id": project_id,
            "report_period_days": days,
            "performance_24h": asdict(performance_24h),
            "performance_7d": asdict(performance_7d),
            "sync_type_comparison": {
                "incremental": asdict(incremental_metrics),
                "full": asdict(full_metrics),
                "efficiency_gain_percentage": efficiency_gain
            },
            "trends": trends,
            "recent_syncs": [asdict(sync) for sync in recent_syncs[:10]],
            "recommendations": self._generate_sync_recommendations(
                performance_7d, incremental_metrics, full_metrics
            ),
            "generated_at": datetime.utcnow().isoformat()
        }
    
    def _analyze_sync_trends(self, syncs: List[SyncMetrics]) -> Dict[str, Any]:
        """Analyze trends in sync performance."""
        if len(syncs) < 2:
            return {"trend": "insufficient_data"}
        
        # Sort by start time
        sorted_syncs = sorted(syncs, key=lambda x: x.started_at)
        
        # Calculate trend in duration
        durations = [s.duration_seconds for s in sorted_syncs if s.duration_seconds is not None]
        if len(durations) >= 2:
            duration_trend = "improving" if durations[-1] < durations[0] else "degrading"
        else:
            duration_trend = "stable"
        
        # Calculate trend in success rate
        recent_success_rate = len([s for s in sorted_syncs[-5:] if s.status == SyncStatus.COMPLETED.value]) / min(5, len(sorted_syncs))
        older_success_rate = len([s for s in sorted_syncs[:5] if s.status == SyncStatus.COMPLETED.value]) / min(5, len(sorted_syncs))
        
        if recent_success_rate > older_success_rate:
            success_trend = "improving"
        elif recent_success_rate < older_success_rate:
            success_trend = "degrading"
        else:
            success_trend = "stable"
        
        return {
            "duration_trend": duration_trend,
            "success_rate_trend": success_trend,
            "recent_success_rate": recent_success_rate,
            "total_syncs_analyzed": len(syncs)
        }
    
    def _generate_sync_recommendations(
        self,
        overall_metrics: SyncPerformanceMetrics,
        incremental_metrics: SyncPerformanceMetrics,
        full_metrics: SyncPerformanceMetrics
    ) -> List[str]:
        """Generate recommendations based on sync performance."""
        recommendations = []
        
        # Success rate recommendations
        if overall_metrics.success_rate < 0.9:
            recommendations.append("Success rate is below 90%. Review error logs and improve error handling.")
        
        # Performance recommendations
        if incremental_metrics.avg_duration_seconds > full_metrics.avg_duration_seconds * 0.5:
            recommendations.append("Incremental syncs are taking longer than expected. Review change detection logic.")
        
        # API efficiency recommendations
        if overall_metrics.avg_cache_hit_rate < 0.5:
            recommendations.append("Cache hit rate is low. Consider improving caching strategy.")
        
        if overall_metrics.avg_api_calls_per_sync > 100:
            recommendations.append("High number of API calls per sync. Consider batch processing optimization.")
        
        # Change detection recommendations
        if overall_metrics.change_detection_accuracy < 0.8:
            recommendations.append("Change detection accuracy is low. Review change detection sensitivity settings.")
        
        # Error rate recommendations
        if overall_metrics.error_rate > 0.05:
            recommendations.append("Error rate is above 5%. Investigate common error patterns and improve resilience.")
        
        if not recommendations:
            recommendations.append("Sync performance is healthy. Continue monitoring for any degradation.")
        
        return recommendations


# Global sync monitor instance
sync_monitor = SyncMonitor()