"""API endpoints for Non-Functional Requirements and Test Case generation."""

import json
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.nfr_models import (
    NFRGenerationRequest,
    NFRResponse,
    NonFunctionalRequirementResponse,
    TestCaseGenerationRequest,
    TestCaseListResponse,
    TestCaseResponse,
    StoryGenerationRequest,
    StoryGenerationResponse,
    NFRSummaryResponse,
    TestCaseSummaryResponse,
    GenerationErrorResponse,
    StoryValidationResponse
)
from app.application.nfr_generator import NFRGenerator
from app.application.test_case_generator import TestCaseGenerator
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.analysis.service import AnalysisEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/stories", tags=["nfr-generation"])


# Dependency functions
async def get_nfr_generator(session: AsyncSession = Depends(get_db_session)) -> NFRGenerator:
    """Get NFRGenerator instance."""
    repository_factory = RepositoryFactory(session)
    
    # Create AnalysisEngine instance
    analysis_engine = AnalysisEngine(
        analysis_repository=repository_factory.analysis_repository(),
        story_repository=repository_factory.story_repository()
    )
    
    return NFRGenerator(
        analysis_engine=analysis_engine,
        nfr_repository=repository_factory.nfr_repository(),
        story_repository=repository_factory.story_repository()
    )


async def get_test_case_generator(session: AsyncSession = Depends(get_db_session)) -> TestCaseGenerator:
    """Get TestCaseGenerator instance."""
    repository_factory = RepositoryFactory(session)
    
    # Create AnalysisEngine instance
    analysis_engine = AnalysisEngine(
        analysis_repository=repository_factory.analysis_repository(),
        story_repository=repository_factory.story_repository()
    )
    
    return TestCaseGenerator(
        analysis_engine=analysis_engine,
        test_case_repository=repository_factory.test_case_repository(),
        story_repository=repository_factory.story_repository()
    )


# NFR Endpoints
@router.post(
    "/{story_id}/nfr",
    response_model=NFRResponse,
    responses={
        404: {"model": GenerationErrorResponse, "description": "Story not found"},
        500: {"model": GenerationErrorResponse, "description": "Generation failed"}
    }
)
async def generate_nfr(
    story_id: int,
    request: NFRGenerationRequest = NFRGenerationRequest(),
    nfr_generator: NFRGenerator = Depends(get_nfr_generator)
) -> NFRResponse:
    """
    Generate Non-Functional Requirements for a story.
    
    This endpoint analyzes a User Story and generates relevant non-functional
    requirements categorized by Performance, Security, Usability, etc.
    """
    try:
        logger.info(f"Generating NFRs for story {story_id}")
        
        # Generate NFRs
        nfrs = await nfr_generator.generate_nfr(
            story_id=story_id,
            regenerate=request.regenerate,
            categories=request.categories
        )
        
        # Get summary
        summary = await nfr_generator.get_nfr_summary(story_id)
        
        # Convert to response models
        nfr_responses = []
        for nfr in nfrs:
            nfr_responses.append(NonFunctionalRequirementResponse.model_validate(nfr))
        
        # Determine categories included
        categories_included = list(set(nfr.category for nfr in nfrs))
        
        # Get latest generation time
        generated_at = max([nfr.generated_at for nfr in nfrs]) if nfrs else None
        
        # Get model version
        model_version = nfrs[0].model_version if nfrs else None
        
        return NFRResponse(
            story_id=story_id,
            requirements=nfr_responses,
            generated_at=generated_at,
            model_version=model_version,
            total_count=len(nfrs),
            categories_included=categories_included,
            summary=summary
        )
        
    except ValueError as e:
        logger.error(f"Validation error generating NFRs for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "STORY_NOT_FOUND",
                "message": str(e),
                "suggestions": ["Verify the story ID exists", "Check if the story is accessible"]
            }
        )
    except Exception as e:
        logger.error(f"Error generating NFRs for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "NFR_GENERATION_FAILED",
                "message": f"Failed to generate NFRs: {str(e)}",
                "suggestions": [
                    "Try again later",
                    "Check if the LLM service is available",
                    "Verify the story has sufficient content"
                ]
            }
        )


