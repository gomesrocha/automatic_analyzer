"""Query API endpoints for data retrieval."""

import logging
from typing import List, Optional, Union
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.models import (
    AnalysisResponse,
    EpicResponse,
    FeatureResponse,
    ErrorResponse,
    ProjectResponse,
    StoryResponse,
)
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)

router = APIRouter(tags=["queries"])


def parse_client_id(client_id: str) -> Union[int, UUID]:
    """Parse client_id as either integer or UUID."""
    try:
        # Try to parse as integer first (for backward compatibility)
        return int(client_id)
    except ValueError:
        try:
            # Try to parse as UUID
            return UUID(client_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_CLIENT_ID",
                    "message": "client_id must be either an integer or a valid UUID"
                }
            )


@router.get(
    "/projects",
    response_model=List[ProjectResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_projects(
    client_id: str = Query(..., description="Client ID to filter projects"),
    session: AsyncSession = Depends(get_db_session)
) -> List[ProjectResponse]:
    """List projects for a specific client."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        
        projects = await project_repo.get_by_client(parsed_client_id)
        
        logger.debug(
            f"Retrieved {len(projects)} projects for client {parsed_client_id}",
            extra={"client_id": str(parsed_client_id), "project_count": len(projects)}
        )
        
        return [ProjectResponse.model_validate(project) for project in projects]
        
    except Exception as e:
        logger.error(
            f"Failed to list projects for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "PROJECTS_QUERY_FAILED",
                "message": f"Failed to retrieve projects: {str(e)}"
            }
        )


@router.get(
    "/features",
    response_model=List[FeatureResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_features(
    project_id: int = Query(..., description="Project ID to filter features"),
    session: AsyncSession = Depends(get_db_session)
) -> List[FeatureResponse]:
    """List features for a specific project."""
    try:
        repository_factory = RepositoryFactory(session)
        feature_repo = repository_factory.feature_repository()
        
        features = await feature_repo.get_by_project(project_id)
        
        logger.debug(
            f"Retrieved {len(features)} features for project {project_id}",
            extra={"project_id": project_id, "feature_count": len(features)}
        )
        
        return [FeatureResponse.model_validate(feature) for feature in features]
        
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
    "/epics",
    response_model=List[EpicResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_epics(
    project_id: int = Query(..., description="Project ID to filter epics"),
    session: AsyncSession = Depends(get_db_session)
) -> List[EpicResponse]:
    """List epics for a specific project."""
    try:
        repository_factory = RepositoryFactory(session)
        epic_repo = repository_factory.epic_repository()
        
        epics = await epic_repo.get_by_project(project_id)
        
        logger.debug(
            f"Retrieved {len(epics)} epics for project {project_id}",
            extra={"project_id": str(project_id), "epic_count": len(epics)}
        )
        
        return [EpicResponse.model_validate(epic) for epic in epics]
        
    except Exception as e:
        logger.error(
            f"Failed to list epics for project {project_id}: {e}",
            extra={"project_id": str(project_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "EPICS_QUERY_FAILED",
                "message": f"Failed to retrieve epics: {str(e)}"
            }
        )


@router.get(
    "/stories",
    response_model=List[StoryResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_stories(
    project_id: Optional[int] = Query(None, description="Project ID to filter stories"),
    session: AsyncSession = Depends(get_db_session)
) -> List[StoryResponse]:
    """List stories for a specific project with latest analysis scores."""
    if not project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "MISSING_PARAMETER",
                "message": "project_id parameter is required"
            }
        )
    
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        stories = await story_repo.get_by_project(project_id)
        
        # Enrich stories with latest analysis scores
        story_responses = []
        for story in stories:
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            
            story_response = StoryResponse.model_validate(story)
            story_response.analysis_overall = (
                latest_analysis.overall_score if latest_analysis else None
            )
            story_responses.append(story_response)
        
        logger.debug(
            f"Retrieved {len(stories)} stories for project {project_id}",
            extra={"project_id": str(project_id), "story_count": len(stories)}
        )
        
        return story_responses
        
    except Exception as e:
        logger.error(
            f"Failed to list stories for project {project_id}: {e}",
            extra={"project_id": str(project_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "STORIES_QUERY_FAILED",
                "message": f"Failed to retrieve stories: {str(e)}"
            }
        )


@router.get(
    "/stories/by-feature",
    response_model=List[StoryResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_stories_by_feature(
    feature_id: int = Query(..., description="Feature ID to filter stories"),
    session: AsyncSession = Depends(get_db_session)
) -> List[StoryResponse]:
    """List stories for a specific feature with latest analysis scores."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        stories = await story_repo.get_by_feature(feature_id)
        
        # Enrich stories with latest analysis scores
        enriched_stories = []
        for story in stories:
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            story_dict = story.__dict__.copy()
            story_dict["latest_analysis_score"] = (
                latest_analysis.overall_score if latest_analysis else None
            )
            enriched_stories.append(StoryResponse(**story_dict))
        
        logger.debug(
            f"Retrieved {len(stories)} stories for feature {feature_id}",
            extra={"feature_id": feature_id, "story_count": len(stories)}
        )
        
        return enriched_stories
        
    except Exception as e:
        logger.error(
            f"Failed to list stories for feature {feature_id}: {e}",
            extra={"feature_id": feature_id, "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "STORIES_BY_FEATURE_QUERY_FAILED",
                "message": f"Failed to retrieve stories by feature: {str(e)}"
            }
        )


@router.get(
    "/stories/by-epic",
    response_model=List[StoryResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_stories_by_epic(
    epic_id: int = Query(..., description="Epic ID to filter stories"),
    session: AsyncSession = Depends(get_db_session)
) -> List[StoryResponse]:
    """List stories for a specific epic with latest analysis scores - DEPRECATED: Use /stories/by-feature instead."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        stories = await story_repo.get_by_epic(epic_id)
        
        # Enrich stories with latest analysis scores
        story_responses = []
        for story in stories:
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            
            story_response = StoryResponse.model_validate(story)
            story_response.analysis_overall = (
                latest_analysis.overall_score if latest_analysis else None
            )
            story_responses.append(story_response)
        
        logger.debug(
            f"Retrieved {len(stories)} stories for epic {epic_id}",
            extra={"epic_id": str(epic_id), "story_count": len(stories)}
        )
        
        return story_responses
        
    except Exception as e:
        logger.error(
            f"Failed to list stories for epic {epic_id}: {e}",
            extra={"epic_id": str(epic_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "STORIES_BY_EPIC_QUERY_FAILED",
                "message": f"Failed to retrieve stories by epic: {str(e)}"
            }
        )


@router.get(
    "/stories/all",
    response_model=List[StoryResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_all_client_stories(
    client_id: str = Query(..., description="Client ID to filter stories"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of stories to return"),
    session: AsyncSession = Depends(get_db_session)
) -> List[StoryResponse]:
    """List all stories for a specific client with latest analysis scores."""
    try:
        # Parse client_id to appropriate type
        parsed_client_id = parse_client_id(client_id)
        
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        stories = await story_repo.get_by_client(parsed_client_id)
        
        # Apply limit
        stories = stories[:limit]
        
        # Enrich stories with latest analysis scores
        story_responses = []
        for story in stories:
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            
            story_response = StoryResponse.model_validate(story)
            story_response.analysis_overall = (
                latest_analysis.overall_score if latest_analysis else None
            )
            story_responses.append(story_response)
        
        logger.debug(
            f"Retrieved {len(stories)} stories for client {client_id}",
            extra={"client_id": str(client_id), "story_count": len(stories)}
        )
        
        return story_responses
        
    except Exception as e:
        logger.error(
            f"Failed to list all stories for client {client_id}: {e}",
            extra={"client_id": str(client_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "ALL_STORIES_QUERY_FAILED",
                "message": f"Failed to retrieve all stories: {str(e)}"
            }
        )


@router.get(
    "/stories/{story_id}",
    response_model=StoryResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Story not found"}
    }
)
async def get_story(
    story_id: UUID,
    session: AsyncSession = Depends(get_db_session)
) -> StoryResponse:
    """Get a specific story with latest analysis score."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        story = await story_repo.get_by_id(story_id)
        if not story:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "STORY_NOT_FOUND",
                    "message": f"Story {story_id} not found"
                }
            )
        
        # Get latest analysis
        latest_analysis = await analysis_repo.get_latest_by_story(story_id)
        
        story_response = StoryResponse.model_validate(story)
        story_response.analysis_overall = (
            latest_analysis.overall_score if latest_analysis else None
        )
        
        return story_response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get story {story_id}: {e}",
            extra={"story_id": str(story_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "STORY_QUERY_FAILED",
                "message": f"Failed to retrieve story: {str(e)}"
            }
        )


@router.get(
    "/analyses",
    response_model=List[AnalysisResponse],
    responses={
        400: {"model": ErrorResponse, "description": "Missing required parameters"}
    }
)
async def list_analyses(
    story_id: int = Query(..., description="Story ID to filter analyses"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of analyses to return"),
    session: AsyncSession = Depends(get_db_session)
) -> List[AnalysisResponse]:
    """List analyses for a specific story, ordered by creation date (newest first)."""
    try:
        repository_factory = RepositoryFactory(session)
        analysis_repo = repository_factory.analysis_repository()
        
        analyses = await analysis_repo.get_by_story(story_id)
        
        # Apply limit
        analyses = analyses[:limit]
        
        logger.debug(
            f"Retrieved {len(analyses)} analyses for story {story_id}",
            extra={"story_id": str(story_id), "analysis_count": len(analyses)}
        )
        
        return [AnalysisResponse.model_validate(analysis) for analysis in analyses]
        
    except Exception as e:
        logger.error(
            f"Failed to list analyses for story {story_id}: {e}",
            extra={"story_id": str(story_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "ANALYSES_QUERY_FAILED",
                "message": f"Failed to retrieve analyses: {str(e)}"
            }
        )


@router.get(
    "/analyses/{analysis_id}",
    response_model=AnalysisResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Analysis not found"}
    }
)
async def get_analysis(
    analysis_id: int,
    session: AsyncSession = Depends(get_db_session)
) -> AnalysisResponse:
    """Get a specific analysis by ID."""
    try:
        repository_factory = RepositoryFactory(session)
        analysis_repo = repository_factory.analysis_repository()
        
        analysis = await analysis_repo.get_by_id(analysis_id)
        if not analysis:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ANALYSIS_NOT_FOUND",
                    "message": f"Analysis {analysis_id} not found"
                }
            )
        
        return AnalysisResponse.model_validate(analysis)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to get analysis {analysis_id}: {e}",
            extra={"analysis_id": str(analysis_id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "ANALYSIS_QUERY_FAILED",
                "message": f"Failed to retrieve analysis: {str(e)}"
            }
        )