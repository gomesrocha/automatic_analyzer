"""Evolution tracking service for monitoring quality changes over time."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

from app.domain.entities import Analysis, Story
from app.infrastructure.persistence.repositories import AnalysisRepository, StoryRepository

logger = logging.getLogger(__name__)


@dataclass
class EvolutionMetrics:
    """Metrics for quality evolution analysis."""
    total_changes: int
    improvements: int
    regressions: int
    stable: int
    avg_score_change: float
    most_improved_stories: List[Dict]
    most_regressed_stories: List[Dict]
    period_start: datetime
    period_end: datetime


@dataclass
class StoryEvolution:
    """Evolution data for a single story."""
    story_id: int
    story_title: str
    first_analysis_at: Optional[datetime]
    last_analysis_at: Optional[datetime]
    analysis_count: int
    current_score: Optional[int]
    previous_score: Optional[int]
    score_delta: Optional[int]
    trend: str  # "improving", "declining", "stable", "new"
    analyses_history: List[Analysis]


class EvolutionTracker:
    """Service for tracking and analyzing quality evolution over time."""
    
    def __init__(
        self,
        analysis_repository: AnalysisRepository,
        story_repository: StoryRepository
    ):
        self.analysis_repository = analysis_repository
        self.story_repository = story_repository
    
    async def track_analysis_change(
        self,
        story: Story,
        new_analysis: Analysis,
        previous_analysis: Optional[Analysis] = None
    ) -> None:
        """Track changes when a new analysis is created."""
        logger.debug(
            f"Tracking analysis change for story {story.id}",
            extra={
                "story_id": story.id,
                "new_score": new_analysis.overall_score,
                "previous_score": previous_analysis.overall_score if previous_analysis else None
            }
        )
        
        # Set evolution fields in the new analysis
        if previous_analysis:
            new_analysis.previous_score = previous_analysis.overall_score
            new_analysis.version = previous_analysis.version + 1
            
            # Calculate score delta
            if (new_analysis.overall_score is not None and 
                previous_analysis.overall_score is not None):
                new_analysis.score_delta = (
                    new_analysis.overall_score - previous_analysis.overall_score
                )
            
            # Determine change reason
            new_analysis.change_reason = self._determine_change_reason(
                story, new_analysis, previous_analysis
            )
        else:
            new_analysis.version = 1
            new_analysis.change_reason = "first_analysis"
        
        # Update story tracking fields
        await self._update_story_tracking(story, new_analysis)
        
        logger.info(
            f"Analysis change tracked for story {story.id}",
            extra={
                "story_id": story.id,
                "version": new_analysis.version,
                "score_delta": new_analysis.score_delta,
                "change_reason": new_analysis.change_reason
            }
        )
    
    async def get_story_evolution(
        self,
        story_id: int
    ) -> Optional[StoryEvolution]:
        """Get evolution data for a specific story."""
        story = await self.story_repository.get_by_id(story_id)
        if not story:
            return None
        
        # Get all analyses for the story
        analyses = await self.analysis_repository.get_by_story(story_id)
        if not analyses:
            return StoryEvolution(
                story_id=story_id,
                story_title=story.title,
                first_analysis_at=None,
                last_analysis_at=None,
                analysis_count=0,
                current_score=None,
                previous_score=None,
                score_delta=None,
                trend="new",
                analyses_history=[]
            )
        
        # Sort analyses by creation date
        analyses.sort(key=lambda a: a.created_at)
        
        latest_analysis = analyses[-1]
        previous_analysis = analyses[-2] if len(analyses) > 1 else None
        
        # Determine trend
        trend = self._calculate_trend(analyses)
        
        return StoryEvolution(
            story_id=story_id,
            story_title=story.title,
            first_analysis_at=story.first_analysis_at,
            last_analysis_at=story.last_analysis_at,
            analysis_count=story.analysis_count,
            current_score=latest_analysis.overall_score,
            previous_score=previous_analysis.overall_score if previous_analysis else None,
            score_delta=latest_analysis.score_delta,
            trend=trend,
            analyses_history=analyses
        )
    
    async def get_evolution_metrics(
        self,
        project_id: int,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> EvolutionMetrics:
        """Calculate evolution metrics for a project within a date range."""
        # Set default date range if not provided
        if date_to is None:
            date_to = datetime.utcnow()
        if date_from is None:
            date_from = date_to - timedelta(days=30)  # Default to last 30 days
        
        logger.debug(
            f"Calculating evolution metrics for project {project_id}",
            extra={
                "project_id": project_id,
                "date_from": date_from.isoformat(),
                "date_to": date_to.isoformat()
            }
        )
        
        # Get all analyses in the date range for the project
        analyses = await self._get_analyses_in_period(project_id, date_from, date_to)
        
        # Filter analyses that have score deltas (not first analyses)
        analyses_with_changes = [a for a in analyses if a.score_delta is not None]
        
        # Calculate metrics
        total_changes = len(analyses_with_changes)
        improvements = len([a for a in analyses_with_changes if a.score_delta > 0])
        regressions = len([a for a in analyses_with_changes if a.score_delta < 0])
        stable = len([a for a in analyses_with_changes if a.score_delta == 0])
        
        # Calculate average score change
        if analyses_with_changes:
            avg_score_change = sum(a.score_delta for a in analyses_with_changes) / len(analyses_with_changes)
        else:
            avg_score_change = 0.0
        
        # Get most improved and regressed stories
        most_improved = await self._get_most_improved_stories(analyses_with_changes, limit=5)
        most_regressed = await self._get_most_regressed_stories(analyses_with_changes, limit=5)
        
        metrics = EvolutionMetrics(
            total_changes=total_changes,
            improvements=improvements,
            regressions=regressions,
            stable=stable,
            avg_score_change=avg_score_change,
            most_improved_stories=most_improved,
            most_regressed_stories=most_regressed,
            period_start=date_from,
            period_end=date_to
        )
        
        logger.info(
            f"Evolution metrics calculated for project {project_id}",
            extra={
                "project_id": project_id,
                "total_changes": total_changes,
                "improvements": improvements,
                "regressions": regressions,
                "avg_score_change": round(avg_score_change, 2)
            }
        )
        
        return metrics
    
    async def get_project_stories_evolution(
        self,
        project_id: int,
        limit: Optional[int] = None
    ) -> List[StoryEvolution]:
        """Get evolution data for all stories in a project."""
        stories = await self.story_repository.get_by_project(project_id)
        
        evolutions = []
        for story in stories:
            evolution = await self.get_story_evolution(story.id)
            if evolution:
                evolutions.append(evolution)
        
        # Sort by last analysis date (most recent first)
        evolutions.sort(
            key=lambda e: e.last_analysis_at or datetime.min,
            reverse=True
        )
        
        if limit:
            evolutions = evolutions[:limit]
        
        return evolutions
    
    def _determine_change_reason(
        self,
        story: Story,
        new_analysis: Analysis,
        previous_analysis: Analysis
    ) -> str:
        """Determine the reason for analysis change."""
        # Check if story content changed
        if story.has_content_changed():
            return "content_changed"
        
        # Check if it's a manual reanalysis
        if new_analysis.created_at and previous_analysis.created_at:
            time_diff = new_analysis.created_at - previous_analysis.created_at
            if time_diff.total_seconds() < 3600:  # Less than 1 hour
                return "reanalysis"
            
            # Check if it's a scheduled reanalysis
            if time_diff.days >= 7:  # More than a week
                return "scheduled_reanalysis"
        
        return "automatic_reanalysis"
    
    def _calculate_trend(self, analyses: List[Analysis]) -> str:
        """Calculate the overall trend for a story based on its analyses."""
        if len(analyses) < 2:
            return "new"
        
        # Get scores from analyses that have them
        scores = [a.overall_score for a in analyses if a.overall_score is not None]
        if len(scores) < 2:
            return "insufficient_data"
        
        # Calculate trend based on recent changes
        recent_analyses = analyses[-3:]  # Last 3 analyses
        recent_scores = [a.overall_score for a in recent_analyses if a.overall_score is not None]
        
        if len(recent_scores) < 2:
            return "insufficient_data"
        
        # Calculate average change in recent analyses
        changes = []
        for i in range(1, len(recent_scores)):
            changes.append(recent_scores[i] - recent_scores[i-1])
        
        avg_change = sum(changes) / len(changes)
        
        if avg_change > 0.5:
            return "improving"
        elif avg_change < -0.5:
            return "declining"
        else:
            return "stable"
    
    async def _update_story_tracking(
        self,
        story: Story,
        new_analysis: Analysis
    ) -> None:
        """Update story tracking fields."""
        # Update analysis count (handle None case)
        if story.analysis_count is None:
            story.analysis_count = 1
        else:
            story.analysis_count += 1
        
        # Update timestamps
        if story.first_analysis_at is None:
            story.first_analysis_at = new_analysis.created_at
        story.last_analysis_at = new_analysis.created_at
        
        # Save story updates
        await self.story_repository.update(story)
    
    async def _get_analyses_in_period(
        self,
        project_id: int,
        date_from: datetime,
        date_to: datetime
    ) -> List[Analysis]:
        """Get all analyses for a project within a date range."""
        # This would need to be implemented in the AnalysisRepository
        # For now, we'll get all analyses and filter
        stories = await self.story_repository.get_by_project(project_id)
        
        all_analyses = []
        for story in stories:
            story_analyses = await self.analysis_repository.get_by_story(story.id)
            # Filter by date range
            filtered_analyses = [
                a for a in story_analyses
                if date_from <= a.created_at <= date_to
            ]
            all_analyses.extend(filtered_analyses)
        
        return all_analyses
    
    async def _get_most_improved_stories(
        self,
        analyses: List[Analysis],
        limit: int = 5
    ) -> List[Dict]:
        """Get stories with the highest score improvements."""
        # Group by story and get the best improvement
        story_improvements = {}
        
        for analysis in analyses:
            if analysis.score_delta and analysis.score_delta > 0:
                story_id = analysis.story_id
                if (story_id not in story_improvements or 
                    analysis.score_delta > story_improvements[story_id]["score_delta"]):
                    
                    story_improvements[story_id] = {
                        "story_id": story_id,
                        "score_delta": analysis.score_delta,
                        "current_score": analysis.overall_score,
                        "previous_score": analysis.previous_score,
                        "analysis_date": analysis.created_at
                    }
        
        # Sort by improvement and return top N
        sorted_improvements = sorted(
            story_improvements.values(),
            key=lambda x: x["score_delta"],
            reverse=True
        )
        
        return sorted_improvements[:limit]
    
    async def _get_most_regressed_stories(
        self,
        analyses: List[Analysis],
        limit: int = 5
    ) -> List[Dict]:
        """Get stories with the highest score regressions."""
        # Group by story and get the worst regression
        story_regressions = {}
        
        for analysis in analyses:
            if analysis.score_delta and analysis.score_delta < 0:
                story_id = analysis.story_id
                if (story_id not in story_regressions or 
                    analysis.score_delta < story_regressions[story_id]["score_delta"]):
                    
                    story_regressions[story_id] = {
                        "story_id": story_id,
                        "score_delta": analysis.score_delta,
                        "current_score": analysis.overall_score,
                        "previous_score": analysis.previous_score,
                        "analysis_date": analysis.created_at
                    }
        
        # Sort by regression (most negative first) and return top N
        sorted_regressions = sorted(
            story_regressions.values(),
            key=lambda x: x["score_delta"]
        )
        
        return sorted_regressions[:limit]