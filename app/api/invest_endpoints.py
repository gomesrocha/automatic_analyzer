"""API endpoints for INVEST analysis functionality."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.dependencies import get_repository_factory
from app.application.story_processor import StoryProcessor
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/invest", tags=["INVEST Analysis"])


class INVESTAnalysisResponse(BaseModel):
    """Response model for INVEST analysis."""
    story_id: int
    story_title: str
    invest_scores: dict
    overall_score: int
    quality_level: str
    has_acceptance_criteria: bool
    penalty_reason: Optional[str] = None
    recommendations: Optional[str] = None
    analysis_timestamp: str


class INVESTSummaryResponse(BaseModel):
    """Response model for INVEST summary."""
    project_id: int
    total_stories: int
    stories_with_invest: int
    stories_without_criteria: int
    average_scores: dict
    score_distribution: dict
    common_issues: list


class INVESTAnalysisRequest(BaseModel):
    """Request model for INVEST analysis."""
    force_reanalysis: bool = Field(default=False, description="Force reanalysis even if recent analysis exists")


@router.get("/analysis/{story_id}", response_model=INVESTAnalysisResponse)
async def get_invest_analysis(
    story_id: int,
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get INVEST analysis for a specific story."""
    try:
        # Get story
        story_repo = repository_factory.story_repository()
        story = await story_repo.get_by_id(story_id)
        
        if not story:
            raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
        
        # Get latest analysis
        analysis_repo = repository_factory.analysis_repository()
        latest_analysis = await analysis_repo.get_latest_by_story(story_id)
        
        if not latest_analysis or not latest_analysis.has_invest_analysis():
            raise HTTPException(
                status_code=404, 
                detail=f"No INVEST analysis found for story {story_id}"
            )
        
        # Build response
        return INVESTAnalysisResponse(
            story_id=story.id,
            story_title=story.title,
            invest_scores=latest_analysis.get_invest_scores(),
            overall_score=latest_analysis.overall_score or 1,
            quality_level=latest_analysis.get_quality_level(),
            has_acceptance_criteria=latest_analysis.has_acceptance_criteria,
            penalty_reason=latest_analysis.penalty_reason,
            recommendations="Analysis completed successfully",  # Could extract from invest_analysis_text
            analysis_timestamp=latest_analysis.created_at.isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get INVEST analysis for story {story_id}: {e}",
            extra={"story_id": story_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.post("/analysis/{story_id}", response_model=INVESTAnalysisResponse)
async def analyze_story_invest(
    story_id: int,
    request: INVESTAnalysisRequest,
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Perform INVEST analysis on a specific story."""
    try:
        # Get story
        story_repo = repository_factory.story_repository()
        story = await story_repo.get_by_id(story_id)
        
        if not story:
            raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
        
        # Perform INVEST analysis
        story_processor = StoryProcessor(repository_factory)
        analysis_result = await story_processor.analyze_story_with_invest(story)
        
        if "error" in analysis_result:
            raise HTTPException(
                status_code=500, 
                detail=f"Analysis failed: {analysis_result['error']}"
            )
        
        invest_analysis = analysis_result["invest_analysis"]
        
        return INVESTAnalysisResponse(
            story_id=story.id,
            story_title=story.title,
            invest_scores=invest_analysis["invest_scores"],
            overall_score=invest_analysis["overall_score"],
            quality_level=invest_analysis["quality_level"],
            has_acceptance_criteria=invest_analysis["has_acceptance_criteria"],
            penalty_reason=invest_analysis.get("penalty_reason"),
            recommendations=analysis_result.get("recommendations"),
            analysis_timestamp=invest_analysis["analysis_timestamp"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to analyze story {story_id} with INVEST: {e}",
            extra={"story_id": story_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/projects/{project_id}/summary", response_model=INVESTSummaryResponse)
async def get_project_invest_summary(
    project_id: int,
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get INVEST analysis summary for a project."""
    try:
        # Verify project exists
        project_repo = repository_factory.project_repository()
        project = await project_repo.get_by_id(project_id)
        
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get INVEST summary
        story_processor = StoryProcessor(repository_factory)
        summary = await story_processor.get_invest_summary_for_project(project_id)
        
        if "error" in summary:
            raise HTTPException(
                status_code=500, 
                detail=f"Failed to generate summary: {summary['error']}"
            )
        
        return INVESTSummaryResponse(
            project_id=summary["project_id"],
            total_stories=summary["total_stories"],
            stories_with_invest=summary["stories_with_invest"],
            stories_without_criteria=summary["stories_without_criteria"],
            average_scores=summary["average_scores"],
            score_distribution=summary["score_distribution"],
            common_issues=summary["common_issues"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get INVEST summary for project {project_id}: {e}",
            extra={"project_id": project_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/projects/{project_id}/stories")
async def get_project_stories_with_invest(
    project_id: int,
    quality_level: Optional[str] = Query(None, description="Filter by quality level"),
    has_criteria: Optional[bool] = Query(None, description="Filter by acceptance criteria presence"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of stories to return"),
    offset: int = Query(0, ge=0, description="Number of stories to skip"),
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get stories with INVEST analysis for a project."""
    try:
        # Verify project exists
        project_repo = repository_factory.project_repository()
        project = await project_repo.get_by_id(project_id)
        
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get stories for project
        story_repo = repository_factory.story_repository()
        stories = await story_repo.get_by_project(project_id)
        
        # Get analyses and filter
        analysis_repo = repository_factory.analysis_repository()
        results = []
        
        for story in stories[offset:offset + limit]:
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            
            if not latest_analysis or not latest_analysis.has_invest_analysis():
                continue
            
            # Apply filters
            if quality_level and latest_analysis.get_quality_level() != quality_level:
                continue
            
            if has_criteria is not None and latest_analysis.has_acceptance_criteria != has_criteria:
                continue
            
            results.append({
                "story_id": story.id,
                "story_title": story.title,
                "invest_scores": latest_analysis.get_invest_scores(),
                "overall_score": latest_analysis.overall_score,
                "quality_level": latest_analysis.get_quality_level(),
                "has_acceptance_criteria": latest_analysis.has_acceptance_criteria,
                "penalty_reason": latest_analysis.penalty_reason,
                "analysis_date": latest_analysis.created_at.isoformat()
            })
        
        return {
            "project_id": project_id,
            "total_stories": len(stories),
            "filtered_stories": len(results),
            "stories": results,
            "filters_applied": {
                "quality_level": quality_level,
                "has_criteria": has_criteria,
                "limit": limit,
                "offset": offset
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get stories with INVEST for project {project_id}: {e}",
            extra={"project_id": project_id, "error": str(e)}
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/statistics")
async def get_invest_statistics(
    repository_factory: RepositoryFactory = Depends(get_repository_factory)
):
    """Get global INVEST analysis statistics."""
    try:
        analysis_repo = repository_factory.analysis_repository()
        
        # This would require additional repository methods
        # For now, return basic statistics
        
        return {
            "message": "INVEST statistics endpoint - implementation pending",
            "available_endpoints": [
                "/invest/analysis/{story_id}",
                "/invest/analysis/{story_id} [POST]",
                "/invest/projects/{project_id}/summary",
                "/invest/projects/{project_id}/stories"
            ]
        }
        
    except Exception as e:
        logger.error(f"Failed to get INVEST statistics: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@router.get("/health")
async def invest_health_check():
    """Health check for INVEST analysis functionality."""
    try:
        # Basic health check - could be enhanced to check LLM availability
        return {
            "status": "healthy",
            "service": "INVEST Analysis",
            "features": [
                "Story analysis with INVEST criteria",
                "Project summaries",
                "Quality level filtering",
                "Acceptance criteria validation"
            ],
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
    except Exception as e:
        logger.error(f"INVEST health check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Health check failed: {e}")#
 Data Migration Endpoints

@router.post("/migrate-data")
async def migrate_invest_data(
    project_id: Optional[int] = Query(None, description="Migrate only specific project"),
    batch_size: int = Query(50, ge=1, le=200, description="Batch size for processing"),
    max_concurrent: int = Query(3, ge=1, le=10, description="Maximum concurrent tasks"),
    dry_run: bool = Query(False, description="Simulate migration without saving"),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Migrate existing analyses to include INVEST data.
    
    Adds INVEST criteria scores to analyses that don't have them.
    """
    try:
        logger.info(f"Starting INVEST data migration (project_id={project_id}, dry_run={dry_run})")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.application.invest_data_migration_service import INVESTDataMigrationService
        from app.application.invest_validator import INVESTValidator
        from app.application.invest_scoring_engine import INVESTScoringEngine
        from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
        
        repository_factory = RepositoryFactory(session)
        
        # Create LLM engine and INVEST components
        llm_engine = LocalLLMEngine()
        invest_validator = INVESTValidator(llm_engine)
        invest_scoring_engine = INVESTScoringEngine()
        
        # Create migration service
        migration_service = INVESTDataMigrationService(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository(),
            project_repository=repository_factory.project_repository(),
            invest_validator=invest_validator,
            invest_scoring_engine=invest_scoring_engine
        )
        
        # Run migration
        if project_id:
            results = await migration_service.migrate_project_analyses(
                project_id=project_id,
                batch_size=batch_size,
                dry_run=dry_run
            )
        else:
            results = await migration_service.migrate_all_analyses(
                batch_size=batch_size,
                max_concurrent=max_concurrent,
                dry_run=dry_run
            )
        
        return {
            "message": "INVEST data migration completed" if not dry_run else "INVEST data migration simulation completed",
            "results": results,
            "success": True
        }
        
    except Exception as e:
        logger.error(f"Error during INVEST data migration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to migrate INVEST data: {str(e)}")


@router.get("/validate-migration")
async def validate_invest_migration(
    project_id: Optional[int] = Query(None, description="Validate specific project only"),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Validate INVEST data migration results.
    
    Checks data integrity and coverage of INVEST scores.
    """
    try:
        logger.info(f"Validating INVEST migration (project_id={project_id})")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.application.invest_data_migration_service import INVESTDataMigrationService
        from app.application.invest_validator import INVESTValidator
        from app.application.invest_scoring_engine import INVESTScoringEngine
        from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
        
        repository_factory = RepositoryFactory(session)
        
        # Create components (validator not needed for validation, but required by service)
        llm_engine = LocalLLMEngine()
        invest_validator = INVESTValidator(llm_engine)
        invest_scoring_engine = INVESTScoringEngine()
        
        # Create migration service
        migration_service = INVESTDataMigrationService(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository(),
            project_repository=repository_factory.project_repository(),
            invest_validator=invest_validator,
            invest_scoring_engine=invest_scoring_engine
        )
        
        # Validate migration results
        validation_results = await migration_service.validate_migration_results(project_id)
        
        # Determine status
        has_issues = (
            validation_results["analyses_without_invest"] > 0 or
            validation_results["invalid_invest_scores"] > 0
        )
        
        return {
            "message": "INVEST migration validation completed",
            "status": "issues_found" if has_issues else "healthy",
            "validation_results": validation_results,
            "success": True
        }
        
    except Exception as e:
        logger.error(f"Error validating INVEST migration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to validate INVEST migration: {str(e)}")


@router.post("/projects/{project_id}/migrate-data")
async def migrate_project_invest_data(
    project_id: int,
    batch_size: int = Query(50, ge=1, le=200, description="Batch size for processing"),
    dry_run: bool = Query(False, description="Simulate migration without saving"),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Migrate INVEST data for a specific project.
    
    Adds INVEST criteria scores to analyses in the specified project.
    """
    try:
        logger.info(f"Starting INVEST data migration for project {project_id}")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.application.invest_data_migration_service import INVESTDataMigrationService
        from app.application.invest_validator import INVESTValidator
        from app.application.invest_scoring_engine import INVESTScoringEngine
        from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine
        
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        
        # Verify project exists
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Create components
        llm_engine = LocalLLMEngine()
        invest_validator = INVESTValidator(llm_engine)
        invest_scoring_engine = INVESTScoringEngine()
        
        # Create migration service
        migration_service = INVESTDataMigrationService(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository(),
            project_repository=project_repo,
            invest_validator=invest_validator,
            invest_scoring_engine=invest_scoring_engine
        )
        
        # Run migration for this project
        results = await migration_service.migrate_project_analyses(
            project_id=project_id,
            batch_size=batch_size,
            dry_run=dry_run
        )
        
        return {
            "message": f"INVEST data migration for project {project_id} completed" if not dry_run else f"INVEST data migration simulation for project {project_id} completed",
            "project_id": project_id,
            "project_name": project.name,
            "results": results,
            "success": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error migrating INVEST data for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to migrate INVEST data: {str(e)}")


# Add missing imports at the top of the file
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.persistence.database import get_db_session