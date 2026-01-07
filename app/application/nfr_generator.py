"""Non-Functional Requirements Generator Service."""

import json
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.entities import Story, NonFunctionalRequirement
from app.infrastructure.persistence.repositories import NFRRepository, StoryRepository
from app.infrastructure.analysis.service import AnalysisEngine
from app.application.llm_prompt_templates import PromptTemplates, ResponseParser
from app.infrastructure.observability.metrics import MetricsCollector

logger = logging.getLogger(__name__)


class NFRGenerator:
    """Service for generating Non-Functional Requirements from User Stories."""
    
    def __init__(
        self,
        analysis_engine: AnalysisEngine,
        nfr_repository: NFRRepository,
        story_repository: StoryRepository
    ):
        self.analysis_engine = analysis_engine
        self.nfr_repository = nfr_repository
        self.story_repository = story_repository
    
    async def generate_nfr(
        self,
        story_id: int,
        regenerate: bool = False,
        categories: Optional[List[str]] = None
    ) -> List[NonFunctionalRequirement]:
        """
        Generate Non-Functional Requirements for a story.
        
        Args:
            story_id: ID of the story to generate NFRs for
            regenerate: If True, delete existing NFRs and regenerate
            categories: Optional list of categories to filter generation
            
        Returns:
            List of generated NonFunctionalRequirement entities
        """
        logger.info(f"Generating NFRs for story {story_id}")
        
        # Get the story
        story = await self.story_repository.get_by_id(story_id)
        if not story:
            raise ValueError(f"Story {story_id} not found")
        
        # Check if we need to regenerate
        if regenerate:
            deleted_count = await self.nfr_repository.delete_by_story(story_id)
            logger.info(f"Deleted {deleted_count} existing NFRs for story {story_id}")
        else:
            # Check if NFRs already exist
            existing_nfrs = await self.nfr_repository.get_by_story(story_id)
            if existing_nfrs:
                logger.info(f"Found {len(existing_nfrs)} existing NFRs for story {story_id}")
                
                # Filter by categories if specified
                if categories:
                    existing_nfrs = [nfr for nfr in existing_nfrs if nfr.category in categories]
                
                return existing_nfrs
        
        # Track generation metrics
        with MetricsCollector.time_nfr_generation(str(story_id)):
            try:
                # Generate NFRs using LLM
                generated_nfrs = await self._generate_with_llm(story, categories)
                
                # Record success metrics
                MetricsCollector.record_nfr_generation_success(
                    str(story_id), 
                    len(generated_nfrs)
                )
                
                logger.info(f"Successfully generated {len(generated_nfrs)} NFRs for story {story_id}")
                return generated_nfrs
                
            except Exception as e:
                logger.error(f"Failed to generate NFRs for story {story_id}: {e}")
                
                # Record failure metrics
                MetricsCollector.record_nfr_generation_failure(str(story_id), str(e))
                
                # Try fallback generation
                try:
                    fallback_nfrs = await self._generate_fallback(story, categories)
                    logger.warning(f"Used fallback generation for story {story_id}, created {len(fallback_nfrs)} NFRs")
                    return fallback_nfrs
                except Exception as fallback_error:
                    logger.error(f"Fallback generation also failed for story {story_id}: {fallback_error}")
                    raise e
    
    async def _generate_with_llm(
        self,
        story: Story,
        categories: Optional[List[str]] = None
    ) -> List[NonFunctionalRequirement]:
        """Generate NFRs using the LLM service."""
        
        # Create prompt
        prompt = PromptTemplates.nfr_generation_prompt(
            story_title=story.title,
            story_description=story.description,
            acceptance_criteria=story.acceptance_criteria,
            work_item_type=story.work_item_type
        )
        
        # Call LLM via analysis engine
        response = await self.analysis_engine.analyze_story_content(
            story_content=prompt,
            model_name="nfr_generation"
        )
        
        # Parse response
        parsed_data = ResponseParser.parse_nfr_response(response)
        
        # Create NFR entities
        nfrs = []
        model_version = getattr(self.analysis_engine, 'model_name', 'unknown')
        
        for req_data in parsed_data["requirements"]:
            # Skip if categories filter is specified and this category is not included
            if categories and req_data["category"] not in categories:
                continue
            
            nfr = await self.nfr_repository.create_nfr(
                story_id=story.id,
                category=req_data["category"],
                requirement=req_data["requirement"],
                priority=req_data.get("priority"),
                metric=req_data.get("metric"),
                model_version=model_version,
                confidence_score=req_data.get("confidence_score")
            )
            nfrs.append(nfr)
        
        return nfrs
    
    async def _generate_fallback(
        self,
        story: Story,
        categories: Optional[List[str]] = None
    ) -> List[NonFunctionalRequirement]:
        """Generate fallback NFRs when LLM fails."""
        
        fallback_data = ResponseParser.create_fallback_nfr(
            story_title=story.title,
            work_item_type=story.work_item_type
        )
        
        nfrs = []
        for req_data in fallback_data["requirements"]:
            # Skip if categories filter is specified and this category is not included
            if categories and req_data["category"] not in categories:
                continue
            
            nfr = await self.nfr_repository.create_nfr(
                story_id=story.id,
                category=req_data["category"],
                requirement=req_data["requirement"],
                priority=req_data.get("priority"),
                metric=req_data.get("metric"),
                model_version="fallback",
                confidence_score=0.5  # Lower confidence for fallback
            )
            nfrs.append(nfr)
        
        return nfrs
    
    async def get_cached_nfr(
        self,
        story_id: int,
        categories: Optional[List[str]] = None
    ) -> List[NonFunctionalRequirement]:
        """Get cached NFRs for a story."""
        
        if categories:
            return await self.nfr_repository.get_by_categories(story_id, categories)
        else:
            return await self.nfr_repository.get_by_story(story_id)
    
    async def get_nfr_summary(self, story_id: int) -> Dict[str, Any]:
        """Get summary statistics for NFRs of a story."""
        
        nfrs = await self.nfr_repository.get_by_story(story_id)
        
        # Group by category
        categories = {}
        for nfr in nfrs:
            if nfr.category not in categories:
                categories[nfr.category] = []
            categories[nfr.category].append(nfr)
        
        # Calculate statistics
        summary = {
            "story_id": story_id,
            "total_nfrs": len(nfrs),
            "categories": list(categories.keys()),
            "category_counts": {cat: len(reqs) for cat, reqs in categories.items()},
            "priority_distribution": {},
            "has_metrics": sum(1 for nfr in nfrs if nfr.metric),
            "generated_at": max([nfr.generated_at for nfr in nfrs]) if nfrs else None,
            "model_versions": list(set(nfr.model_version for nfr in nfrs if nfr.model_version))
        }
        
        # Priority distribution
        for nfr in nfrs:
            priority = nfr.priority or "Unknown"
            summary["priority_distribution"][priority] = summary["priority_distribution"].get(priority, 0) + 1
        
        return summary