@router.get(
    "/{story_id}/nfr",
    response_model=NFRResponse,
    responses={
        404: {"model": GenerationErrorResponse, "description": "Story or NFRs not found"}
    }
)
async def get_nfr(
    story_id: int,
    categories: Optional[List[str]] = None,
    nfr_generator: NFRGenerator = Depends(get_nfr_generator)
) -> NFRResponse:
    """
    Get existing Non-Functional Requirements for a story.
    
    Returns previously generated NFRs without triggering new generation.
    """
    try:
        logger.debug(f"Retrieving NFRs for story {story_id}")
        
        # Get cached NFRs
        nfrs = await nfr_generator.get_cached_nfr(story_id, categories)
        
        if not nfrs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error_code": "NFR_NOT_FOUND",
                    "message": f"No NFRs found for story {story_id}",
                    "suggestions": ["Generate NFRs first using POST /stories/{story_id}/nfr"]
                }
            )
        
        # Get summary
        summary = await nfr_generator.get_nfr_summary(story_id)
        
        # Convert to response models
        nfr_responses = []
        for nfr in nfrs:
            nfr_responses.append(NonFunctionalRequirementResponse.model_validate(nfr))
        
        # Determine categories included
        categories_included = list(set(nfr.category for nfr in nfrs))
        
        # Get latest generation time
        generated_at = max([nfr.generated_at for nfr in nfrs]) if nfrs else None
        
        # Get model version
        model_version = nfrs[0].model_version if nfrs else None
        
        return NFRResponse(
            story_id=story_id,
            requirements=nfr_responses,
            generated_at=generated_at,
            model_version=model_version,
            total_count=len(nfrs),
            categories_included=categories_included,
            summary=summary
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving NFRs for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "NFR_RETRIEVAL_FAILED",
                "message": f"Failed to retrieve NFRs: {str(e)}"
            }
        )


# Test Case Endpoints
@router.post(
    "/{story_id}/test-cases",
    response_model=TestCaseListResponse,
    responses={
        404: {"model": GenerationErrorResponse, "description": "Story not found"},
        500: {"model": GenerationErrorResponse, "description": "Generation failed"}
    }
)
async def generate_test_cases(
    story_id: int,
    request: TestCaseGenerationRequest = TestCaseGenerationRequest(),
    test_case_generator: TestCaseGenerator = Depends(get_test_case_generator)
) -> TestCaseListResponse:
    """
    Generate Test Cases for a story.
    
    This endpoint analyzes a User Story and generates comprehensive test cases
    covering positive, negative, and edge case scenarios.
    """
    try:
        logger.info(f"Generating test cases for story {story_id}")
        
        # Generate test cases
        test_cases = await test_case_generator.generate_test_cases(
            story_id=story_id,
            regenerate=request.regenerate,
            test_types=request.test_types
        )
        
        # Get summary
        summary = await test_case_generator.get_test_case_summary(story_id)
        
        # Convert to response models
        test_case_responses = []
        for tc in test_cases:
            # Parse steps from JSON
            steps = test_case_generator.parse_test_case_steps(tc)
            
            tc_response = TestCaseResponse(
                id=tc.id,
                story_id=tc.story_id,
                title=tc.title,
                description=tc.description,
                preconditions=tc.preconditions,
                steps=steps,
                expected_result=tc.expected_result,
                test_type=tc.test_type,
                priority=tc.priority,
                generated_at=tc.generated_at,
                model_version=tc.model_version
            )
            test_case_responses.append(tc_response)
        
        # Determine test types included
        test_types_included = list(set(tc.test_type for tc in test_cases))
        
        # Get latest generation time
        generated_at = max([tc.generated_at for tc in test_cases]) if test_cases else None
        
        # Get model version
        model_version = test_cases[0].model_version if test_cases else None
        
        return TestCaseListResponse(
            story_id=story_id,
            test_cases=test_case_responses,
            generated_at=generated_at,
            model_version=model_version,
            total_count=len(test_cases),
            test_types_included=test_types_included,
            summary=summary
        )
        
    except ValueError as e:
        logger.error(f"Validation error generating test cases for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "STORY_NOT_FOUND",
                "message": str(e),
                "suggestions": ["Verify the story ID exists", "Check if the story is accessible"]
            }
        )
    except Exception as e:
        logger.error(f"Error generating test cases for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "TEST_CASE_GENERATION_FAILED",
                "message": f"Failed to generate test cases: {str(e)}",
                "suggestions": [
                    "Try again later",
                    "Check if the LLM service is available",
                    "Verify the story has sufficient content"
                ]
            }
        )


