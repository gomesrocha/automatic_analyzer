"""Test Case Generator Service."""

import json
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.entities import Story, TestCase
from app.infrastructure.persistence.repositories import TestCaseRepository, StoryRepository
from app.infrastructure.analysis.service import AnalysisEngine
from app.application.llm_prompt_templates import PromptTemplates, ResponseParser
from app.infrastructure.observability.metrics import MetricsCollector

logger = logging.getLogger(__name__)


class TestCaseGenerator:
    """Service for generating Test Cases from User Stories."""
    
    def __init__(
        self,
        analysis_engine: AnalysisEngine,
        test_case_repository: TestCaseRepository,
        story_repository: StoryRepository
    ):
        self.analysis_engine = analysis_engine
        self.test_case_repository = test_case_repository
        self.story_repository = story_repository
    
    async def generate_test_cases(
        self,
        story_id: int,
        regenerate: bool = False,
        test_types: Optional[List[str]] = None
    ) -> List[TestCase]:
        """
        Generate Test Cases for a story.
        
        Args:
            story_id: ID of the story to generate test cases for
            regenerate: If True, delete existing test cases and regenerate
            test_types: Optional list of test types to filter generation
            
        Returns:
            List of generated TestCase entities
        """
        logger.info(f"Generating test cases for story {story_id}")
        
        # Get the story
        story = await self.story_repository.get_by_id(story_id)
        if not story:
            raise ValueError(f"Story {story_id} not found")
        
        # Check if we need to regenerate
        if regenerate:
            deleted_count = await self.test_case_repository.delete_by_story(story_id)
            logger.info(f"Deleted {deleted_count} existing test cases for story {story_id}")
        else:
            # Check if test cases already exist
            existing_test_cases = await self.test_case_repository.get_by_story(story_id)
            if existing_test_cases:
                logger.info(f"Found {len(existing_test_cases)} existing test cases for story {story_id}")
                
                # Filter by test types if specified
                if test_types:
                    existing_test_cases = [tc for tc in existing_test_cases if tc.test_type in test_types]
                
                return existing_test_cases
        
        # Track generation metrics
        with MetricsCollector.time_test_case_generation(str(story_id)):
            try:
                # Generate test cases using LLM
                generated_test_cases = await self._generate_with_llm(story, test_types)
                
                # Record success metrics
                MetricsCollector.record_test_case_generation_success(
                    str(story_id), 
                    len(generated_test_cases)
                )
                
                logger.info(f"Successfully generated {len(generated_test_cases)} test cases for story {story_id}")
                return generated_test_cases
                
            except Exception as e:
                logger.error(f"Failed to generate test cases for story {story_id}: {e}")
                
                # Record failure metrics
                MetricsCollector.record_test_case_generation_failure(str(story_id), str(e))
                
                # Try fallback generation
                try:
                    fallback_test_cases = await self._generate_fallback(story, test_types)
                    logger.warning(f"Used fallback generation for story {story_id}, created {len(fallback_test_cases)} test cases")
                    return fallback_test_cases
                except Exception as fallback_error:
                    logger.error(f"Fallback generation also failed for story {story_id}: {fallback_error}")
                    raise e
    
    async def _generate_with_llm(
        self,
        story: Story,
        test_types: Optional[List[str]] = None
    ) -> List[TestCase]:
        """Generate test cases using the LLM service."""
        
        # Create prompt
        prompt = PromptTemplates.test_case_generation_prompt(
            story_title=story.title,
            story_description=story.description,
            acceptance_criteria=story.acceptance_criteria,
            work_item_type=story.work_item_type
        )
        
        # Call LLM via analysis engine
        response = await self.analysis_engine.analyze_story_content(
            story_content=prompt,
            model_name="test_case_generation"
        )
        
        # Parse response
        parsed_data = ResponseParser.parse_test_case_response(response)
        
        # Create TestCase entities
        test_cases = []
        model_version = getattr(self.analysis_engine, 'model_name', 'unknown')
        
        for tc_data in parsed_data["test_cases"]:
            # Skip if test types filter is specified and this type is not included
            if test_types and tc_data["test_type"] not in test_types:
                continue
            
            # Convert steps list to JSON string
            steps_json = json.dumps(tc_data["steps"], ensure_ascii=False)
            
            test_case = await self.test_case_repository.create_test_case(
                story_id=story.id,
                title=tc_data["title"],
                description=tc_data.get("description"),
                preconditions=tc_data.get("preconditions"),
                steps=steps_json,
                expected_result=tc_data["expected_result"],
                test_type=tc_data["test_type"],
                priority=tc_data.get("priority"),
                model_version=model_version
            )
            test_cases.append(test_case)
        
        return test_cases
    
    async def _generate_fallback(
        self,
        story: Story,
        test_types: Optional[List[str]] = None
    ) -> List[TestCase]:
        """Generate fallback test cases when LLM fails."""
        
        fallback_data = ResponseParser.create_fallback_test_cases(
            story_title=story.title,
            work_item_type=story.work_item_type
        )
        
        test_cases = []
        for tc_data in fallback_data["test_cases"]:
            # Skip if test types filter is specified and this type is not included
            if test_types and tc_data["test_type"] not in test_types:
                continue
            
            # Convert steps list to JSON string
            steps_json = json.dumps(tc_data["steps"], ensure_ascii=False)
            
            test_case = await self.test_case_repository.create_test_case(
                story_id=story.id,
                title=tc_data["title"],
                description=tc_data.get("description"),
                preconditions=tc_data.get("preconditions"),
                steps=steps_json,
                expected_result=tc_data["expected_result"],
                test_type=tc_data["test_type"],
                priority=tc_data.get("priority"),
                model_version="fallback"
            )
            test_cases.append(test_case)
        
        return test_cases
    
    async def get_cached_test_cases(
        self,
        story_id: int,
        test_types: Optional[List[str]] = None
    ) -> List[TestCase]:
        """Get cached test cases for a story."""
        
        if test_types:
            return await self.test_case_repository.get_by_types(story_id, test_types)
        else:
            return await self.test_case_repository.get_by_story(story_id)
    
    async def get_test_case_summary(self, story_id: int) -> Dict[str, Any]:
        """Get summary statistics for test cases of a story."""
        
        test_cases = await self.test_case_repository.get_by_story(story_id)
        
        # Group by test type
        test_types = {}
        for tc in test_cases:
            if tc.test_type not in test_types:
                test_types[tc.test_type] = []
            test_types[tc.test_type].append(tc)
        
        # Calculate statistics
        summary = {
            "story_id": story_id,
            "total_test_cases": len(test_cases),
            "test_types": list(test_types.keys()),
            "type_counts": {test_type: len(cases) for test_type, cases in test_types.items()},
            "priority_distribution": {},
            "avg_steps_per_case": 0,
            "generated_at": max([tc.generated_at for tc in test_cases]) if test_cases else None,
            "model_versions": list(set(tc.model_version for tc in test_cases if tc.model_version))
        }
        
        # Priority distribution
        for tc in test_cases:
            priority = tc.priority or "Unknown"
            summary["priority_distribution"][priority] = summary["priority_distribution"].get(priority, 0) + 1
        
        # Average steps per test case
        if test_cases:
            total_steps = 0
            for tc in test_cases:
                try:
                    steps = json.loads(tc.steps)
                    total_steps += len(steps) if isinstance(steps, list) else 1
                except:
                    total_steps += 1  # Fallback if JSON parsing fails
            
            summary["avg_steps_per_case"] = round(total_steps / len(test_cases), 1)
        
        return summary
    
    def parse_test_case_steps(self, test_case: TestCase) -> List[str]:
        """Parse test case steps from JSON string to list."""
        try:
            steps = json.loads(test_case.steps)
            return steps if isinstance(steps, list) else [str(steps)]
        except:
            # Fallback if JSON parsing fails
            return [test_case.steps]