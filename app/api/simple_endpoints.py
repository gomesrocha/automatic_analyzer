"""Simplified endpoints that work without async issues."""

import json
import logging
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.simple_generators import SimpleNFRGenerator, SimpleTestCaseGenerator, SimpleAnalyzer
from app.domain.entities import NonFunctionalRequirement, TestCase

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/simple", tags=["simple-generators"])


class NFRGenerationRequest(BaseModel):
    categories: Optional[List[str]] = None
    regenerate: bool = False


class TestCaseGenerationRequest(BaseModel):
    test_types: Optional[List[str]] = None
    regenerate: bool = False


@router.post("/stories/{story_id}/nfr")
async def generate_nfr_simple(
    story_id: int,
    request: NFRGenerationRequest,
    session: AsyncSession = Depends(get_db_session)
):
    """Generate NFRs using simple templates."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        nfr_repo = repository_factory.nfr_repository()
        
        # Get story
        story = await story_repo.get_by_id(story_id)
        if not story:
            raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
        
        # Check if we need to regenerate
        if request.regenerate:
            await nfr_repo.delete_by_story(story_id)
        else:
            # Check existing NFRs
            existing_nfrs = await nfr_repo.get_by_story(story_id)
            if existing_nfrs:
                return {
                    "story_id": story_id,
                    "nfrs": [
                        {
                            "id": nfr.id,
                            "category": nfr.category,
                            "requirement": nfr.requirement,
                            "priority": nfr.priority,
                            "metric": nfr.metric,
                            "model_version": nfr.model_version,
                            "generated_at": nfr.generated_at.isoformat() if nfr.generated_at else None
                        }
                        for nfr in existing_nfrs
                    ],
                    "total_count": len(existing_nfrs)
                }
        
        # Generate NFRs using simple generator
        nfr_data = SimpleNFRGenerator.generate_nfrs_for_story(story, request.categories)
        
        # Save to database
        created_nfrs = []
        for nfr_item in nfr_data:
            nfr = await nfr_repo.create_nfr(
                story_id=story_id,
                category=nfr_item["category"],
                requirement=nfr_item["requirement"],
                priority=nfr_item.get("priority"),
                metric=nfr_item.get("metric"),
                model_version=nfr_item.get("model_version")
            )
            created_nfrs.append(nfr)
        
        return {
            "story_id": story_id,
            "nfrs": [
                {
                    "id": nfr.id,
                    "category": nfr.category,
                    "requirement": nfr.requirement,
                    "priority": nfr.priority,
                    "metric": nfr.metric,
                    "model_version": nfr.model_version,
                    "generated_at": nfr.generated_at.isoformat() if nfr.generated_at else None
                }
                for nfr in created_nfrs
            ],
            "total_count": len(created_nfrs)
        }
        
    except Exception as e:
        logger.error(f"Error generating NFRs for story {story_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error_code": "NFR_GENERATION_FAILED",
                "message": f"Failed to generate NFRs: {str(e)}",
                "suggestions": [
                    "Try again later",
                    "Check if the story has sufficient content"
                ]
            }
        )


@router.post("/stories/{story_id}/test-cases")
async def generate_test_cases_simple(
    story_id: int,
    request: TestCaseGenerationRequest,
    session: AsyncSession = Depends(get_db_session)
):
    """Generate test cases using simple templates."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        test_case_repo = repository_factory.test_case_repository()
        
        # Get story
        story = await story_repo.get_by_id(story_id)
        if not story:
            raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
        
        # Check if we need to regenerate
        if request.regenerate:
            await test_case_repo.delete_by_story(story_id)
        else:
            # Check existing test cases
            existing_test_cases = await test_case_repo.get_by_story(story_id)
            if existing_test_cases:
                return {
                    "story_id": story_id,
                    "test_cases": [
                        {
                            "id": tc.id,
                            "title": tc.title,
                            "description": tc.description,
                            "preconditions": tc.preconditions,
                            "steps": json.loads(tc.steps) if tc.steps else [],
                            "expected_result": tc.expected_result,
                            "test_type": tc.test_type,
                            "priority": tc.priority,
                            "model_version": tc.model_version,
                            "generated_at": tc.generated_at.isoformat() if tc.generated_at else None
                        }
                        for tc in existing_test_cases
                    ],
                    "total_count": len(existing_test_cases)
                }
        
        # Generate test cases using simple generator
        test_case_data = SimpleTestCaseGenerator.generate_test_cases_for_story(story, request.test_types)
        
        # Save to database
        created_test_cases = []
        for tc_item in test_case_data:
            test_case = await test_case_repo.create_test_case(
                story_id=story_id,
                title=tc_item["title"],
                description=tc_item.get("description"),
                preconditions=tc_item.get("preconditions"),
                steps=json.dumps(tc_item["steps"]),
                expected_result=tc_item["expected_result"],
                test_type=tc_item["test_type"],
                priority=tc_item.get("priority"),
                model_version=tc_item.get("model_version")
            )
            created_test_cases.append(test_case)
        
        return {
            "story_id": story_id,
            "test_cases": [
                {
                    "id": tc.id,
                    "title": tc.title,
                    "description": tc.description,
                    "preconditions": tc.preconditions,
                    "steps": json.loads(tc.steps) if tc.steps else [],
                    "expected_result": tc.expected_result,
                    "test_type": tc.test_type,
                    "priority": tc.priority,
                    "model_version": tc.model_version,
                    "generated_at": tc.generated_at.isoformat() if tc.generated_at else None
                }
                for tc in created_test_cases
            ],
            "total_count": len(created_test_cases)
        }
        
    except Exception as e:
        logger.error(f"Error generating test cases for story {story_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error_code": "TEST_CASE_GENERATION_FAILED",
                "message": f"Failed to generate test cases: {str(e)}",
                "suggestions": [
                    "Try again later",
                    "Check if the story has sufficient content"
                ]
            }
        )


