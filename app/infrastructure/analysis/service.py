"""Analysis engine service for generating and managing story analyses."""

import hashlib
import logging
import time
from datetime import datetime
from typing import List, Optional, Union
from uuid import UUID

from app.domain.entities import Analysis, Story
from app.domain.exceptions import AnalysisParsingError, OllamaClientError
from app.domain.value_objects import AnalysisComponents
from app.application.evolution_tracker import EvolutionTracker
from app.infrastructure.analysis.client import OllamaClient
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine, get_local_llm_engine
from app.infrastructure.analysis.parser import AnalysisParser
from app.infrastructure.analysis.prompts import AnalysisPromptGenerator
from app.infrastructure.persistence.repositories import AnalysisRepository, StoryRepository
from app.infrastructure.resilience import get_ollama_resilient_client
from app.settings.config import settings

logger = logging.getLogger(__name__)


class AnalysisEngine:
    """Service for generating and managing story analyses."""
    
    def __init__(
        self,
        analysis_repository: AnalysisRepository,
        story_repository: StoryRepository,
        local_llm_engine: Optional[LocalLLMEngine] = None,
        ollama_client: Optional[OllamaClient] = None,  # Legacy support
        model_name: Optional[str] = None
    ):
        self.analysis_repository = analysis_repository
        self.story_repository = story_repository
        self.local_llm_engine = local_llm_engine or get_local_llm_engine()
        self.ollama_client = ollama_client  # Legacy fallback
        self.model_name = model_name or "local-llm"  # Changed default
        self.prompt_generator = AnalysisPromptGenerator()
        self.parser = AnalysisParser()
        self.resilient_client = get_ollama_resilient_client()  # Keep for legacy support
        self.use_local_llm = True  # Flag to control which engine to use
        self.use_invest_validation = True  # Flag to enable INVEST validation
        
        # Initialize Evolution Tracker
        self.evolution_tracker = EvolutionTracker(
            analysis_repository=analysis_repository,
            story_repository=story_repository
        )
        
        # Initialize INVEST Validator (lazy loading to avoid circular import)
        self.invest_validator = None
    
    def _get_invest_validator(self):
        """Get INVEST validator, initializing if needed (lazy loading)."""
        if self.invest_validator is None:
            from app.application.invest_validator import INVESTValidator
            self.invest_validator = INVESTValidator(self.local_llm_engine)
        return self.invest_validator
    
    def _calculate_input_hash(
        self,
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None
    ) -> str:
        """Calculate hash of input content for deduplication."""
        # Include engine type, model info, and INVEST validation in hash
        engine_info = "local-llm" if self.use_local_llm else f"ollama-{self.model_name}"
        invest_info = "invest" if self.use_invest_validation else "legacy"
        
        content = (
            (title or "").strip() +
            (description or "").strip() +
            (acceptance_criteria or "").strip() +
            engine_info +
            invest_info
        )
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    def _get_model_version(self) -> str:
        """Get the current model version being used."""
        if self.use_local_llm:
            # Extract model name from path or use default
            model_path = settings.llm_model_path
            if "llama-3.2-1b" in model_path:
                return "llama-3.2-1b-instruct-q4_k_m"
            else:
                return "local-llm-unknown"
        else:
            return f"ollama-{self.model_name}"
    
    async def analyze_story(
        self,
        story: Story,
        force_reanalysis: bool = False
    ) -> Analysis:
        """Generate analysis for a story with INVEST validation."""
        input_hash = self._calculate_input_hash(
            story.title,
            story.description,
            story.acceptance_criteria
        )
        
        # Check if analysis already exists (unless forced)
        if not force_reanalysis:
            existing_analyses = await self.analysis_repository.get_by_story(story.id)
            for analysis in existing_analyses:
                if analysis.input_hash == input_hash and analysis.model_name == self.model_name:
                    logger.info(
                        f"Using existing analysis for story {story.id}",
                        extra={
                            "story_id": str(story.id),
                            "analysis_id": str(analysis.id),
                            "model_name": self.model_name,
                            "has_invest": analysis.has_invest_analysis()
                        }
                    )
                    return analysis
        
        logger.info(
            f"Generating new analysis for story {story.id}",
            extra={
                "story_id": str(story.id),
                "story_title": story.title[:50],
                "model_name": self.model_name,
                "force_reanalysis": force_reanalysis,
                "use_invest": self.use_invest_validation
            }
        )
        
        try:
            # Get previous analysis for evolution tracking
            previous_analysis = await self.analysis_repository.get_latest_by_story(story.id)
            
            start_time = time.time()
            
            # Generate analysis with INVEST validation if enabled
            if self.use_invest_validation:
                invest_validator = self._get_invest_validator()
                invest_analysis = await invest_validator.validate_story(story)
                components = await self._generate_legacy_components_from_invest(invest_analysis, story)
            else:
                # Legacy analysis without INVEST
                components = await self._generate_analysis_components(
                    story.title,
                    story.description,
                    story.acceptance_criteria
                )
                invest_analysis = None
            
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            # Determine model name and version based on engine used
            model_name = "local-llm" if self.use_local_llm else self.model_name
            model_version = self._get_model_version()
            
            # Create new analysis with INVEST fields
            new_analysis = Analysis(
                story_id=story.id,
                model_name=model_name,
                input_hash=input_hash,
                overall_score=invest_analysis.overall_score if invest_analysis else components.overall_score,
                smart_json=components.smart_analysis,
                feasibility=components.feasibility_analysis,
                testability=components.testability_analysis,
                analysis_text=invest_analysis.raw_analysis if invest_analysis else components.raw_text,
                model_version=model_version,
                processing_time_ms=processing_time_ms,
                created_at=datetime.utcnow()
            )
            
            # Add INVEST fields if available
            if invest_analysis:
                new_analysis.set_invest_scores(invest_analysis.invest_scores.to_dict())
                new_analysis.has_acceptance_criteria = invest_analysis.has_acceptance_criteria
                new_analysis.penalty_reason = invest_analysis.penalty_reason
                new_analysis.invest_analysis_text = invest_analysis.raw_analysis
            
            # Track evolution changes
            await self.evolution_tracker.track_analysis_change(
                story=story,
                new_analysis=new_analysis,
                previous_analysis=previous_analysis
            )
            
            # Save the analysis with INVEST fields
            analysis = await self.analysis_repository.create_analysis(
                story_id=new_analysis.story_id,
                model_name=new_analysis.model_name,
                input_hash=new_analysis.input_hash,
                overall_score=new_analysis.overall_score,
                smart_json=new_analysis.smart_json,
                feasibility=new_analysis.feasibility,
                testability=new_analysis.testability,
                analysis_text=new_analysis.analysis_text,
                version=new_analysis.version,
                previous_score=new_analysis.previous_score,
                score_delta=new_analysis.score_delta,
                change_reason=new_analysis.change_reason,
                model_version=new_analysis.model_version,
                processing_time_ms=new_analysis.processing_time_ms,
                # INVEST fields
                independent_score=new_analysis.independent_score,
                negotiable_score=new_analysis.negotiable_score,
                valuable_score=new_analysis.valuable_score,
                estimable_score=new_analysis.estimable_score,
                small_score=new_analysis.small_score,
                testable_score=new_analysis.testable_score,
                has_acceptance_criteria=new_analysis.has_acceptance_criteria,
                penalty_reason=new_analysis.penalty_reason,
                invest_analysis_text=new_analysis.invest_analysis_text
            )
            
            logger.info(
                f"Analysis created successfully for story {story.id}",
                extra={
                    "story_id": story.id,
                    "analysis_id": analysis.id,
                    "overall_score": new_analysis.overall_score,
                    "version": analysis.version,
                    "score_delta": analysis.score_delta,
                    "change_reason": analysis.change_reason,
                    "processing_time_ms": processing_time_ms,
                    "model_name": model_name,
                    "has_invest": analysis.has_invest_analysis(),
                    "has_acceptance_criteria": new_analysis.has_acceptance_criteria,
                    "penalty_reason": new_analysis.penalty_reason
                }
            )
            
            return analysis
            
        except Exception as e:
            logger.error(
                f"Failed to analyze story {story.id}: {e}",
                extra={
                    "story_id": str(story.id),
                    "error": str(e),
                    "model_name": self.model_name
                }
            )
            
            # Create analysis record with error
            error_analysis = await self.analysis_repository.create_analysis(
                story_id=story.id,
                model_name=self.model_name,
                input_hash=input_hash,
                analysis_text=f"Analysis failed: {str(e)}",
                overall_score=1,  # Poor score for failed analysis
                has_acceptance_criteria=False,
                penalty_reason="analysis_error"
            )
            
            return error_analysis
            
            return error_analysis
    
    async def _generate_analysis_components(
        self,
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None
    ) -> AnalysisComponents:
        """Generate analysis components using Local LLM or Ollama (fallback)."""
        # Generate prompt
        prompt = self.prompt_generator.generate_analysis_prompt(
            title, description, acceptance_criteria
        )
        
        try:
            if self.use_local_llm:
                # Use Local LLM Engine
                logger.debug("Using Local LLM Engine for analysis generation")
                response = await self.local_llm_engine.generate_analysis(prompt)
                response_text = response.text
                
                logger.debug(
                    "Local LLM analysis completed",
                    extra={
                        "processing_time_ms": response.processing_time_ms,
                        "tokens_generated": response.tokens_generated,
                        "response_length": len(response_text)
                    }
                )
            else:
                # Fallback to Ollama
                logger.debug("Using Ollama for analysis generation (fallback)")
                
                async def ollama_call():
                    if self.ollama_client:
                        return await self.ollama_client.generate(
                            model=self.model_name,
                            prompt=prompt,
                            temperature=0.0  # Deterministic analysis
                        )
                    else:
                        # Use default client
                        async with OllamaClient() as client:
                            return await client.generate(
                                model=self.model_name,
                                prompt=prompt,
                                temperature=0.0
                            )
                
                ollama_response = await self.resilient_client.execute(ollama_call)
                response_text = ollama_response.response
            
            # Parse response
            components = self.parser.parse_analysis_response(response_text)
            
            # Log parsing completeness
            completeness = self.parser.validate_parsing_completeness(components)
            if completeness < 0.5:
                logger.warning(
                    f"Low parsing completeness: {completeness:.2%}",
                    extra={
                        "completeness": completeness,
                        "response_preview": response_text[:200],
                        "engine": "local-llm" if self.use_local_llm else "ollama"
                    }
                )
            
            return components
            
        except Exception as e:
            logger.error(
                f"Analysis generation failed: {e}",
                extra={
                    "engine": "local-llm" if self.use_local_llm else "ollama",
                    "error": str(e)
                }
            )
            raise AnalysisParsingError(f"Analysis generation failed: {e}")
    
    async def reanalyze_stories(
        self,
        stories: List[Story],
        model_name: Optional[str] = None
    ) -> List[Analysis]:
        """Reanalyze multiple stories."""
        model_name = model_name or self.model_name
        original_model = self.model_name
        self.model_name = model_name
        
        try:
            analyses = []
            
            for story in stories:
                try:
                    analysis = await self.analyze_story(story, force_reanalysis=True)
                    analyses.append(analysis)
                    
                    logger.debug(
                        f"Reanalyzed story {story.id}",
                        extra={
                            "story_id": str(story.id),
                            "analysis_id": str(analysis.id)
                        }
                    )
                    
                except Exception as e:
                    logger.error(
                        f"Failed to reanalyze story {story.id}: {e}",
                        extra={
                            "story_id": str(story.id),
                            "error": str(e)
                        }
                    )
                    continue
            
            logger.info(
                f"Reanalyzed {len(analyses)} out of {len(stories)} stories",
                extra={
                    "successful_analyses": len(analyses),
                    "total_stories": len(stories),
                    "model_name": model_name
                }
            )
            
            return analyses
            
        finally:
            # Restore original model
            self.model_name = original_model
    
    async def get_story_analysis_summary(self, story_id: Union[int, UUID]) -> Optional[dict]:
        """Get analysis summary for a story."""
        latest_analysis = await self.analysis_repository.get_latest_by_story(story_id)
        
        if not latest_analysis:
            return None
        
        return {
            "analysis_id": str(latest_analysis.id),
            "overall_score": latest_analysis.overall_score,
            "model_name": latest_analysis.model_name,
            "created_at": latest_analysis.created_at.isoformat(),
            "has_smart_analysis": bool(latest_analysis.smart_json),
            "has_feasibility_analysis": bool(latest_analysis.feasibility),
            "has_testability_analysis": bool(latest_analysis.testability),
        }
    
    async def get_analysis_statistics(self, client_id: Optional[Union[int, UUID]] = None) -> dict:
        """Get analysis statistics."""
        # This would require additional repository methods
        # For now, return basic stats
        return {
            "total_analyses": 0,  # Would need to implement count methods
            "models_used": [self.model_name],
            "average_score": None,
            "analysis_distribution": {}
        }
    
    async def analyze_story_content(self, story_content: str, model_name: str = None) -> str:
        """Generate text response using LLM for custom prompts."""
        try:
            # Use local LLM if available
            if self.use_local_llm and self.local_llm_engine:
                logger.debug("Using Local LLM for content generation")
                response = await self.local_llm_engine.generate_analysis(
                    prompt=story_content,
                    temperature=0.1  # Low temperature for consistent results
                )
                return response
            else:
                # Fallback to Ollama
                logger.debug("Using Ollama for content generation (fallback)")
                
                async def ollama_call():
                    if self.ollama_client:
                        return await self.ollama_client.generate(
                            model=self.model_name,
                            prompt=story_content,
                            temperature=0.1
                        )
                    else:
                        # Use default client
                        async with OllamaClient() as client:
                            return await client.generate(
                                model=self.model_name,
                                prompt=story_content,
                                temperature=0.1
                            )
                
                ollama_response = await self.resilient_client.execute(ollama_call)
                return ollama_response.response
                
        except Exception as e:
            logger.error(f"Content generation failed: {e}")
            raise AnalysisParsingError(f"Content generation failed: {e}")

    async def health_check(self) -> dict:
        """Check analysis engine health."""
        health_status = {
            "engine_type": "local-llm" if self.use_local_llm else "ollama",
            "local_llm_available": False,
            "ollama_available": False,
            "model_available": False,
            "parser_functional": True,
            "prompt_generator_functional": True
        }
        
        try:
            if self.use_local_llm:
                # Check Local LLM availability
                health_status["local_llm_available"] = await self.local_llm_engine.health_check()
                health_status["model_available"] = health_status["local_llm_available"]
                
                # Add model info
                model_info = self.local_llm_engine.get_model_info()
                health_status["model_info"] = {
                    "model_path": model_info["model_path"],
                    "model_exists": model_info["model_exists"],
                    "model_loaded": model_info["model_loaded"],
                    "file_size_mb": model_info.get("file_size_mb")
                }
            else:
                # Check Ollama availability (fallback)
                if self.ollama_client:
                    health_status["ollama_available"] = await self.ollama_client.health_check()
                    if health_status["ollama_available"]:
                        health_status["model_available"] = await self.ollama_client.check_model_availability(
                            self.model_name
                        )
                else:
                    async with OllamaClient() as client:
                        health_status["ollama_available"] = await client.health_check()
                        if health_status["ollama_available"]:
                            health_status["model_available"] = await client.check_model_availability(
                                self.model_name
                            )
        
        except Exception as e:
            logger.warning(f"Health check failed: {e}")
            health_status["error"] = str(e)
        
        return health_status
    
    def set_engine_type(self, use_local_llm: bool = True) -> None:
        """Set which engine to use for analysis generation."""
        self.use_local_llm = use_local_llm
        logger.info(
            f"Analysis engine switched to: {'Local LLM' if use_local_llm else 'Ollama'}",
            extra={"engine_type": "local-llm" if use_local_llm else "ollama"}
        )
    
    def get_engine_info(self) -> dict:
        """Get information about current engine configuration."""
        info = {
            "current_engine": "local-llm" if self.use_local_llm else "ollama",
            "model_name": self.model_name
        }
        
        if self.use_local_llm:
            info["local_llm_info"] = self.local_llm_engine.get_model_info()
        
        return info
    
    async def _generate_legacy_components_from_invest(
        self, 
        invest_analysis, 
        story: Story
    ) -> AnalysisComponents:
        """Generate legacy AnalysisComponents from INVEST analysis for backward compatibility."""
        
        # Create mock SMART analysis based on INVEST scores
        smart_analysis = {
            "specific": invest_analysis.independent_score,
            "measurable": invest_analysis.testable_score,
            "achievable": invest_analysis.estimable_score,
            "relevant": invest_analysis.valuable_score,
            "time_bound": invest_analysis.small_score
        }
        
        # Create mock feasibility analysis
        feasibility_analysis = {
            "technical_complexity": 6 - invest_analysis.estimable_score,  # Inverse relationship
            "resource_requirements": 6 - invest_analysis.small_score,
            "dependencies": 6 - invest_analysis.independent_score,
            "risk_level": 6 - invest_analysis.estimable_score,
            "implementation_confidence": invest_analysis.estimable_score
        }
        
        # Create testability analysis
        testability_analysis = {
            "test_clarity": invest_analysis.testable_score,
            "automation_potential": invest_analysis.testable_score,
            "coverage_completeness": invest_analysis.testable_score,
            "verification_methods": invest_analysis.testable_score,
            "quality_assurance": invest_analysis.testable_score
        }
        
        return AnalysisComponents(
            overall_score=invest_analysis.overall_score,
            smart_analysis=smart_analysis,
            feasibility_analysis=feasibility_analysis,
            testability_analysis=testability_analysis,
            raw_text=invest_analysis.raw_analysis or f"INVEST analysis for story: {story.title}"
        )
    
    async def analyze_story_with_invest(self, story: Story):
        """Analyze story using INVEST criteria only."""
        invest_validator = self._get_invest_validator()
        return await invest_validator.validate_story(story)
    
    def set_invest_validation(self, enabled: bool = True) -> None:
        """Enable or disable INVEST validation."""
        self.use_invest_validation = enabled
        logger.info(
            f"INVEST validation {'enabled' if enabled else 'disabled'}",
            extra={"invest_validation": enabled}
        )
    
    def get_invest_info(self) -> dict:
        """Get information about INVEST validation configuration."""
        return {
            "invest_validation_enabled": self.use_invest_validation,
            "invest_validator_available": self.invest_validator is not None
        }