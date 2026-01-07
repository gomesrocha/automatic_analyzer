"""Quality Evolution Monitoring Service for tracking quality trends and patterns."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import statistics

from app.infrastructure.observability.metrics import MetricsCollector
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    StoryRepository,
    ProjectRepository,
    FeatureRepository
)

logger = logging.getLogger(__name__)


@dataclass
class QualityTrend:
    """Quality trend data for a story or feature."""
    story_id: int
    feature_id: Optional[int]
    scores: List[int]
    timestamps: List[datetime]
    trend_slope: float
    volatility: float
    improvement_count: int
    regression_count: int
    last_analysis_date: Optional[datetime]


@dataclass
class QualityEvolutionSummary:
    """Summary of quality evolution for a project."""
    project_id: int
    total_stories: int
    analyzed_stories: int
    improvement_rate_daily: float
    regression_rate_daily: float
    improvement_rate_weekly: float
    regression_rate_weekly: float
    improvement_rate_monthly: float
    regression_rate_monthly: float
    most_improved_stories: List[Tuple[int, float]]  # (story_id, improvement_score)
    most_regressed_stories: List[Tuple[int, float]]  # (story_id, regression_score)
    quality_consistency_score: float
    average_analysis_frequency: float
    stagnant_stories_count: int


class QualityEvolutionMonitor:
    """Service for monitoring quality evolution and trends."""
    
    def __init__(
        self,
        analysis_repository: AnalysisRepository,
        story_repository: StoryRepository,
        project_repository: ProjectRepository,
        feature_repository: FeatureRepository
    ):
        self.analysis_repository = analysis_repository
        self.story_repository = story_repository
        self.project_repository = project_repository
        self.feature_repository = feature_repository
    
    async def update_quality_metrics(self, project_id: int) -> QualityEvolutionSummary:
        """Update all quality evolution metrics for a project."""
        logger.info(f"Updating quality evolution metrics for project {project_id}")
        
        # Get all stories for the project
        stories = await self.story_repository.get_by_project(project_id)
        
        # Get quality trends for all stories
        quality_trends = []
        for story in stories:
            trend = await self._calculate_story_quality_trend(story.id)
            if trend:
                quality_trends.append(trend)
        
        # Calculate project-level metrics
        summary = await self._calculate_project_summary(project_id, stories, quality_trends)
        
        # Update Prometheus metrics
        await self._update_prometheus_metrics(project_id, summary, quality_trends)
        
        # Check for quality alerts
        await self._check_quality_alerts(project_id, summary, quality_trends)
        
        logger.info(f"Quality metrics updated for project {project_id}: "
                   f"{summary.analyzed_stories}/{summary.total_stories} stories analyzed")
        
        return summary
    
    async def _calculate_story_quality_trend(self, story_id: int) -> Optional[QualityTrend]:
        """Calculate quality trend for a single story."""
        # Get all analyses for the story, ordered by date
        analyses = await self.analysis_repository.get_by_story(story_id)
        
        if len(analyses) < 2:
            return None
        
        # Extract scores and timestamps
        scores = []
        timestamps = []
        
        for analysis in analyses:
            if analysis.overall_score is not None:
                scores.append(analysis.overall_score)
                timestamps.append(analysis.created_at)
        
        if len(scores) < 2:
            return None
        
        # Calculate trend slope using linear regression
        trend_slope = self._calculate_trend_slope(scores, timestamps)
        
        # Calculate volatility (standard deviation of scores)
        volatility = statistics.stdev(scores) if len(scores) > 1 else 0.0
        
        # Count improvements and regressions
        improvement_count = 0
        regression_count = 0
        
        for i in range(1, len(scores)):
            if scores[i] > scores[i-1]:
                improvement_count += 1
            elif scores[i] < scores[i-1]:
                regression_count += 1
        
        # Get story feature
        story = await self.story_repository.get_by_id(story_id)
        feature_id = story.feature_id if story else None
        
        return QualityTrend(
            story_id=story_id,
            feature_id=feature_id,
            scores=scores,
            timestamps=timestamps,
            trend_slope=trend_slope,
            volatility=volatility,
            improvement_count=improvement_count,
            regression_count=regression_count,
            last_analysis_date=timestamps[-1] if timestamps else None
        )
    
    def _calculate_trend_slope(self, scores: List[int], timestamps: List[datetime]) -> float:
        """Calculate trend slope using simple linear regression."""
        if len(scores) < 2:
            return 0.0
        
        # Convert timestamps to numeric values (days since first analysis)
        base_time = timestamps[0]
        x_values = [(ts - base_time).total_seconds() / 86400 for ts in timestamps]  # days
        y_values = scores
        
        n = len(x_values)
        sum_x = sum(x_values)
        sum_y = sum(y_values)
        sum_xy = sum(x * y for x, y in zip(x_values, y_values))
        sum_x2 = sum(x * x for x in x_values)
        
        # Calculate slope: (n*Σxy - Σx*Σy) / (n*Σx² - (Σx)²)
        denominator = n * sum_x2 - sum_x * sum_x
        if denominator == 0:
            return 0.0
        
        slope = (n * sum_xy - sum_x * sum_y) / denominator
        return slope
    
    async def _calculate_project_summary(
        self, 
        project_id: int, 
        stories: List, 
        quality_trends: List[QualityTrend]
    ) -> QualityEvolutionSummary:
        """Calculate project-level quality evolution summary."""
        total_stories = len(stories)
        analyzed_stories = len(quality_trends)
        
        if not quality_trends:
            return QualityEvolutionSummary(
                project_id=project_id,
                total_stories=total_stories,
                analyzed_stories=0,
                improvement_rate_daily=0.0,
                regression_rate_daily=0.0,
                improvement_rate_weekly=0.0,
                regression_rate_weekly=0.0,
                improvement_rate_monthly=0.0,
                regression_rate_monthly=0.0,
                most_improved_stories=[],
                most_regressed_stories=[],
                quality_consistency_score=0.0,
                average_analysis_frequency=0.0,
                stagnant_stories_count=0
            )
        
        # Calculate improvement/regression rates for different time windows
        now = datetime.utcnow()
        
        daily_improvements, daily_regressions = self._count_changes_in_window(
            quality_trends, now - timedelta(days=1), now
        )
        weekly_improvements, weekly_regressions = self._count_changes_in_window(
            quality_trends, now - timedelta(days=7), now
        )
        monthly_improvements, monthly_regressions = self._count_changes_in_window(
            quality_trends, now - timedelta(days=30), now
        )
        
        # Calculate rates (changes per story per day)
        improvement_rate_daily = daily_improvements / max(analyzed_stories, 1)
        regression_rate_daily = daily_regressions / max(analyzed_stories, 1)
        improvement_rate_weekly = weekly_improvements / max(analyzed_stories * 7, 1)
        regression_rate_weekly = weekly_regressions / max(analyzed_stories * 7, 1)
        improvement_rate_monthly = monthly_improvements / max(analyzed_stories * 30, 1)
        regression_rate_monthly = monthly_regressions / max(analyzed_stories * 30, 1)
        
        # Find most improved and regressed stories
        most_improved = sorted(
            [(trend.story_id, trend.trend_slope) for trend in quality_trends],
            key=lambda x: x[1],
            reverse=True
        )[:10]
        
        most_regressed = sorted(
            [(trend.story_id, trend.trend_slope) for trend in quality_trends],
            key=lambda x: x[1]
        )[:10]
        
        # Calculate quality consistency (inverse of average volatility)
        avg_volatility = statistics.mean([trend.volatility for trend in quality_trends])
        quality_consistency_score = max(0.0, 5.0 - avg_volatility)  # Scale 0-5
        
        # Calculate average analysis frequency
        total_analyses = sum(len(trend.scores) for trend in quality_trends)
        average_analysis_frequency = total_analyses / max(analyzed_stories, 1)
        
        # Count stagnant stories (no analysis in last 30 days)
        stagnant_count = sum(
            1 for trend in quality_trends
            if trend.last_analysis_date and 
            (now - trend.last_analysis_date).days > 30
        )
        
        return QualityEvolutionSummary(
            project_id=project_id,
            total_stories=total_stories,
            analyzed_stories=analyzed_stories,
            improvement_rate_daily=improvement_rate_daily,
            regression_rate_daily=regression_rate_daily,
            improvement_rate_weekly=improvement_rate_weekly,
            regression_rate_weekly=regression_rate_weekly,
            improvement_rate_monthly=improvement_rate_monthly,
            regression_rate_monthly=regression_rate_monthly,
            most_improved_stories=most_improved,
            most_regressed_stories=most_regressed,
            quality_consistency_score=quality_consistency_score,
            average_analysis_frequency=average_analysis_frequency,
            stagnant_stories_count=stagnant_count
        )
    
    def _count_changes_in_window(
        self, 
        quality_trends: List[QualityTrend], 
        start_time: datetime, 
        end_time: datetime
    ) -> Tuple[int, int]:
        """Count improvements and regressions in a time window."""
        improvements = 0
        regressions = 0
        
        for trend in quality_trends:
            for i, timestamp in enumerate(trend.timestamps[1:], 1):
                if start_time <= timestamp <= end_time:
                    current_score = trend.scores[i]
                    previous_score = trend.scores[i-1]
                    
                    if current_score > previous_score:
                        improvements += 1
                    elif current_score < previous_score:
                        regressions += 1
        
        return improvements, regressions
    
    async def _update_prometheus_metrics(
        self, 
        project_id: int, 
        summary: QualityEvolutionSummary, 
        quality_trends: List[QualityTrend]
    ):
        """Update Prometheus metrics with calculated values."""
        project_id_str = str(project_id)
        
        # Update improvement/regression rates
        MetricsCollector.set_quality_improvement_rate(project_id_str, "daily", summary.improvement_rate_daily)
        MetricsCollector.set_quality_improvement_rate(project_id_str, "weekly", summary.improvement_rate_weekly)
        MetricsCollector.set_quality_improvement_rate(project_id_str, "monthly", summary.improvement_rate_monthly)
        
        MetricsCollector.set_quality_regression_rate(project_id_str, "daily", summary.regression_rate_daily)
        MetricsCollector.set_quality_regression_rate(project_id_str, "weekly", summary.regression_rate_weekly)
        MetricsCollector.set_quality_regression_rate(project_id_str, "monthly", summary.regression_rate_monthly)
        
        # Update quality consistency
        MetricsCollector.set_quality_consistency_score(project_id_str, summary.quality_consistency_score)
        
        # Update story counts by improvement/regression thresholds
        improved_1_plus = len([s for s, slope in summary.most_improved_stories if slope >= 0.1])
        improved_2_plus = len([s for s, slope in summary.most_improved_stories if slope >= 0.2])
        improved_3_plus = len([s for s, slope in summary.most_improved_stories if slope >= 0.3])
        
        MetricsCollector.set_most_improved_stories_count(project_id_str, "1", improved_1_plus)
        MetricsCollector.set_most_improved_stories_count(project_id_str, "2", improved_2_plus)
        MetricsCollector.set_most_improved_stories_count(project_id_str, "3", improved_3_plus)
        
        regressed_1_plus = len([s for s, slope in summary.most_regressed_stories if slope <= -0.1])
        regressed_2_plus = len([s for s, slope in summary.most_regressed_stories if slope <= -0.2])
        regressed_3_plus = len([s for s, slope in summary.most_regressed_stories if slope <= -0.3])
        
        MetricsCollector.set_most_regressed_stories_count(project_id_str, "1", regressed_1_plus)
        MetricsCollector.set_most_regressed_stories_count(project_id_str, "2", regressed_2_plus)
        MetricsCollector.set_most_regressed_stories_count(project_id_str, "3", regressed_3_plus)
        
        # Update individual story metrics
        for trend in quality_trends:
            story_id_str = str(trend.story_id)
            
            # Record current score distribution
            if trend.scores:
                MetricsCollector.record_quality_score_distribution(project_id_str, trend.scores[-1])
            
            # Record analysis frequency
            MetricsCollector.record_analysis_frequency(project_id_str, len(trend.scores))
            
            # Set trend slope for feature
            if trend.feature_id:
                MetricsCollector.set_quality_trend_slope(project_id_str, str(trend.feature_id), trend.trend_slope)
            
            # Set volatility
            MetricsCollector.set_quality_volatility_score(project_id_str, story_id_str, trend.volatility)
        
        # Update recent analysis counts
        now = datetime.utcnow()
        recent_1h = len([t for t in quality_trends if t.last_analysis_date and (now - t.last_analysis_date).total_seconds() < 3600])
        recent_24h = len([t for t in quality_trends if t.last_analysis_date and (now - t.last_analysis_date).total_seconds() < 86400])
        recent_7d = len([t for t in quality_trends if t.last_analysis_date and (now - t.last_analysis_date).days < 7])
        recent_30d = len([t for t in quality_trends if t.last_analysis_date and (now - t.last_analysis_date).days < 30])
        
        MetricsCollector.set_stories_analyzed_recently(project_id_str, "1h", recent_1h)
        MetricsCollector.set_stories_analyzed_recently(project_id_str, "24h", recent_24h)
        MetricsCollector.set_stories_analyzed_recently(project_id_str, "7d", recent_7d)
        MetricsCollector.set_stories_analyzed_recently(project_id_str, "30d", recent_30d)
    
    async def _check_quality_alerts(
        self, 
        project_id: int, 
        summary: QualityEvolutionSummary, 
        quality_trends: List[QualityTrend]
    ):
        """Check for quality alerts and trigger them if necessary."""
        project_id_str = str(project_id)
        
        # Alert for significant regression rate
        if summary.regression_rate_daily > 0.1:  # More than 10% of stories regressing daily
            MetricsCollector.record_quality_alert(project_id_str, "significant_regression")
            logger.warning(f"Quality alert: Significant regression rate in project {project_id}: {summary.regression_rate_daily:.2%}")
        
        # Alert for mass improvement (might indicate data issues)
        if summary.improvement_rate_daily > 0.5:  # More than 50% of stories improving daily
            MetricsCollector.record_quality_alert(project_id_str, "mass_improvement")
            logger.info(f"Quality alert: Mass improvement in project {project_id}: {summary.improvement_rate_daily:.2%}")
        
        # Alert for stagnation (many stories not analyzed recently)
        stagnation_rate = summary.stagnant_stories_count / max(summary.total_stories, 1)
        if stagnation_rate > 0.3:  # More than 30% of stories stagnant
            MetricsCollector.record_quality_alert(project_id_str, "stagnation")
            logger.warning(f"Quality alert: High stagnation rate in project {project_id}: {stagnation_rate:.2%}")
    
    async def record_analysis_event(
        self, 
        project_id: int, 
        story_id: int, 
        old_score: Optional[int], 
        new_score: Optional[int],
        trigger_reason: str = "unknown"
    ):
        """Record an analysis event and update related metrics."""
        project_id_str = str(project_id)
        story_id_str = str(story_id)
        
        # Record the score change
        MetricsCollector.record_quality_score_change(project_id_str, story_id_str, old_score, new_score)
        
        # Record reanalysis trigger reason
        MetricsCollector.record_reanalysis_trigger(project_id_str, trigger_reason)
        
        # If this is a significant change, log it
        if old_score is not None and new_score is not None:
            delta = abs(new_score - old_score)
            if delta >= 2:
                change_type = "improvement" if new_score > old_score else "regression"
                logger.info(f"Significant quality {change_type} in project {project_id}, story {story_id}: "
                           f"{old_score} → {new_score} (Δ{delta})")