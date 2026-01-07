"""Reanalysis service for mass reanalysis of client stories."""

import asyncio
import logging
from datetime import datetime
from typing import List, Optional
from typing import Union
from uuid import UUID

from app.domain.entities import Analysis, Client, Story
from app.domain.exceptions import DomainInvariantError
from app.infrastructure.analysis.service import AnalysisEngine
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    ClientRepository,
    RepositoryFactory,
    StoryRepository,
)

logger = logging.getLogger(__name__)


class ReanalysisResult:
    """Result of a reanalysis operation."""
    
    def __init__(
        self,
        client_id: Union[int, UUID],
        total_stories: int,
        successful_analyses: int,
        failed_analyses: int,
        duration_seconds: float,
        errors: List[str] = None
    ):
        self.client_id = client_id
        self.total_stories = total_stories
        self.successful_analyses = successful_analyses
        self.failed_analyses = failed_analyses
        self.duration_seconds = duration_seconds
        self.errors = errors or []
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total_stories == 0:
            return 100.0
        return (self.successful_analyses / self.total_stories) * 100
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "client_id": str(self.client_id),
            "total_stories": self.total_stories,
            "successful_analyses": self.successful_analyses,
            "failed_analyses": self.failed_analyses,
            "success_rate": self.success_rate,
            "duration_seconds": self.duration_seconds,
            "errors": self.errors
        }


