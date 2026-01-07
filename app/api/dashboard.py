"""Dashboard API endpoints with INVEST metrics integration."""

import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/projects/{project_id}/overview")
async def get_project_dashboard_overview(
    project_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Get comprehensive dashboard overview for a project including INVEST metrics.
    
    Returns key metrics, recent activity, and INVEST analysis summary.
    """
    try:
        logger.info(f"Getting dashboard overview for project {project_id}")
        
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        # Verify project exists
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get basic story statistics
        total_stories = await story_repo.count_by_project(project_id)
        analyzed_stories = await analysis_repo.count_analyzed_by_project(project_id)
        
        # Get INVEST metrics
        invest_metrics = await analysis_repo.get_invest_metrics_by_project(project_id)
        
        # Get recent analysis activity (last 7 days)
        recent_date = datetime.utcnow() - timedelta(days=7)
        recent_analyses = await analysis_repo.count_by_project_since(project_id, recent_date)
        
        # Calculate coverage percentages
        analysis_coverage = (analyzed_stories / total_stories * 100) if total_stories > 0 else 0
        invest_coverage = invest_metrics.get("invest_coverage_percentage", 0) if invest_metrics else 0
        
        # Determine health status
        def get_health_status(score, threshold_good=4.0, threshold_fair=3.0):
            if score is None:
                return "unknown"
            elif score >= threshold_good:
                return "excellent"
            elif score >= threshold_fair:
                return "good"
            else:
                return "needs_attention"
        
        avg_quality_score = await analysis_repo.get_avg_score_by_project(project_id)
        avg_invest_score = invest_metrics.get("avg_invest_score") if invest_metrics else None
        
        overview = {
            "project": {
                "id": project_id,
                "name": project.name,
                "description": project.description
            },
            "summary": {
                "total_stories": total_stories,
                "analyzed_stories": analyzed_stories,
                "analysis_coverage_percentage": round(analysis_coverage, 1),
                "invest_coverage_percentage": round(invest_coverage, 1),
                "recent_analyses_count": recent_analyses
            },
            "quality_metrics": {
                "avg_quality_score": round(avg_quality_score, 2) if avg_quality_score else None,
                "quality_health": get_health_status(avg_quality_score),
                "avg_invest_score": round(avg_invest_score, 2) if avg_invest_score else None,
                "invest_health": get_health_status(avg_invest_score)
            },
            "invest_breakdown": {
                "avg_independent_score": invest_metrics.get("avg_independent_score") if invest_metrics else None,
                "avg_negotiable_score": invest_metrics.get("avg_negotiable_score") if invest_metrics else None,
                "avg_valuable_score": invest_metrics.get("avg_valuable_score") if invest_metrics else None,
                "avg_estimable_score": invest_metrics.get("avg_estimable_score") if invest_metrics else None,
                "avg_small_score": invest_metrics.get("avg_small_score") if invest_metrics else None,
                "avg_testable_score": invest_metrics.get("avg_testable_score") if invest_metrics else None,
                "stories_without_criteria": invest_metrics.get("stories_without_criteria", 0) if invest_metrics else 0
            },
            "alerts": [],
            "recommendations": invest_metrics.get("recommendations", []) if invest_metrics else [],
            "generated_at": datetime.utcnow().isoformat()
        }
        
        # Add alerts based on metrics
        if invest_metrics and invest_metrics.get("stories_without_criteria", 0) > 0:
            overview["alerts"].append({
                "type": "warning",
                "title": "Missing Acceptance Criteria",
                "message": f"{invest_metrics['stories_without_criteria']} stories are missing acceptance criteria",
                "action": "Review and add acceptance criteria to improve INVEST scores"
            })
        
        if analysis_coverage < 50:
            overview["alerts"].append({
                "type": "info",
                "title": "Low Analysis Coverage",
                "message": f"Only {analysis_coverage:.1f}% of stories have been analyzed",
                "action": "Run analysis on more stories to get better insights"
            })
        
        if avg_invest_score and avg_invest_score < 3.0:
            overview["alerts"].append({
                "type": "warning",
                "title": "Low INVEST Scores",
                "message": f"Average INVEST score is {avg_invest_score:.1f}/5.0",
                "action": "Review story quality and improve INVEST criteria compliance"
            })
        
        return overview
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting dashboard overview for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/quick-stats")
async def get_project_quick_stats(
    project_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Get quick statistics for project dashboard widgets.
    
    Returns essential metrics in a lightweight format for dashboard widgets.
    """
    try:
        logger.debug(f"Getting quick stats for project {project_id}")
        
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        # Verify project exists
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get basic counts
        total_stories = await story_repo.count_by_project(project_id)
        analyzed_stories = await analysis_repo.count_analyzed_by_project(project_id)
        
        # Get INVEST summary
        invest_summary = await analysis_repo.get_invest_summary_by_project(project_id)
        
        quick_stats = {
            "project_id": project_id,
            "total_stories": total_stories,
            "analyzed_stories": analyzed_stories,
            "unanalyzed_stories": total_stories - analyzed_stories,
            "analysis_coverage": round((analyzed_stories / total_stories * 100) if total_stories > 0 else 0, 1),
            "avg_quality_score": invest_summary.get("avg_quality_score") if invest_summary else None,
            "avg_invest_score": invest_summary.get("avg_invest_score") if invest_summary else None,
            "stories_without_criteria": invest_summary.get("stories_without_criteria", 0) if invest_summary else 0,
            "criteria_coverage": round((1 - (invest_summary.get("stories_without_criteria", 0) / max(total_stories, 1))) * 100, 1) if invest_summary else 100,
            "last_updated": datetime.utcnow().isoformat()
        }
        
        return quick_stats
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting quick stats for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/system/health-with-invest")
async def get_system_health_with_invest(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Get system health status including INVEST analysis capabilities.
    
    Returns overall system health with INVEST-specific metrics.
    """
    try:
        logger.debug("Getting system health with INVEST metrics")
        
        repository_factory = RepositoryFactory(session)
        analysis_repo = repository_factory.analysis_repository()
        
        # Get system-wide INVEST metrics
        total_analyses = await analysis_repo.count_total_analyses()
        invest_analyses = await analysis_repo.count_invest_analyses()
        
        # Calculate INVEST adoption rate
        invest_adoption = (invest_analyses / total_analyses * 100) if total_analyses > 0 else 0
        
        # Get recent activity
        recent_date = datetime.utcnow() - timedelta(hours=24)
        recent_analyses = await analysis_repo.count_analyses_since(recent_date)
        recent_invest_analyses = await analysis_repo.count_invest_analyses_since(recent_date)
        
        health_status = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "analysis_engine": {
                "status": "operational",
                "total_analyses": total_analyses,
                "recent_analyses_24h": recent_analyses
            },
            "invest_engine": {
                "status": "operational",
                "total_invest_analyses": invest_analyses,
                "recent_invest_analyses_24h": recent_invest_analyses,
                "adoption_percentage": round(invest_adoption, 1)
            },
            "system_metrics": {
                "uptime_hours": 24,  # Placeholder
                "avg_analysis_time_ms": 1500,  # Placeholder
                "avg_invest_analysis_time_ms": 2000,  # Placeholder
                "success_rate_percentage": 98.5  # Placeholder
            }
        }
        
        # Determine overall status
        if invest_adoption < 50:
            health_status["status"] = "degraded"
            health_status["warnings"] = ["INVEST adoption rate is below 50%"]
        
        return health_status
        
    except Exception as e:
        logger.error(f"Error getting system health: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")