@router.get(
    "/{story_id}/test-cases",
    response_model=TestCaseListResponse,
    responses={
        404: {"model": GenerationErrorResponse, "description": "Story or test cases not found"}
    }
)
async def get_test_cases(
    story_id: int,
    test_types: Optional[List[str]] = None,
    test_case_generator: TestCaseGenerator = Depends(get_test_case_generator)
) -> TestCaseListResponse:
    """
    Get existing Test Cases for a story.
    
    Returns previously generated test cases without triggering new generation.
    """
    try:
        logger.debug(f"Retrieving test cases for story {story_id}")
        
        # Get cached test cases
        test_cases = await test_case_generator.get_cached_test_cases(story_id, test_types)
        
        if not test_cases:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error_code": "TEST_CASES_NOT_FOUND",
                    "message": f"No test cases found for story {story_id}",
                    "suggestions": ["Generate test cases first using POST /stories/{story_id}/test-cases"]
                }
            )
        
        # Get summary
        summary = await test_case_generator.get_test_case_summary(story_id)
        
        # Convert to response models
        test_case_responses = []
        for tc in test_cases:
            # Parse steps from JSON
            steps = test_case_generator.parse_test_case_steps(tc)
            
            tc_response = TestCaseResponse(
                id=tc.id,
                story_id=tc.story_id,
                title=tc.title,
                description=tc.description,
                preconditions=tc.preconditions,
                steps=steps,
                expected_result=tc.expected_result,
                test_type=tc.test_type,
                priority=tc.priority,
                generated_at=tc.generated_at,
                model_version=tc.model_version
            )
            test_case_responses.append(tc_response)
        
        # Determine test types included
        test_types_included = list(set(tc.test_type for tc in test_cases))
        
        # Get latest generation time
        generated_at = max([tc.generated_at for tc in test_cases]) if test_cases else None
        
        # Get model version
        model_version = test_cases[0].model_version if test_cases else None
        
        return TestCaseListResponse(
            story_id=story_id,
            test_cases=test_case_responses,
            generated_at=generated_at,
            model_version=model_version,
            total_count=len(test_cases),
            test_types_included=test_types_included,
            summary=summary
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving test cases for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "TEST_CASE_RETRIEVAL_FAILED",
                "message": f"Failed to retrieve test cases: {str(e)}"
            }
        )