class ReanalysisService:
    """Service for managing mass reanalysis operations."""
    
    def __init__(self, repository_factory: RepositoryFactory):
        self.repository_factory = repository_factory
    
    async def reanalyze_client_stories(
        self,
        client_id: Union[int, UUID],
        model_name: Optional[str] = None,
        batch_size: int = 10,
        max_concurrent: int = 3
    ) -> ReanalysisResult:
        """Reanalyze all stories for a client."""
        start_time = datetime.utcnow()
        
        # Validate client exists and is active
        client_repo = self.repository_factory.client_repository()
        client = await client_repo.get_by_id(client_id)
        
        if not client:
            raise DomainInvariantError(f"Client {client_id} not found")
        
        if not client.is_active:
            raise DomainInvariantError(f"Client {client_id} is not active")
        
        logger.info(
            f"Starting reanalysis for client {client.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client.name,
                "model_name": model_name,
                "batch_size": batch_size,
                "max_concurrent": max_concurrent
            }
        )
        
        # Get all stories for the client
        story_repo = self.repository_factory.story_repository()
        stories = await story_repo.get_by_client(client_id)
        
        if not stories:
            logger.info(
                f"No stories found for client {client.name}",
                extra={"client_id": str(client_id), "client_name": client.name}
            )
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return ReanalysisResult(
                client_id=client_id,
                total_stories=0,
                successful_analyses=0,
                failed_analyses=0,
                duration_seconds=duration
            )
        
        logger.info(
            f"Found {len(stories)} stories to reanalyze for client {client.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client.name,
                "story_count": len(stories)
            }
        )
        
        # Process stories in batches with concurrency control
        successful_analyses = 0
        failed_analyses = 0
        errors = []
        
        # Create analysis engine
        analysis_repo = self.repository_factory.analysis_repository()
        analysis_engine = AnalysisEngine(analysis_repo, model_name=model_name)
        
        # Process in batches
        for i in range(0, len(stories), batch_size):
            batch = stories[i:i + batch_size]
            
            logger.debug(
                f"Processing batch {i//batch_size + 1} with {len(batch)} stories",
                extra={
                    "client_id": str(client_id),
                    "batch_number": i//batch_size + 1,
                    "batch_size": len(batch),
                    "total_batches": (len(stories) + batch_size - 1) // batch_size
                }
            )
            
            # Process batch with concurrency control
            batch_results = await self._process_story_batch(
                analysis_engine, batch, max_concurrent
            )
            
            # Update counters
            for result in batch_results:
                if result["success"]:
                    successful_analyses += 1
                else:
                    failed_analyses += 1
                    errors.append(result["error"])
        
        # Calculate final duration
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        result = ReanalysisResult(
            client_id=client_id,
            total_stories=len(stories),
            successful_analyses=successful_analyses,
            failed_analyses=failed_analyses,
            duration_seconds=duration,
            errors=errors[:10]  # Limit errors to first 10
        )
        
        logger.info(
            f"Completed reanalysis for client {client.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client.name,
                "total_stories": result.total_stories,
                "successful_analyses": result.successful_analyses,
                "failed_analyses": result.failed_analyses,
                "success_rate": result.success_rate,
                "duration_seconds": result.duration_seconds,
                "model_name": model_name
            }
        )
        
        return result
    
    async def _process_story_batch(
        self,
        analysis_engine: AnalysisEngine,
        stories: List[Story],
        max_concurrent: int
    ) -> List[dict]:
        """Process a batch of stories with concurrency control."""
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def analyze_single_story(story: Story) -> dict:
            async with semaphore:
                try:
                    analysis = await analysis_engine.analyze_story(story, force_reanalysis=True)
                    
                    logger.debug(
                        f"Successfully reanalyzed story {story.id}",
                        extra={
                            "story_id": str(story.id),
                            "analysis_id": str(analysis.id),
                            "overall_score": analysis.overall_score
                        }
                    )
                    
                    return {
                        "story_id": str(story.id),
                        "analysis_id": str(analysis.id),
                        "success": True,
                        "error": None
                    }
                    
                except Exception as e:
                    error_msg = f"Story {story.id}: {str(e)}"
                    
                    logger.error(
                        f"Failed to reanalyze story {story.id}: {e}",
                        extra={
                            "story_id": str(story.id),
                            "story_title": story.title[:50],
                            "error": str(e)
                        }
                    )
                    
                    return {
                        "story_id": str(story.id),
                        "analysis_id": None,
                        "success": False,
                        "error": error_msg
                    }
        
        # Execute all analyses concurrently
        tasks = [analyze_single_story(story) for story in stories]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle any exceptions from gather
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                error_msg = f"Story {stories[i].id}: {str(result)}"
                processed_results.append({
                    "story_id": str(stories[i].id),
                    "analysis_id": None,
                    "success": False,
                    "error": error_msg
                })
            else:
                processed_results.append(result)
        
        return processed_results
    
    async def get_reanalysis_candidates(
        self,
        client_id: Union[int, UUID],
        min_age_days: int = 30,
        max_results: int = 1000
    ) -> List[Story]:
        """Get stories that are candidates for reanalysis."""
        client_repo = self.repository_factory.client_repository()
        client = await client_repo.get_by_id(client_id)
        
        if not client:
            raise DomainInvariantError(f"Client {client_id} not found")
        
        # Get all stories for the client
        story_repo = self.repository_factory.story_repository()
        all_stories = await story_repo.get_by_client(client_id)
        
        # Filter candidates based on criteria
        candidates = []
        analysis_repo = self.repository_factory.analysis_repository()
        
        for story in all_stories:
            # Get latest analysis
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            
            # Include if no analysis exists
            if not latest_analysis:
                candidates.append(story)
                continue
            
            # Include if analysis is old
            age_days = (datetime.utcnow() - latest_analysis.created_at).days
            if age_days >= min_age_days:
                candidates.append(story)
                continue
            
            # Include if analysis failed (no overall score)
            if latest_analysis.overall_score is None:
                candidates.append(story)
                continue
        
        # Limit results
        candidates = candidates[:max_results]
        
        logger.info(
            f"Found {len(candidates)} reanalysis candidates for client {client.name}",
            extra={
                "client_id": str(client_id),
                "client_name": client.name,
                "candidate_count": len(candidates),
                "total_stories": len(all_stories),
                "min_age_days": min_age_days
            }
        )
        
        return candidates
    
    async def get_reanalysis_status(self, client_id: Union[int, UUID]) -> dict:
        """Get reanalysis status for a client."""
        client_repo = self.repository_factory.client_repository()
        client = await client_repo.get_by_id(client_id)
        
        if not client:
            raise DomainInvariantError(f"Client {client_id} not found")
        
        # Get story and analysis counts
        story_repo = self.repository_factory.story_repository()
        analysis_repo = self.repository_factory.analysis_repository()
        
        stories = await story_repo.get_by_client(client_id)
        
        analyzed_count = 0
        failed_analysis_count = 0
        recent_analysis_count = 0
        
        for story in stories:
            latest_analysis = await analysis_repo.get_latest_by_story(story.id)
            
            if latest_analysis:
                analyzed_count += 1
                
                if latest_analysis.overall_score is None:
                    failed_analysis_count += 1
                
                # Check if analysis is recent (within 30 days)
                age_days = (datetime.utcnow() - latest_analysis.created_at).days
                if age_days <= 30:
                    recent_analysis_count += 1
        
        return {
            "client_id": str(client_id),
            "client_name": client.name,
            "total_stories": len(stories),
            "analyzed_stories": analyzed_count,
            "unanalyzed_stories": len(stories) - analyzed_count,
            "failed_analyses": failed_analysis_count,
            "recent_analyses": recent_analysis_count,
            "analysis_coverage": (analyzed_count / len(stories) * 100) if stories else 0.0
        }