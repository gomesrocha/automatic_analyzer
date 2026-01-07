"""Feature API endpoints for ADO Sync Analyzer V2."""

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.models import FeatureResponse, StoryResponse, ErrorResponse
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/features", tags=["features"])


@router.get(
    "/",
    response_model=List[FeatureResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_features(
    project_id: int = Query(..., description="Project ID to filter features"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of features to return"),
    offset: int = Query(0, ge=0, description="Number of features to skip"),
    session: AsyncSession = Depends(get_db_session)
) -> List[FeatureResponse]:
    """List features for a specific project with pagination."""
    try:
        repository_factory = RepositoryFactory(session)
        feature_repo = repository_factory.feature_repository()
        
        # Get features with pagination
        features = await feature_repo.get_by_project(project_id)
        
        # Apply pagination manually for now
        total_features = len(features)
        paginated_features = features[offset:offset + limit] if offset < total_features else []
        
        logger.debug(
            f"Retrieved {len(paginated_features)} features for project {project_id} (total: {total_features})",
            extra={"project_id": project_id, "feature_count": len(paginated_features), "total": total_features}
        )
        
        return [FeatureResponse.model_validate(feature) for feature in paginated_features]
        
    except Exception as e:
        logger.error(
            f"Failed to list features for project {project_id}: {e}",
            extra={"project_id": project_id, "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "FEATURES_QUERY_FAILED",
                "message": f"Failed to retrieve features: {str(e)}"
            }
        )


@router.get(
    "/{feature_id}",
    response_model=FeatureResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Feature not found"}
    }
)
async def get_feature(
    feature_id: int,
    session: AsyncSession = Depends(get_db_session)
) -> FeatureResponse:
    """Get a specific feature by ID."""
    try:
        repository_factory = RepositoryFactory(session)
        feature_repo = repository_factory.feature_repository()
        
        feature = await feature_repo.get_by_id(feature_id)
        if not feature:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "FEATURE_NOT_FOUND",
                    "message": f"Feature {feature_id} not found"
                }
            )
        
        logger.debug(
            f"Retrieved feature {feature_id}",
            extra={"feature_id": feature_id, "feature_title": feature.title}
        )
        
        return FeatureResponse.model_validate(feature)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get feature {feature_id}: {e}",
            extra={"feature_id": feature_id, "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "FEATURE_QUERY_FAILED",
                "message": f"Failed to retrieve feature: {str(e)}"
            }
        )


@router.get(
    "/{feature_id}/stories",
    response_model=List[StoryResponse],
    responses={
        404: {"model": ErrorResponse, "description": "Feature not found"}
    }
)
async def get_feature_stories(
    feature_id: int,
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of stories to return"),
    offset: int = Query(0, ge=0, description="Number of stories to skip"),
    include_analysis: bool = Query(True, description="Include latest analysis scores"),
    session: AsyncSession = Depends(get_db_session)
) -> List[StoryResponse]:
    """Get all stories for a specific feature with optional analysis data."""
    try:
        repository_factory = RepositoryFactory(session)
        feature_repo = repository_factory.feature_repository()
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        # Verify feature exists
        feature = await feature_repo.get_by_id(feature_id)
        if not feature:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "FEATURE_NOT_FOUND",
                    "message": f"Feature {feature_id} not found"
                }
            )
        
        # Get stories for the feature
        stories = await story_repo.get_by_feature(feature_id)
        
        # Apply pagination
        total_stories = len(stories)
        paginated_stories = stories[offset:offset + limit] if offset < total_stories else []
        
        # Enrich with analysis data if requested
        story_responses = []
        for story in paginated_stories:
            story_response = StoryResponse.model_validate(story)
            
            if include_analysis:
                try:
                    latest_analysis = await analysis_repo.get_latest_by_story(story.id)
                    story_response.analysis_overall = (
                        latest_analysis.overall_score if latest_analysis else None
                    )
                except Exception as e:
                    logger.warning(f"Failed to get analysis for story {story.id}: {e}")
                    story_response.analysis_overall = None
            
            story_responses.append(story_response)
        
        logger.debug(
            f"Retrieved {len(story_responses)} stories for feature {feature_id} (total: {total_stories})",
            extra={
                "feature_id": feature_id, 
                "story_count": len(story_responses), 
                "total": total_stories,
                "include_analysis": include_analysis
            }
        )
        
        return story_responses
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get stories for feature {feature_id}: {e}",
            extra={"feature_id": feature_id, "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "FEATURE_STORIES_QUERY_FAILED",
                "message": f"Failed to retrieve feature stories: {str(e)}"
            }
        )


@router.get(
    "/{feature_id}/metrics",
    responses={
        404: {"model": ErrorResponse, "description": "Feature not found"}
    }
)
async def get_feature_metrics(
    feature_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """Get metrics and statistics for a specific feature."""
    try:
        repository_factory = RepositoryFactory(session)
        feature_repo = repository_factory.feature_repository()
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        # Verify feature exists
        feature = await feature_repo.get_by_id(feature_id)
        if not feature:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "FEATURE_NOT_FOUND",
                    "message": f"Feature {feature_id} not found"
                }
            )
        
        # Get stories for the feature
        stories = await story_repo.get_by_feature(feature_id)
        
        # Calculate metrics
        total_stories = len(stories)
        analyzed_stories = 0
        scores = []
        
        for story in stories:
            try:
                latest_analysis = await analysis_repo.get_latest_by_story(story.id)
                if latest_analysis and latest_analysis.overall_score is not None:
                    analyzed_stories += 1
                    scores.append(latest_analysis.overall_score)
            except Exception as e:
                logger.warning(f"Failed to get analysis for story {story.id}: {e}")
        
        # Calculate statistics
        avg_score = sum(scores) / len(scores) if scores else None
        coverage_percentage = (analyzed_stories / total_stories * 100) if total_stories > 0 else 0
        
        # Score distribution
        score_distribution = {}
        for score in scores:
            score_distribution[score] = score_distribution.get(score, 0) + 1
        
        metrics = {
            "feature_id": feature_id,
            "feature_title": feature.title,
            "feature_state": feature.state,
            "total_stories": total_stories,
            "analyzed_stories": analyzed_stories,
            "unanalyzed_stories": total_stories - analyzed_stories,
            "coverage_percentage": round(coverage_percentage, 2),
            "avg_score": round(avg_score, 2) if avg_score else None,
            "min_score": min(scores) if scores else None,
            "max_score": max(scores) if scores else None,
            "score_distribution": score_distribution,
            "created_at": feature.created_at.isoformat() if feature.created_at else None,
            "updated_at": feature.updated_at.isoformat() if feature.updated_at else None
        }
        
        logger.debug(
            f"Calculated metrics for feature {feature_id}",
            extra={
                "feature_id": feature_id,
                "total_stories": total_stories,
                "analyzed_stories": analyzed_stories,
                "avg_score": avg_score
            }
        )
        
        return metrics
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get metrics for feature {feature_id}: {e}",
            extra={"feature_id": feature_id, "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "FEATURE_METRICS_FAILED",
                "message": f"Failed to calculate feature metrics: {str(e)}"
            }
        )