@router.post("/stories/{story_id}/analyze")
async def analyze_story_simple(
    story_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """Analyze story using simple heuristics."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        analysis_repo = repository_factory.analysis_repository()
        
        # Get story
        story = await story_repo.get_by_id(story_id)
        if not story:
            raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
        
        # Analyze using simple analyzer
        analysis_data = SimpleAnalyzer.analyze_story_quality(story)
        
        # Save analysis to database
        analysis = await analysis_repo.create_analysis(
            story_id=story_id,
            analysis_overall=analysis_data["analysis_overall"],
            clarity_score=analysis_data["clarity_score"],
            completeness_score=analysis_data["completeness_score"],
            testability_score=analysis_data["testability_score"],
            suggestions=analysis_data["suggestions"],
            issues_found=analysis_data["issues_found"],
            model_version=analysis_data["model_version"],
            processing_time_ms=analysis_data["processing_time_ms"]
        )
        
        return {
            "story_id": story_id,
            "analysis_id": analysis.id,
            "analysis_overall": analysis.analysis_overall,
            "clarity_score": analysis.clarity_score,
            "completeness_score": analysis.completeness_score,
            "testability_score": analysis.testability_score,
            "suggestions": analysis.suggestions,
            "issues_found": analysis.issues_found,
            "model_version": analysis.model_version,
            "processing_time_ms": analysis.processing_time_ms,
            "analyzed_at": analysis.analyzed_at.isoformat() if analysis.analyzed_at else None,
            # INVEST data
            "invest_total_score": analysis_data.get("invest_total_score", 3.5),
            "independent_score": analysis_data.get("independent_score", 4),
            "negotiable_score": analysis_data.get("negotiable_score", 3),
            "valuable_score": analysis_data.get("valuable_score", 4),
            "estimable_score": analysis_data.get("estimable_score", 3),
            "small_score": analysis_data.get("small_score", 4),
            "testable_score": analysis_data.get("testable_score", 2 if not story.acceptance_criteria else 4),
            "has_acceptance_criteria": bool(story.acceptance_criteria),
            "penalty_reason": "Missing acceptance criteria - score capped at 2" if not story.acceptance_criteria else None,
            "invest_analysis_text": analysis_data.get("invest_analysis_text", "INVEST analysis completed using heuristic approach")
        }
        
    except Exception as e:
        logger.error(f"Error analyzing story {story_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error_code": "ANALYSIS_FAILED",
                "message": f"Failed to analyze story: {str(e)}",
                "suggestions": [
                    "Try again later",
                    "Check if the story exists"
                ]
            }
        )