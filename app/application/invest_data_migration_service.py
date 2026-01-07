"""Data migration service for INVEST criteria validation."""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
import asyncio

from app.domain.entities import Analysis, Story
from app.domain.invest_value_objects import INVESTScores
from app.application.invest_validator import INVESTValidator
from app.application.invest_scoring_engine import INVESTScoringEngine
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    StoryRepository,
    ProjectRepository
)

logger = logging.getLogger(__name__)


class INVESTDataMigrationService:
    """Service to migrate existing analyses to include INVEST data."""
    
    def __init__(
        self,
        analysis_repository: AnalysisRepository,
        story_repository: StoryRepository,
        project_repository: ProjectRepository,
        invest_validator: INVESTValidator,
        invest_scoring_engine: INVESTScoringEngine
    ):
        self.analysis_repository = analysis_repository
        self.story_repository = story_repository
        self.project_repository = project_repository
        self.invest_validator = invest_validator
        self.invest_scoring_engine = invest_scoring_engine
    
    async def migrate_all_analyses(
        self,
        batch_size: int = 50,
        max_concurrent: int = 3,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Migrate all existing analyses to include INVEST data.
        
        Args:
            batch_size: Number of analyses to process in each batch
            max_concurrent: Maximum concurrent processing tasks
            dry_run: If True, only simulate migration without saving
            
        Returns:
            Migration results summary
        """
        logger.info(f"Starting INVEST data migration (batch_size={batch_size}, dry_run={dry_run})")
        
        try:
            # Get all analyses that don't have INVEST data
            analyses_to_migrate = await self._get_analyses_without_invest()
            
            results = {
                "total_analyses": len(analyses_to_migrate),
                "migrated_analyses": 0,
                "failed_analyses": 0,
                "skipped_analyses": 0,
                "errors": [],
                "dry_run": dry_run,
                "started_at": datetime.utcnow().isoformat(),
                "completed_at": None
            }
            
            if not analyses_to_migrate:
                logger.info("No analyses found that need INVEST migration")
                results["completed_at"] = datetime.utcnow().isoformat()
                return results
            
            # Process analyses in batches
            semaphore = asyncio.Semaphore(max_concurrent)
            
            for i in range(0, len(analyses_to_migrate), batch_size):
                batch = analyses_to_migrate[i:i + batch_size]
                
                logger.info(f"Processing batch {i//batch_size + 1}/{(len(analyses_to_migrate) + batch_size - 1)//batch_size}")
                
                # Process batch concurrently
                tasks = [
                    self._migrate_analysis_with_semaphore(semaphore, analysis, dry_run)
                    for analysis in batch
                ]
                
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Process batch results
                for j, result in enumerate(batch_results):
                    if isinstance(result, Exception):
                        logger.error(f"Error migrating analysis {batch[j].id}: {result}")
                        results["failed_analyses"] += 1
                        results["errors"].append({
                            "analysis_id": batch[j].id,
                            "story_id": batch[j].story_id,
                            "error": str(result)
                        })
                    elif result["success"]:
                        results["migrated_analyses"] += 1
                    else:
                        results["skipped_analyses"] += 1
                        if result.get("error"):
                            results["errors"].append({
                                "analysis_id": batch[j].id,
                                "story_id": batch[j].story_id,
                                "error": result["error"]
                            })
                
                # Small delay between batches to avoid overwhelming the system
                await asyncio.sleep(0.1)
            
            results["completed_at"] = datetime.utcnow().isoformat()
            
            logger.info(
                f"INVEST migration completed: "
                f"{results['migrated_analyses']} migrated, "
                f"{results['failed_analyses']} failed, "
                f"{results['skipped_analyses']} skipped"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error during INVEST migration: {e}")
            raise
    
    async def migrate_project_analyses(
        self,
        project_id: int,
        batch_size: int = 50,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Migrate analyses for a specific project.
        
        Args:
            project_id: Project ID to migrate
            batch_size: Number of analyses to process in each batch
            dry_run: If True, only simulate migration without saving
            
        Returns:
            Migration results summary
        """
        logger.info(f"Starting INVEST migration for project {project_id}")
        
        try:
            # Verify project exists
            project = await self.project_repository.get_by_id(project_id)
            if not project:
                raise ValueError(f"Project {project_id} not found")
            
            # Get analyses for this project that don't have INVEST data
            analyses_to_migrate = await self._get_analyses_without_invest(project_id)
            
            results = {
                "project_id": project_id,
                "project_name": project.name,
                "total_analyses": len(analyses_to_migrate),
                "migrated_analyses": 0,
                "failed_analyses": 0,
                "skipped_analyses": 0,
                "errors": [],
                "dry_run": dry_run,
                "started_at": datetime.utcnow().isoformat(),
                "completed_at": None
            }
            
            if not analyses_to_migrate:
                logger.info(f"No analyses found for project {project_id} that need INVEST migration")
                results["completed_at"] = datetime.utcnow().isoformat()
                return results
            
            # Process analyses in batches
            for i in range(0, len(analyses_to_migrate), batch_size):
                batch = analyses_to_migrate[i:i + batch_size]
                
                logger.info(f"Processing batch {i//batch_size + 1}/{(len(analyses_to_migrate) + batch_size - 1)//batch_size}")
                
                for analysis in batch:
                    try:
                        result = await self._migrate_single_analysis(analysis, dry_run)
                        
                        if result["success"]:
                            results["migrated_analyses"] += 1
                        else:
                            results["skipped_analyses"] += 1
                            if result.get("error"):
                                results["errors"].append({
                                    "analysis_id": analysis.id,
                                    "story_id": analysis.story_id,
                                    "error": result["error"]
                                })
                                
                    except Exception as e:
                        logger.error(f"Error migrating analysis {analysis.id}: {e}")
                        results["failed_analyses"] += 1
                        results["errors"].append({
                            "analysis_id": analysis.id,
                            "story_id": analysis.story_id,
                            "error": str(e)
                        })
            
            results["completed_at"] = datetime.utcnow().isoformat()
            
            logger.info(
                f"INVEST migration for project {project_id} completed: "
                f"{results['migrated_analyses']} migrated, "
                f"{results['failed_analyses']} failed, "
                f"{results['skipped_analyses']} skipped"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error during project {project_id} INVEST migration: {e}")
            raise
    
    async def _migrate_analysis_with_semaphore(
        self,
        semaphore: asyncio.Semaphore,
        analysis: Analysis,
        dry_run: bool
    ) -> Dict[str, Any]:
        """Migrate a single analysis with semaphore control."""
        async with semaphore:
            return await self._migrate_single_analysis(analysis, dry_run)
    
    async def _migrate_single_analysis(
        self,
        analysis: Analysis,
        dry_run: bool
    ) -> Dict[str, Any]:
        """
        Migrate a single analysis to include INVEST data.
        
        Args:
            analysis: Analysis to migrate
            dry_run: If True, only simulate migration without saving
            
        Returns:
            Migration result for this analysis
        """
        try:
            # Get the story for this analysis
            story = await self.story_repository.get_by_id(analysis.story_id)
            if not story:
                return {
                    "success": False,
                    "error": f"Story {analysis.story_id} not found"
                }
            
            # Check if analysis already has INVEST data
            if analysis.invest_total_score is not None:
                return {
                    "success": False,
                    "error": "Analysis already has INVEST data",
                    "skipped": True
                }
            
            # Generate INVEST scores using the validator
            invest_result = await self.invest_validator.validate_story_invest(story)
            
            if not invest_result.success:
                # Use fallback scoring
                invest_scores = self._generate_fallback_invest_scores(story, analysis)
                invest_analysis_text = "INVEST analysis generated using fallback heuristics during migration"
                penalty_reason = "Missing acceptance criteria - score capped at 2" if not story.acceptance_criteria else None
            else:
                invest_scores = invest_result.invest_scores
                invest_analysis_text = invest_result.analysis_text
                penalty_reason = invest_result.penalty_reason
            
            # Calculate total INVEST score
            total_score = self.invest_scoring_engine.calculate_total_score(invest_scores)
            
            if not dry_run:
                # Update the analysis with INVEST data
                analysis.invest_total_score = total_score
                analysis.independent_score = invest_scores.independent
                analysis.negotiable_score = invest_scores.negotiable
                analysis.valuable_score = invest_scores.valuable
                analysis.estimable_score = invest_scores.estimable
                analysis.small_score = invest_scores.small
                analysis.testable_score = invest_scores.testable
                analysis.has_acceptance_criteria = bool(story.acceptance_criteria)
                analysis.penalty_reason = penalty_reason
                analysis.invest_analysis_text = invest_analysis_text
                
                # Save the updated analysis
                await self.analysis_repository.update(analysis)
            
            logger.debug(f"Migrated analysis {analysis.id} with INVEST score {total_score}")
            
            return {
                "success": True,
                "invest_total_score": total_score,
                "has_acceptance_criteria": bool(story.acceptance_criteria),
                "penalty_applied": penalty_reason is not None
            }
            
        except Exception as e:
            logger.error(f"Error migrating analysis {analysis.id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _generate_fallback_invest_scores(self, story: Story, analysis: Analysis) -> INVESTScores:
        """
        Generate fallback INVEST scores based on existing analysis data and story properties.
        
        Args:
            story: Story to analyze
            analysis: Existing analysis data
            
        Returns:
            Fallback INVEST scores
        """
        # Use heuristics based on existing analysis scores and story properties
        
        # Independent: Based on story complexity and dependencies
        independent = 4 if story.description and len(story.description) > 50 else 3
        
        # Negotiable: Based on story flexibility (assume moderate)
        negotiable = 3
        
        # Valuable: Based on existing overall score
        if analysis.overall_score and analysis.overall_score >= 4:
            valuable = 4
        elif analysis.overall_score and analysis.overall_score >= 3:
            valuable = 3
        else:
            valuable = 2
        
        # Estimable: Based on clarity score if available
        if hasattr(analysis, 'clarity_score') and analysis.clarity_score:
            if analysis.clarity_score >= 80:
                estimable = 4
            elif analysis.clarity_score >= 60:
                estimable = 3
            else:
                estimable = 2
        else:
            estimable = 3
        
        # Small: Based on story size (title and description length)
        story_size = len(story.title or "") + len(story.description or "")
        if story_size < 200:
            small = 4
        elif story_size < 500:
            small = 3
        else:
            small = 2
        
        # Testable: Based on acceptance criteria presence and testability score
        if story.acceptance_criteria:
            if hasattr(analysis, 'testability_score') and analysis.testability_score:
                if analysis.testability_score >= 80:
                    testable = 4
                elif analysis.testability_score >= 60:
                    testable = 3
                else:
                    testable = 2
            else:
                testable = 3
        else:
            testable = 1  # No acceptance criteria = poor testability
        
        return INVESTScores(
            independent=independent,
            negotiable=negotiable,
            valuable=valuable,
            estimable=estimable,
            small=small,
            testable=testable
        )
    
    async def _get_analyses_without_invest(self, project_id: Optional[int] = None) -> List[Analysis]:
        """
        Get all analyses that don't have INVEST data.
        
        Args:
            project_id: Optional project ID to filter by
            
        Returns:
            List of analyses without INVEST data
        """
        try:
            if project_id:
                # Get analyses for specific project
                stories = await self.story_repository.get_by_project(project_id)
                story_ids = [story.id for story in stories]
                
                analyses = []
                for story_id in story_ids:
                    story_analyses = await self.analysis_repository.get_by_story(story_id)
                    # Get only the latest analysis per story that doesn't have INVEST data
                    for analysis in story_analyses:
                        if analysis.invest_total_score is None:
                            analyses.append(analysis)
                            break  # Only take the first (latest) one without INVEST data
            else:
                # This would require a more complex query to get all analyses without INVEST data
                # For now, we'll implement a simpler approach
                analyses = []
                projects = await self.project_repository.list_all()
                
                for project in projects:
                    project_analyses = await self._get_analyses_without_invest(project.id)
                    analyses.extend(project_analyses)
            
            return analyses
            
        except Exception as e:
            logger.error(f"Error getting analyses without INVEST data: {e}")
            return []
    
    async def validate_migration_results(self, project_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Validate the results of INVEST migration.
        
        Args:
            project_id: Optional project ID to validate
            
        Returns:
            Validation results
        """
        logger.info(f"Validating INVEST migration results for project {project_id or 'all'}")
        
        try:
            results = {
                "total_analyses": 0,
                "analyses_with_invest": 0,
                "analyses_without_invest": 0,
                "invalid_invest_scores": 0,
                "validation_errors": []
            }
            
            if project_id:
                # Validate specific project
                stories = await self.story_repository.get_by_project(project_id)
                
                for story in stories:
                    analyses = await self.analysis_repository.get_by_story(story.id)
                    
                    for analysis in analyses:
                        results["total_analyses"] += 1
                        
                        if analysis.invest_total_score is not None:
                            results["analyses_with_invest"] += 1
                            
                            # Validate INVEST score ranges
                            validation_errors = self._validate_invest_scores(analysis)
                            if validation_errors:
                                results["invalid_invest_scores"] += 1
                                results["validation_errors"].extend([
                                    {
                                        "analysis_id": analysis.id,
                                        "story_id": story.id,
                                        "errors": validation_errors
                                    }
                                ])
                        else:
                            results["analyses_without_invest"] += 1
            else:
                # Validate all projects
                projects = await self.project_repository.list_all()
                
                for project in projects:
                    project_results = await self.validate_migration_results(project.id)
                    
                    results["total_analyses"] += project_results["total_analyses"]
                    results["analyses_with_invest"] += project_results["analyses_with_invest"]
                    results["analyses_without_invest"] += project_results["analyses_without_invest"]
                    results["invalid_invest_scores"] += project_results["invalid_invest_scores"]
                    results["validation_errors"].extend(project_results["validation_errors"])
            
            # Calculate coverage percentage
            if results["total_analyses"] > 0:
                results["invest_coverage_percentage"] = (
                    results["analyses_with_invest"] / results["total_analyses"] * 100
                )
            else:
                results["invest_coverage_percentage"] = 0.0
            
            logger.info(
                f"Migration validation completed: "
                f"{results['analyses_with_invest']}/{results['total_analyses']} analyses have INVEST data "
                f"({results['invest_coverage_percentage']:.1f}% coverage)"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error validating migration results: {e}")
            raise
    
    def _validate_invest_scores(self, analysis: Analysis) -> List[str]:
        """
        Validate INVEST scores for an analysis.
        
        Args:
            analysis: Analysis to validate
            
        Returns:
            List of validation errors
        """
        errors = []
        
        # Check individual INVEST scores are in valid range (1-5)
        invest_fields = [
            'independent_score', 'negotiable_score', 'valuable_score',
            'estimable_score', 'small_score', 'testable_score'
        ]
        
        for field in invest_fields:
            score = getattr(analysis, field, None)
            if score is not None and (score < 1 or score > 5):
                errors.append(f"{field} is out of range (1-5): {score}")
        
        # Check total INVEST score is reasonable
        if analysis.invest_total_score is not None:
            if analysis.invest_total_score < 1.0 or analysis.invest_total_score > 5.0:
                errors.append(f"invest_total_score is out of range (1.0-5.0): {analysis.invest_total_score}")
        
        # Check consistency between acceptance criteria and testable score
        if not analysis.has_acceptance_criteria and analysis.testable_score and analysis.testable_score > 2:
            errors.append("High testable score without acceptance criteria")
        
        return errors