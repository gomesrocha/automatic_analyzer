"""Story processor for handling work item processing and hierarchy resolution."""

import logging
from datetime import datetime
from typing import List, Optional, Tuple
from uuid import UUID

from app.domain.entities import Client, Epic, Feature, Project, Story
from app.domain.services import ContentHashService, HierarchyResolutionService
from app.domain.value_objects import SyncStats
from app.infrastructure.ado.client import WorkItemResponse
from app.infrastructure.ado.service import AdoService
from app.infrastructure.analysis.service import AnalysisEngine
from app.application.evolution_tracker import EvolutionTracker
from app.application.quality_evolution_monitor import QualityEvolutionMonitor
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    EpicRepository,
    FeatureRepository,
    RepositoryFactory,
    StoryRepository,
)

logger = logging.getLogger(__name__)


class StoryProcessor:
    """Processes work items and manages story lifecycle."""
    
    def __init__(self, repository_factory: RepositoryFactory):
        self.repository_factory = repository_factory
        
        # Initialize Evolution Tracker
        self.evolution_tracker = EvolutionTracker(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository()
        )
        
        # Initialize Quality Evolution Monitor
        self.quality_monitor = QualityEvolutionMonitor(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository(),
            project_repository=repository_factory.project_repository(),
            feature_repository=repository_factory.feature_repository()
        )
    
    async def process_work_items(
        self,
        client_data,  # ClientData object to avoid SQLAlchemy issues
        project_data,  # ProjectData object to avoid SQLAlchemy issues
        work_items: List[WorkItemResponse]
    ) -> SyncStats:
        """Process a list of work items for a project."""
        start_time = datetime.utcnow()
        
        stats = SyncStats(
            client_id=str(client_data.id),
            projects_discovered=0,
            stories_processed=0,
            stories_created=0,
            stories_updated=0,
            analyses_triggered=0,
            errors_count=0,
            duration_seconds=0.0
        )
        
        logger.info(
            f"Processing {len(work_items)} work items for project {project_data.name}",
            extra={
                "client_id": str(client_data.id),
                "project_id": str(project_data.id),
                "project_name": project_data.name,
                "work_item_count": len(work_items)
            }
        )
        
        # Filter valid work items
        valid_work_items = []
        ado_service = AdoService(None)  # We don't need the client for validation
        
        for work_item in work_items:
            if ado_service.validate_work_item_for_sync(work_item):
                valid_work_items.append(work_item)
            else:
                logger.debug(
                    f"Skipping invalid work item {work_item.id}",
                    extra={
                        "work_item_id": work_item.id,
                        "project_id": str(project_data.id)
                    }
                )
        
        logger.info(
            f"Processing {len(valid_work_items)} valid work items out of {len(work_items)}",
            extra={
                "valid_count": len(valid_work_items),
                "total_count": len(work_items),
                "project_id": str(project_data.id)
            }
        )
        
        # Process each work item
        for work_item in valid_work_items:
            try:
                story, was_created, analysis_triggered = await self._process_single_work_item(
                    client_data, project_data, work_item
                )
                
                # Update stats
                stats = SyncStats(
                    client_id=stats.client_id,
                    projects_discovered=stats.projects_discovered,
                    stories_processed=stats.stories_processed + 1,
                    stories_created=stats.stories_created + (1 if was_created else 0),
                    stories_updated=stats.stories_updated + (0 if was_created else 1),
                    analyses_triggered=stats.analyses_triggered + (1 if analysis_triggered else 0),
                    errors_count=stats.errors_count,
                    duration_seconds=stats.duration_seconds
                )
                
                logger.debug(
                    f"Processed work item {work_item.id} -> story {story.id}",
                    extra={
                        "work_item_id": work_item.id,
                        "story_id": str(story.id),
                        "was_created": was_created,
                        "analysis_triggered": analysis_triggered
                    }
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to process work item {work_item.id}: {e}",
                    extra={
                        "work_item_id": work_item.id,
                        "project_id": str(project_data.id),
                        "error": str(e)
                    }
                )
                
                # Update error count
                stats = SyncStats(
                    client_id=stats.client_id,
                    projects_discovered=stats.projects_discovered,
                    stories_processed=stats.stories_processed,
                    stories_created=stats.stories_created,
                    stories_updated=stats.stories_updated,
                    analyses_triggered=stats.analyses_triggered,
                    errors_count=stats.errors_count + 1,
                    duration_seconds=stats.duration_seconds
                )
        
        # Calculate final duration
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        final_stats = SyncStats(
            client_id=stats.client_id,
            projects_discovered=stats.projects_discovered,
            stories_processed=stats.stories_processed,
            stories_created=stats.stories_created,
            stories_updated=stats.stories_updated,
            analyses_triggered=stats.analyses_triggered,
            errors_count=stats.errors_count,
            duration_seconds=duration
        )
        
        logger.info(
            f"Completed processing work items for project {project_data.name}",
            extra={
                "client_id": str(client_data.id),
                "project_id": str(project_data.id),
                "project_name": project_data.name,
                "duration_seconds": duration,
                "stories_processed": final_stats.stories_processed,
                "stories_created": final_stats.stories_created,
                "stories_updated": final_stats.stories_updated,
                "analyses_triggered": final_stats.analyses_triggered,
                "errors_count": final_stats.errors_count,
                "success_rate": final_stats.success_rate
            }
        )
        
        return final_stats
    
    async def _process_single_work_item(
        self,
        client_data,  # ClientData object to avoid SQLAlchemy issues
        project_data,  # ProjectData object to avoid SQLAlchemy issues
        work_item: WorkItemResponse
    ) -> Tuple[Story, bool, bool]:
        """Process a single work item. Returns (story, was_created, analysis_triggered)."""
        # Extract work item data
        ado_service = AdoService(None)
        work_item_data = ado_service.extract_work_item_data(work_item)
        
        # Resolve feature if present (formerly epic)
        feature_id = await self._resolve_feature_for_work_item(client_data, project_data, work_item)
        
        # Get existing story for content change detection
        story_repo = self.repository_factory.story_repository()
        existing_story = await story_repo.get_by_project_and_ado_id(
            project_data.id, work_item_data["ado_id"]
        )
        
        # Detect content changes
        content_changed = False
        if existing_story:
            content_changed = self._detect_content_changes(existing_story, work_item_data)
        
        # Upsert story
        story, was_created = await story_repo.upsert(
            project_id=project_data.id,
            ado_id=work_item_data["ado_id"],
            work_item_type=work_item_data["work_item_type"],
            title=work_item_data["title"],
            changed_date=work_item_data["changed_date"],
            rev=work_item_data["rev"],
            feature_id=feature_id,
            epic_id=None,  # Legacy field, will be migrated
            description=work_item_data.get("description"),
            acceptance_criteria=work_item_data.get("acceptance_criteria"),
            state=work_item_data.get("state"),
            url=work_item_data.get("url")
        )
        
        # Update content hash if content changed
        if content_changed and not was_created:
            story.update_content_hash()
            await story_repo.update(story)
        
        # Check if analysis should be triggered
        analysis_triggered = False
        should_analyze = (
            was_created or  # New story
            content_changed or  # Content changed
            ContentHashService.should_trigger_analysis(story)  # Other triggers
        )
        
        if should_analyze:
            try:
                # Determine if this is a reanalysis
                force_reanalysis = content_changed and not was_created
                
                await self._trigger_analysis(story, force_reanalysis=force_reanalysis)
                analysis_triggered = True
                
                logger.debug(
                    f"Analysis triggered for story {story.id}",
                    extra={
                        "story_id": str(story.id),
                        "story_title": story.title[:50],
                        "was_created": was_created,
                        "content_changed": content_changed,
                        "force_reanalysis": force_reanalysis
                    }
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to trigger analysis for story {story.id}: {e}",
                    extra={
                        "story_id": str(story.id),
                        "error": str(e)
                    }
                )
        
        return story, was_created, analysis_triggered
    
    async def _resolve_feature_for_work_item(
        self,
        client_data,  # ClientData object to avoid SQLAlchemy issues
        project_data,  # ProjectData object to avoid SQLAlchemy issues
        work_item: WorkItemResponse
    ) -> Optional[int]:
        """Resolve feature for a work item using hierarchy relations."""
        if not work_item.relations:
            return None
        
        # Extract feature ID from relations (formerly epic)
        feature_ado_id = HierarchyResolutionService.extract_epic_id_from_relations(
            [{"rel": rel.rel, "url": rel.url} for rel in work_item.relations]
        )
        
        if not feature_ado_id:
            return None
        
        try:
            # Check if feature already exists in database
            feature_repo = self.repository_factory.feature_repository()
            existing_feature = await feature_repo.get_by_project_and_ado_id(project_data.id, feature_ado_id)
            
            if existing_feature:
                logger.debug(
                    f"Found existing feature {existing_feature.id} for story {work_item.id}",
                    extra={
                        "feature_id": existing_feature.id,
                        "feature_ado_id": feature_ado_id,
                        "story_ado_id": work_item.id
                    }
                )
                return existing_feature.id
            
            # Feature doesn't exist, try to fetch and create it
            feature = await self._fetch_and_create_feature(client_data, project_data, feature_ado_id)
            if feature:
                logger.info(
                    f"Created new feature {feature.id} for story {work_item.id}",
                    extra={
                        "feature_id": feature.id,
                        "feature_ado_id": feature_ado_id,
                        "feature_title": feature.title[:50],
                        "story_ado_id": work_item.id
                    }
                )
                return feature.id
            
        except Exception as e:
            logger.warning(
                f"Failed to resolve feature {feature_ado_id} for story {work_item.id}: {e}",
                extra={
                    "feature_ado_id": feature_ado_id,
                    "story_ado_id": work_item.id,
                    "error": str(e)
                }
            )
        
        return None
    
    def _detect_content_changes(self, existing_story: Story, work_item_data: dict) -> bool:
        """Detect if story content has changed significantly."""
        # Check title changes
        if existing_story.title != work_item_data["title"]:
            logger.debug(
                f"Title changed for story {existing_story.id}",
                extra={
                    "story_id": str(existing_story.id),
                    "old_title": existing_story.title[:50],
                    "new_title": work_item_data["title"][:50]
                }
            )
            return True
        
        # Check description changes
        old_description = existing_story.description or ""
        new_description = work_item_data.get("description") or ""
        if old_description.strip() != new_description.strip():
            logger.debug(
                f"Description changed for story {existing_story.id}",
                extra={
                    "story_id": str(existing_story.id),
                    "description_length_change": len(new_description) - len(old_description)
                }
            )
            return True
        
        # Check acceptance criteria changes
        old_criteria = existing_story.acceptance_criteria or ""
        new_criteria = work_item_data.get("acceptance_criteria") or ""
        if old_criteria.strip() != new_criteria.strip():
            logger.debug(
                f"Acceptance criteria changed for story {existing_story.id}",
                extra={
                    "story_id": str(existing_story.id),
                    "criteria_length_change": len(new_criteria) - len(old_criteria)
                }
            )
            return True
        
        # Check state changes (might affect analysis)
        old_state = existing_story.state or ""
        new_state = work_item_data.get("state") or ""
        if old_state != new_state:
            logger.debug(
                f"State changed for story {existing_story.id}",
                extra={
                    "story_id": str(existing_story.id),
                    "old_state": old_state,
                    "new_state": new_state
                }
            )
            # State changes might not require reanalysis, but we'll track them
            # Only trigger reanalysis for significant state changes
            significant_states = ["Active", "Resolved", "Closed", "Removed"]
            if old_state in significant_states or new_state in significant_states:
                return True
        
        return False
    
    async def _fetch_and_create_feature(
        self,
        client_data,  # ClientData object to avoid SQLAlchemy issues
        project_data,  # ProjectData object to avoid SQLAlchemy issues
        feature_ado_id: str
    ) -> Optional[Feature]:
        """Fetch feature from ADO and create in database."""
        try:
            from app.infrastructure.ado.client import AdoClient
            from app.infrastructure.resilience import get_ado_resilient_client
            
            resilient_client = get_ado_resilient_client()
            
            async def fetch_feature():
                async with AdoClient() as ado_client:
                    feature_items = await ado_client.get_work_items_batch(
                        client_data.organization, [int(feature_ado_id)], client_data.pat
                    )
                    return feature_items[0] if feature_items else None
            
            feature_work_item = await resilient_client.execute(fetch_feature)
            
            if not feature_work_item:
                logger.warning(
                    f"Feature {feature_ado_id} not found in ADO",
                    extra={"feature_ado_id": feature_ado_id}
                )
                return None
            
            # Validate it's actually a feature/epic
            work_item_type = feature_work_item.fields.get("System.WorkItemType", "")
            if work_item_type.lower() not in ["epic", "feature"]:
                logger.warning(
                    f"Work item {feature_ado_id} is not a feature (type: {work_item_type})",
                    extra={
                        "feature_ado_id": feature_ado_id,
                        "work_item_type": work_item_type
                    }
                )
                return None
            
            # Create feature in database
            feature_repo = self.repository_factory.feature_repository()
            feature = await feature_repo.upsert(
                project_id=project_data.id,
                ado_id=feature_ado_id,
                title=feature_work_item.fields.get("System.Title", ""),
                state=feature_work_item.fields.get("System.State"),
                url=feature_work_item.url
            )
            
            return feature
            
        except Exception as e:
            logger.error(
                f"Failed to fetch and create feature {feature_ado_id}: {e}",
                extra={
                    "feature_ado_id": feature_ado_id,
                    "project_id": project_data.id,
                    "error": str(e)
                }
            )
            return None
    
    async def _trigger_analysis(self, story: Story, force_reanalysis: bool = False) -> None:
        """Trigger analysis for a story with INVEST validation and evolution tracking."""
        try:
            analysis_repo = self.repository_factory.analysis_repository()
            story_repo = self.repository_factory.story_repository()
            
            # Create AnalysisEngine with INVEST validation enabled
            analysis_engine = AnalysisEngine(
                analysis_repository=analysis_repo,
                story_repository=story_repo
            )
            
            # Ensure INVEST validation is enabled
            analysis_engine.set_invest_validation(True)
            
            # Get previous score for quality monitoring
            previous_analysis = await analysis_repo.get_latest_by_story(story.id)
            previous_score = previous_analysis.overall_score if previous_analysis else None
            
            # The AnalysisEngine handles INVEST validation and evolution tracking internally
            analysis = await analysis_engine.analyze_story(story, force_reanalysis=force_reanalysis)
            
            # Record quality evolution event with INVEST context
            trigger_reason = "content_change" if force_reanalysis else "new_story"
            await self.quality_monitor.record_analysis_event(
                project_id=story.project_id,
                story_id=story.id,
                old_score=previous_score,
                new_score=analysis.overall_score,
                trigger_reason=trigger_reason
            )
            
            logger.info(
                f"INVEST analysis completed for story {story.id}",
                extra={
                    "story_id": str(story.id),
                    "analysis_id": str(analysis.id),
                    "overall_score": analysis.overall_score,
                    "previous_score": previous_score,
                    "version": analysis.version,
                    "score_delta": analysis.score_delta,
                    "change_reason": analysis.change_reason,
                    "force_reanalysis": force_reanalysis,
                    "has_invest_analysis": analysis.has_invest_analysis(),
                    "has_acceptance_criteria": analysis.has_acceptance_criteria,
                    "penalty_reason": analysis.penalty_reason,
                    "testable_score": analysis.testable_score
                }
            )
            
        except Exception as e:
            logger.error(
                f"INVEST analysis failed for story {story.id}: {e}",
                extra={
                    "story_id": str(story.id),
                    "story_title": story.title[:50],
                    "error": str(e),
                    "force_reanalysis": force_reanalysis
                }
            )
            raise
            raise
    
    async def reanalyze_project_stories(
        self,
        project: Project,
        force_reanalysis: bool = True,
        limit: Optional[int] = None
    ) -> dict:
        """Reanalyze all stories in a project with evolution tracking."""
        logger.info(
            f"Starting reanalysis of stories for project {project.name}",
            extra={
                "project_id": str(project.id),
                "project_name": project.name,
                "force_reanalysis": force_reanalysis,
                "limit": limit
            }
        )
        
        start_time = datetime.utcnow()
        
        # Get stories to reanalyze
        story_repo = self.repository_factory.story_repository()
        stories = await story_repo.get_by_project(project.id)
        
        if limit:
            stories = stories[:limit]
        
        stats = {
            "total_stories": len(stories),
            "successful_analyses": 0,
            "failed_analyses": 0,
            "skipped_analyses": 0,
            "evolution_changes": 0,
            "errors": []
        }
        
        # Process each story
        for story in stories:
            try:
                # Get previous analysis for comparison
                analysis_repo = self.repository_factory.analysis_repository()
                previous_analysis = await analysis_repo.get_latest_by_story(story.id)
                
                # Trigger analysis
                await self._trigger_analysis(story, force_reanalysis=force_reanalysis)
                
                # Get new analysis to check for changes
                new_analysis = await analysis_repo.get_latest_by_story(story.id)
                
                if new_analysis:
                    stats["successful_analyses"] += 1
                    
                    # Check if there was an evolution change
                    if (previous_analysis and new_analysis.version > previous_analysis.version):
                        stats["evolution_changes"] += 1
                        
                        logger.debug(
                            f"Evolution change detected for story {story.id}",
                            extra={
                                "story_id": str(story.id),
                                "old_version": previous_analysis.version,
                                "new_version": new_analysis.version,
                                "score_delta": new_analysis.score_delta,
                                "change_reason": new_analysis.change_reason
                            }
                        )
                else:
                    stats["skipped_analyses"] += 1
                
            except Exception as e:
                stats["failed_analyses"] += 1
                error_info = {
                    "story_id": str(story.id),
                    "story_title": story.title[:50],
                    "error": str(e)
                }
                stats["errors"].append(error_info)
                
                logger.error(
                    f"Failed to reanalyze story {story.id}: {e}",
                    extra=error_info
                )
        
        # Calculate duration
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        stats["duration_seconds"] = duration
        
        logger.info(
            f"Completed reanalysis for project {project.name}",
            extra={
                "project_id": str(project.id),
                "duration_seconds": duration,
                **stats
            }
        )
        
        return stats
    
    async def get_story_evolution_summary(self, story_id: int) -> Optional[dict]:
        """Get evolution summary for a specific story."""
        try:
            evolution = await self.evolution_tracker.get_story_evolution(story_id)
            
            if not evolution:
                return None
            
            return {
                "story_id": evolution.story_id,
                "story_title": evolution.story_title,
                "first_analysis_at": evolution.first_analysis_at.isoformat() if evolution.first_analysis_at else None,
                "last_analysis_at": evolution.last_analysis_at.isoformat() if evolution.last_analysis_at else None,
                "analysis_count": evolution.analysis_count,
                "current_score": evolution.current_score,
                "previous_score": evolution.previous_score,
                "score_delta": evolution.score_delta,
                "trend": evolution.trend,
                "analyses_count": len(evolution.analyses_history)
            }
            
        except Exception as e:
            logger.error(
                f"Failed to get evolution summary for story {story_id}: {e}",
                extra={
                    "story_id": story_id,
                    "error": str(e)
                }
            )
            return None  
  
    async def analyze_story_with_invest(self, story: Story) -> dict:
        """Analyze a single story using INVEST criteria."""
        try:
            analysis_repo = self.repository_factory.analysis_repository()
            story_repo = self.repository_factory.story_repository()
            
            # Create AnalysisEngine with INVEST validation
            analysis_engine = AnalysisEngine(
                analysis_repository=analysis_repo,
                story_repository=story_repo
            )
            
            # Get INVEST analysis
            invest_analysis = await analysis_engine.analyze_story_with_invest(story)
            
            logger.info(
                f"INVEST analysis completed for story {story.id}",
                extra={
                    "story_id": str(story.id),
                    "overall_score": invest_analysis.overall_score,
                    "has_acceptance_criteria": invest_analysis.has_acceptance_criteria,
                    "penalty_reason": invest_analysis.penalty_reason,
                    "invest_scores": invest_analysis.invest_scores.to_dict()
                }
            )
            
            return {
                "story_id": story.id,
                "story_title": story.title,
                "invest_analysis": invest_analysis.to_dict(),
                "quality_level": invest_analysis.quality_level.value,
                "recommendations": invest_analysis.recommendations
            }
            
        except Exception as e:
            logger.error(
                f"INVEST analysis failed for story {story.id}: {e}",
                extra={
                    "story_id": str(story.id),
                    "error": str(e)
                }
            )
            return {
                "story_id": story.id,
                "story_title": story.title,
                "error": str(e),
                "invest_analysis": None
            }
    
    async def get_invest_summary_for_project(self, project_id: int) -> dict:
        """Get INVEST analysis summary for all stories in a project."""
        try:
            story_repo = self.repository_factory.story_repository()
            analysis_repo = self.repository_factory.analysis_repository()
            
            # Get all stories for the project
            stories = await story_repo.get_by_project(project_id)
            
            summary = {
                "project_id": project_id,
                "total_stories": len(stories),
                "stories_with_invest": 0,
                "stories_without_criteria": 0,
                "average_scores": {},
                "score_distribution": {"excellent": 0, "good": 0, "average": 0, "poor": 0, "critical": 0},
                "common_issues": []
            }
            
            invest_scores_sum = {
                "independent": 0, "negotiable": 0, "valuable": 0,
                "estimable": 0, "small": 0, "testable": 0
            }
            
            penalty_reasons = {}
            
            for story in stories:
                # Get latest analysis
                latest_analysis = await analysis_repo.get_latest_by_story(story.id)
                
                if latest_analysis and latest_analysis.has_invest_analysis():
                    summary["stories_with_invest"] += 1
                    
                    # Add to score sums
                    invest_scores = latest_analysis.get_invest_scores()
                    for criterion, score in invest_scores.items():
                        if score is not None:
                            invest_scores_sum[criterion] += score
                    
                    # Count score distribution
                    quality_level = latest_analysis.get_quality_level()
                    summary["score_distribution"][quality_level] += 1
                    
                    # Track acceptance criteria issues
                    if not latest_analysis.has_acceptance_criteria:
                        summary["stories_without_criteria"] += 1
                    
                    # Track penalty reasons
                    if latest_analysis.penalty_reason:
                        penalty_reasons[latest_analysis.penalty_reason] = penalty_reasons.get(
                            latest_analysis.penalty_reason, 0
                        ) + 1
            
            # Calculate averages
            if summary["stories_with_invest"] > 0:
                for criterion in invest_scores_sum:
                    summary["average_scores"][criterion] = round(
                        invest_scores_sum[criterion] / summary["stories_with_invest"], 2
                    )
            
            # Identify common issues
            summary["common_issues"] = [
                {"issue": reason, "count": count}
                for reason, count in penalty_reasons.items()
            ]
            
            logger.info(
                f"INVEST summary generated for project {project_id}",
                extra={
                    "project_id": project_id,
                    "total_stories": summary["total_stories"],
                    "stories_with_invest": summary["stories_with_invest"],
                    "stories_without_criteria": summary["stories_without_criteria"]
                }
            )
            
            return summary
            
        except Exception as e:
            logger.error(
                f"Failed to generate INVEST summary for project {project_id}: {e}",
                extra={
                    "project_id": project_id,
                    "error": str(e)
                }
            )
            return {
                "project_id": project_id,
                "error": str(e)
            }