# Combined Generation Endpoint
@router.post(
    "/{story_id}/generate-all",
    response_model=StoryGenerationResponse,
    responses={
        404: {"model": GenerationErrorResponse, "description": "Story not found"},
        500: {"model": GenerationErrorResponse, "description": "Generation failed"}
    }
)
async def generate_all(
    story_id: int,
    request: StoryGenerationRequest = StoryGenerationRequest(),
    nfr_generator: NFRGenerator = Depends(get_nfr_generator),
    test_case_generator: TestCaseGenerator = Depends(get_test_case_generator)
) -> StoryGenerationResponse:
    """
    Generate both NFRs and Test Cases for a story in a single request.
    
    This is a convenience endpoint that combines both generation processes.
    """
    try:
        logger.info(f"Generating NFRs and test cases for story {story_id}")
        
        response = StoryGenerationResponse(story_id=story_id)
        generation_summary = {
            "nfr_generated": False,
            "test_cases_generated": False,
            "errors": []
        }
        
        # Generate NFRs if requested
        if request.generate_nfr:
            try:
                nfrs = await nfr_generator.generate_nfr(
                    story_id=story_id,
                    regenerate=request.regenerate,
                    categories=request.nfr_categories
                )
                
                # Build NFR response
                nfr_responses = [NonFunctionalRequirementResponse.model_validate(nfr) for nfr in nfrs]
                summary = await nfr_generator.get_nfr_summary(story_id)
                
                response.nfr_response = NFRResponse(
                    story_id=story_id,
                    requirements=nfr_responses,
                    generated_at=max([nfr.generated_at for nfr in nfrs]) if nfrs else None,
                    model_version=nfrs[0].model_version if nfrs else None,
                    total_count=len(nfrs),
                    categories_included=list(set(nfr.category for nfr in nfrs)),
                    summary=summary
                )
                
                generation_summary["nfr_generated"] = True
                generation_summary["nfr_count"] = len(nfrs)
                
            except Exception as e:
                logger.error(f"Failed to generate NFRs in combined generation: {e}")
                generation_summary["errors"].append(f"NFR generation failed: {str(e)}")
        
        # Generate test cases if requested
        if request.generate_test_cases:
            try:
                test_cases = await test_case_generator.generate_test_cases(
                    story_id=story_id,
                    regenerate=request.regenerate,
                    test_types=request.test_case_types
                )
                
                # Build test case response
                test_case_responses = []
                for tc in test_cases:
                    steps = test_case_generator.parse_test_case_steps(tc)
                    tc_response = TestCaseResponse(
                        id=tc.id,
                        story_id=tc.story_id,
                        title=tc.title,
                        description=tc.description,
                        preconditions=tc.preconditions,
                        steps=steps,
                        expected_result=tc.expected_result,
                        test_type=tc.test_type,
                        priority=tc.priority,
                        generated_at=tc.generated_at,
                        model_version=tc.model_version
                    )
                    test_case_responses.append(tc_response)
                
                summary = await test_case_generator.get_test_case_summary(story_id)
                
                response.test_case_response = TestCaseListResponse(
                    story_id=story_id,
                    test_cases=test_case_responses,
                    generated_at=max([tc.generated_at for tc in test_cases]) if test_cases else None,
                    model_version=test_cases[0].model_version if test_cases else None,
                    total_count=len(test_cases),
                    test_types_included=list(set(tc.test_type for tc in test_cases)),
                    summary=summary
                )
                
                generation_summary["test_cases_generated"] = True
                generation_summary["test_case_count"] = len(test_cases)
                
            except Exception as e:
                logger.error(f"Failed to generate test cases in combined generation: {e}")
                generation_summary["errors"].append(f"Test case generation failed: {str(e)}")
        
        response.generation_summary = generation_summary
        
        # If both failed, raise an error
        if not generation_summary["nfr_generated"] and not generation_summary["test_cases_generated"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={
                    "error_code": "COMBINED_GENERATION_FAILED",
                    "message": "Both NFR and test case generation failed",
                    "details": {"errors": generation_summary["errors"]}
                }
            )
        
        return response
        
    except ValueError as e:
        logger.error(f"Validation error in combined generation for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "STORY_NOT_FOUND",
                "message": str(e)
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in combined generation for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "COMBINED_GENERATION_FAILED",
                "message": f"Combined generation failed: {str(e)}"
            }
        )


# Summary Endpoints
@router.get(
    "/{story_id}/nfr/summary",
    response_model=NFRSummaryResponse
)
async def get_nfr_summary(
    story_id: int,
    nfr_generator: NFRGenerator = Depends(get_nfr_generator)
) -> NFRSummaryResponse:
    """Get summary statistics for NFRs of a story."""
    try:
        summary = await nfr_generator.get_nfr_summary(story_id)
        return NFRSummaryResponse(**summary)
    except Exception as e:
        logger.error(f"Error getting NFR summary for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get NFR summary: {str(e)}"
        )


@router.get(
    "/{story_id}/test-cases/summary",
    response_model=TestCaseSummaryResponse
)
async def get_test_case_summary(
    story_id: int,
    test_case_generator: TestCaseGenerator = Depends(get_test_case_generator)
) -> TestCaseSummaryResponse:
    """Get summary statistics for test cases of a story."""
    try:
        summary = await test_case_generator.get_test_case_summary(story_id)
        return TestCaseSummaryResponse(**summary)
    except Exception as e:
        logger.error(f"Error getting test case summary for story {story_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get test case summary: {str(e)}"
        )