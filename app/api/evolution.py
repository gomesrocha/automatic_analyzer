"""
Evolution API endpoints for ADO Sync Analyzer V2.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import ValidationError

from app.application.evolution_tracker import EvolutionTracker, EvolutionMetrics, StoryEvolution
from app.api.report_models import EvolutionMetricsResponse
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    StoryRepository,
    ProjectRepository,
    RepositoryFactory
)
from app.infrastructure.persistence.database import get_db_session
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/evolution", tags=["evolution"])

# Dependencies
def get_evolution_tracker(session: AsyncSession = Depends(get_db_session)) -> EvolutionTracker:
    """Get EvolutionTracker instance."""
    repository_factory = RepositoryFactory(session)
    return EvolutionTracker(
        analysis_repository=repository_factory.analysis_repository(),
        story_repository=repository_factory.story_repository()
    )

def get_project_repository(session: AsyncSession = Depends(get_db_session)) -> ProjectRepository:
    """Get ProjectRepository instance."""
    repository_factory = RepositoryFactory(session)
    return repository_factory.project_repository()


@router.get("/projects/{project_id}", response_model=EvolutionMetricsResponse)
async def get_project_evolution_metrics(
    project_id: int,
    evolution_tracker: EvolutionTracker = Depends(get_evolution_tracker),
    project_repository: ProjectRepository = Depends(get_project_repository),
    date_from: Optional[datetime] = Query(None, description="Start date for evolution analysis"),
    date_to: Optional[datetime] = Query(None, description="End date for evolution analysis"),
    comparison_days: int = Query(30, ge=1, le=365, description="Number of days for comparison")
):
    """
    Get evolution metrics for a project within a date range.
    
    Returns comprehensive evolution metrics including improvements, regressions,
    and trend analysis for all stories in the project.
    """
    try:
        logger.info(f"Getting evolution metrics for project {project_id}")
        
        # Verify project exists
        project = await project_repository.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Set default date range if not provided
        if date_to is None:
            date_to = datetime.utcnow()
        if date_from is None:
            date_from = date_to - timedelta(days=comparison_days)
        
        # Validate date range
        if date_from >= date_to:
            raise HTTPException(
                status_code=400, 
                detail="date_from must be before date_to"
            )
        
        # Get evolution metrics
        metrics = await evolution_tracker.get_evolution_metrics(
            project_id=project_id,
            date_from=date_from,
            date_to=date_to
        )
        
        # Convert to response model
        response = EvolutionMetricsResponse(
            total_changes=metrics.total_changes,
            improvements=metrics.improvements,
            regressions=metrics.regressions,
            stable=metrics.stable,
            avg_score_change=metrics.avg_score_change,
            most_improved_stories=metrics.most_improved_stories,
            most_regressed_stories=metrics.most_regressed_stories,
            period_start=metrics.period_start,
            period_end=metrics.period_end
        )
        
        logger.info(
            f"Evolution metrics retrieved for project {project_id}",
            extra={
                "project_id": project_id,
                "total_changes": metrics.total_changes,
                "improvements": metrics.improvements,
                "regressions": metrics.regressions,
                "period_days": (date_to - date_from).days
            }
        )
        
        return response
        
    except HTTPException:
        raise
    except ValidationError as e:
        logger.error(f"Validation error in evolution metrics: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {e}")
    except Exception as e:
        logger.error(f"Error getting evolution metrics for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/stories/{story_id}/timeline")
async def get_story_evolution_timeline(
    story_id: int,
    evolution_tracker: EvolutionTracker = Depends(get_evolution_tracker),
    include_analyses: bool = Query(False, description="Include full analysis history"),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Limit number of analyses returned")
):
    """
    Get evolution timeline for a specific story.
    
    Returns detailed evolution data including analysis history, score changes,
    and trend information for a single story.
    """
    try:
        logger.debug(f"Getting evolution timeline for story {story_id}")
        
        # Get story evolution
        evolution = await evolution_tracker.get_story_evolution(story_id)
        
        if not evolution:
            raise HTTPException(status_code=404, detail="Story not found or no analysis data")
        
        # Build response
        response = {
            "story_id": evolution.story_id,
            "story_title": evolution.story_title,
            "first_analysis_at": evolution.first_analysis_at.isoformat() if evolution.first_analysis_at else None,
            "last_analysis_at": evolution.last_analysis_at.isoformat() if evolution.last_analysis_at else None,
            "analysis_count": evolution.analysis_count,
            "current_score": evolution.current_score,
            "previous_score": evolution.previous_score,
            "score_delta": evolution.score_delta,
            "trend": evolution.trend,
            "timeline": []
        }
        
        # Add analysis timeline if requested
        if include_analyses and evolution.analyses_history:
            analyses = evolution.analyses_history
            
            # Apply limit if specified
            if limit:
                analyses = analyses[-limit:]  # Get most recent analyses
            
            timeline = []
            for analysis in analyses:
                timeline_entry = {
                    "analysis_id": analysis.id,
                    "created_at": analysis.created_at.isoformat(),
                    "overall_score": analysis.overall_score,
                    "version": analysis.version,
                    "previous_score": analysis.previous_score,
                    "score_delta": analysis.score_delta,
                    "change_reason": analysis.change_reason,
                    "model_name": analysis.model_name,
                    "model_version": analysis.model_version,
                    "processing_time_ms": analysis.processing_time_ms
                }
                timeline.append(timeline_entry)
            
            response["timeline"] = timeline
        
        logger.debug(
            f"Evolution timeline retrieved for story {story_id}",
            extra={
                "story_id": story_id,
                "analysis_count": evolution.analysis_count,
                "trend": evolution.trend,
                "include_analyses": include_analyses,
                "timeline_entries": len(response["timeline"])
            }
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting evolution timeline for story {story_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/stories")
async def get_project_stories_evolution(
    project_id: int,
    evolution_tracker: EvolutionTracker = Depends(get_evolution_tracker),
    project_repository: ProjectRepository = Depends(get_project_repository),
    limit: int = Query(50, ge=1, le=500, description="Maximum number of stories to return"),
    offset: int = Query(0, ge=0, description="Number of stories to skip"),
    trend_filter: Optional[str] = Query(None, description="Filter by trend: improving, declining, stable, new"),
    min_analyses: int = Query(1, ge=1, description="Minimum number of analyses required"),
    sort_by: str = Query("last_analysis_at", description="Sort by: last_analysis_at, analysis_count, score_delta"),
    sort_order: str = Query("desc", description="Sort order: asc or desc")
):
    """
    Get evolution data for all stories in a project.
    
    Returns paginated list of story evolution data with filtering and sorting options.
    """
    try:
        logger.debug(f"Getting stories evolution for project {project_id}")
        
        # Verify project exists
        project = await project_repository.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Validate parameters
        valid_trends = ["improving", "declining", "stable", "new", "insufficient_data"]
        if trend_filter and trend_filter not in valid_trends:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid trend_filter. Must be one of: {valid_trends}"
            )
        
        valid_sort_fields = ["last_analysis_at", "analysis_count", "score_delta", "current_score"]
        if sort_by not in valid_sort_fields:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid sort_by. Must be one of: {valid_sort_fields}"
            )
        
        if sort_order not in ["asc", "desc"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid sort_order. Must be 'asc' or 'desc'"
            )
        
        # Get all stories evolution for the project
        all_evolutions = await evolution_tracker.get_project_stories_evolution(project_id)
        
        # Apply filters
        filtered_evolutions = []
        for evolution in all_evolutions:
            # Filter by minimum analyses
            if evolution.analysis_count < min_analyses:
                continue
            
            # Filter by trend
            if trend_filter and evolution.trend != trend_filter:
                continue
            
            filtered_evolutions.append(evolution)
        
        # Sort results
        reverse_sort = (sort_order == "desc")
        
        if sort_by == "last_analysis_at":
            filtered_evolutions.sort(
                key=lambda e: e.last_analysis_at or datetime.min,
                reverse=reverse_sort
            )
        elif sort_by == "analysis_count":
            filtered_evolutions.sort(
                key=lambda e: e.analysis_count,
                reverse=reverse_sort
            )
        elif sort_by == "score_delta":
            filtered_evolutions.sort(
                key=lambda e: e.score_delta or 0,
                reverse=reverse_sort
            )
        elif sort_by == "current_score":
            filtered_evolutions.sort(
                key=lambda e: e.current_score or 0,
                reverse=reverse_sort
            )
        
        # Apply pagination
        total_count = len(filtered_evolutions)
        paginated_evolutions = filtered_evolutions[offset:offset + limit]
        
        # Build response
        stories = []
        for evolution in paginated_evolutions:
            story_data = {
                "story_id": evolution.story_id,
                "story_title": evolution.story_title,
                "first_analysis_at": evolution.first_analysis_at.isoformat() if evolution.first_analysis_at else None,
                "last_analysis_at": evolution.last_analysis_at.isoformat() if evolution.last_analysis_at else None,
                "analysis_count": evolution.analysis_count,
                "current_score": evolution.current_score,
                "previous_score": evolution.previous_score,
                "score_delta": evolution.score_delta,
                "trend": evolution.trend
            }
            stories.append(story_data)
        
        response = {
            "stories": stories,
            "total_count": total_count,
            "limit": limit,
            "offset": offset,
            "filters_applied": {
                "trend_filter": trend_filter,
                "min_analyses": min_analyses,
                "sort_by": sort_by,
                "sort_order": sort_order
            }
        }
        
        logger.info(
            f"Stories evolution retrieved for project {project_id}",
            extra={
                "project_id": project_id,
                "total_stories": total_count,
                "returned_stories": len(stories),
                "trend_filter": trend_filter,
                "sort_by": sort_by
            }
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting stories evolution for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/trends")
async def get_project_evolution_trends(
    project_id: int,
    evolution_tracker: EvolutionTracker = Depends(get_evolution_tracker),
    project_repository: ProjectRepository = Depends(get_project_repository),
    period_days: int = Query(30, ge=7, le=365, description="Period in days for trend analysis"),
    granularity: str = Query("daily", description="Granularity: daily, weekly, monthly")
):
    """
    Get evolution trends for a project over time.
    
    Returns time-series data showing how quality metrics have changed over the specified period.
    """
    try:
        logger.debug(f"Getting evolution trends for project {project_id}")
        
        # Verify project exists
        project = await project_repository.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Validate granularity
        valid_granularities = ["daily", "weekly", "monthly"]
        if granularity not in valid_granularities:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid granularity. Must be one of: {valid_granularities}"
            )
        
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        # Get evolution metrics for the full period
        metrics = await evolution_tracker.get_evolution_metrics(
            project_id=project_id,
            date_from=start_date,
            date_to=end_date
        )
        
        # For now, return aggregated data
        # In a full implementation, this would break down by time periods
        trends_data = {
            "project_id": project_id,
            "period_start": start_date.isoformat(),
            "period_end": end_date.isoformat(),
            "period_days": period_days,
            "granularity": granularity,
            "summary": {
                "total_changes": metrics.total_changes,
                "improvements": metrics.improvements,
                "regressions": metrics.regressions,
                "stable": metrics.stable,
                "avg_score_change": metrics.avg_score_change
            },
            "time_series": [
                # This would be populated with time-series data in a full implementation
                {
                    "date": end_date.isoformat(),
                    "changes": metrics.total_changes,
                    "improvements": metrics.improvements,
                    "regressions": metrics.regressions,
                    "avg_score": metrics.avg_score_change
                }
            ],
            "top_improved": metrics.most_improved_stories[:3],
            "top_regressed": metrics.most_regressed_stories[:3]
        }
        
        logger.info(
            f"Evolution trends retrieved for project {project_id}",
            extra={
                "project_id": project_id,
                "period_days": period_days,
                "granularity": granularity,
                "total_changes": metrics.total_changes
            }
        )
        
        return trends_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting evolution trends for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/stories/{story_id}/compare")
async def compare_story_analyses(
    story_id: int,
    evolution_tracker: EvolutionTracker = Depends(get_evolution_tracker),
    version_from: Optional[int] = Query(None, description="Compare from this version"),
    version_to: Optional[int] = Query(None, description="Compare to this version (latest if not specified)")
):
    """
    Compare two analyses of the same story.
    
    Returns detailed comparison between two versions of analysis for the same story.
    """
    try:
        logger.debug(f"Comparing analyses for story {story_id}")
        
        # Get story evolution
        evolution = await evolution_tracker.get_story_evolution(story_id)
        
        if not evolution:
            raise HTTPException(status_code=404, detail="Story not found or no analysis data")
        
        if len(evolution.analyses_history) < 2:
            raise HTTPException(
                status_code=400,
                detail="Story must have at least 2 analyses for comparison"
            )
        
        # Sort analyses by version
        analyses = sorted(evolution.analyses_history, key=lambda a: a.version)
        
        # Determine which analyses to compare
        if version_to is None:
            analysis_to = analyses[-1]  # Latest
        else:
            analysis_to = next((a for a in analyses if a.version == version_to), None)
            if not analysis_to:
                raise HTTPException(status_code=404, detail=f"Analysis version {version_to} not found")
        
        if version_from is None:
            # Compare with previous version
            analysis_from = next((a for a in analyses if a.version == analysis_to.version - 1), None)
            if not analysis_from:
                raise HTTPException(status_code=400, detail="No previous version available for comparison")
        else:
            analysis_from = next((a for a in analyses if a.version == version_from), None)
            if not analysis_from:
                raise HTTPException(status_code=404, detail=f"Analysis version {version_from} not found")
        
        # Build comparison
        comparison = {
            "story_id": story_id,
            "story_title": evolution.story_title,
            "comparison": {
                "from": {
                    "version": analysis_from.version,
                    "created_at": analysis_from.created_at.isoformat(),
                    "overall_score": analysis_from.overall_score,
                    "model_name": analysis_from.model_name,
                    "model_version": analysis_from.model_version,
                    "change_reason": analysis_from.change_reason
                },
                "to": {
                    "version": analysis_to.version,
                    "created_at": analysis_to.created_at.isoformat(),
                    "overall_score": analysis_to.overall_score,
                    "model_name": analysis_to.model_name,
                    "model_version": analysis_to.model_version,
                    "change_reason": analysis_to.change_reason
                },
                "changes": {
                    "score_delta": analysis_to.score_delta,
                    "version_diff": analysis_to.version - analysis_from.version,
                    "time_diff_hours": (analysis_to.created_at - analysis_from.created_at).total_seconds() / 3600,
                    "model_changed": analysis_from.model_name != analysis_to.model_name,
                    "improvement": analysis_to.overall_score > analysis_from.overall_score if (analysis_to.overall_score and analysis_from.overall_score) else None
                }
            }
        }
        
        logger.debug(
            f"Analysis comparison completed for story {story_id}",
            extra={
                "story_id": story_id,
                "version_from": analysis_from.version,
                "version_to": analysis_to.version,
                "score_delta": analysis_to.score_delta
            }
        )
        
        return comparison
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error comparing analyses for story {story_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
@router.
get("/projects/{project_id}/combined-metrics")
async def get_project_combined_metrics(
    project_id: int,
    date_from: Optional[datetime] = Query(None, description="Start date for metrics"),
    date_to: Optional[datetime] = Query(None, description="End date for metrics"),
    evolution_tracker: EvolutionTracker = Depends(get_evolution_tracker),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Get combined evolution and INVEST metrics for a project.
    
    Returns both quality evolution metrics and INVEST criteria analysis in a single response.
    """
    try:
        logger.info(f"Getting combined metrics for project {project_id}")
        
        # Set default date range if not provided
        if not date_to:
            date_to = datetime.utcnow()
        if not date_from:
            date_from = date_to - timedelta(days=30)
        
        # Verify project exists
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(
                status_code=404,
                detail=f"Project {project_id} not found"
            )
        
        # Get evolution metrics
        evolution_metrics = await evolution_tracker.get_evolution_metrics(
            project_id=project_id,
            date_from=date_from,
            date_to=date_to
        )
        
        # Get INVEST metrics
        analysis_repo = repository_factory.analysis_repository()
        invest_metrics = await analysis_repo.get_invest_metrics_by_project(
            project_id=project_id,
            date_from=date_from,
            date_to=date_to
        )
        
        # Combine metrics
        combined_response = {
            "project_id": project_id,
            "project_name": project.name,
            "period": {
                "start": date_from.isoformat(),
                "end": date_to.isoformat(),
                "days": (date_to - date_from).days
            },
            "evolution_metrics": {
                "total_changes": evolution_metrics.total_changes,
                "improvements": evolution_metrics.improvements,
                "regressions": evolution_metrics.regressions,
                "stable": evolution_metrics.stable,
                "avg_score_change": evolution_metrics.avg_score_change,
                "most_improved_stories": evolution_metrics.most_improved_stories[:5],
                "most_regressed_stories": evolution_metrics.most_regressed_stories[:5]
            },
            "invest_metrics": invest_metrics or {
                "avg_invest_score": None,
                "stories_without_criteria": 0,
                "invest_coverage_percentage": 0.0,
                "avg_independent_score": None,
                "avg_negotiable_score": None,
                "avg_valuable_score": None,
                "avg_estimable_score": None,
                "avg_small_score": None,
                "avg_testable_score": None,
                "recommendations": []
            },
            "summary": {
                "total_stories_analyzed": evolution_metrics.total_changes,
                "quality_trend": "improving" if evolution_metrics.avg_score_change > 0 else ("declining" if evolution_metrics.avg_score_change < 0 else "stable"),
                "invest_health": "good" if invest_metrics and invest_metrics.get("avg_invest_score", 0) >= 3.5 else "needs_attention",
                "acceptance_criteria_coverage": 100 - (invest_metrics.get("stories_without_criteria", 0) / max(evolution_metrics.total_changes, 1) * 100) if invest_metrics else 0
            },
            "generated_at": datetime.utcnow().isoformat()
        }
        
        logger.info(
            f"Combined metrics retrieved for project {project_id}",
            extra={
                "project_id": project_id,
                "evolution_changes": evolution_metrics.total_changes,
                "invest_coverage": invest_metrics.get("invest_coverage_percentage", 0) if invest_metrics else 0,
                "period_days": (date_to - date_from).days
            }
        )
        
        return combined_response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting combined metrics for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")