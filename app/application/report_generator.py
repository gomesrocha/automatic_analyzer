"""Report generation service for creating HTML and other format reports with INVEST metrics."""

import json
import logging
import os
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor

from jinja2 import Environment, FileSystemLoader, Template

from app.domain.entities import Project, Report, Story, Feature, Analysis
from app.domain.invest_value_objects import INVESTMetrics, QualityLevel
from app.application.evolution_tracker import EvolutionTracker, EvolutionMetrics
from app.infrastructure.persistence.repositories import NFRRepository, TestCaseRepository
from app.infrastructure.observability.metrics import MetricsCollector
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    FeatureRepository,
    ProjectRepository,
    ReportRepository,
    StoryRepository
)
from app.settings.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ReportFilters:
    """Filters for report generation."""
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    feature_id: Optional[int] = None
    feature_ids: Optional[List[int]] = None
    min_score: Optional[int] = None
    max_score: Optional[int] = None
    include_unanalyzed: bool = True
    work_item_types: Optional[List[str]] = None
    states: Optional[List[str]] = None
    
    # INVEST-specific filters
    min_invest_score: Optional[float] = None
    max_invest_score: Optional[float] = None
    min_independent_score: Optional[int] = None
    max_independent_score: Optional[int] = None
    min_negotiable_score: Optional[int] = None
    max_negotiable_score: Optional[int] = None
    min_valuable_score: Optional[int] = None
    max_valuable_score: Optional[int] = None
    min_estimable_score: Optional[int] = None
    max_estimable_score: Optional[int] = None
    min_small_score: Optional[int] = None
    max_small_score: Optional[int] = None
    min_testable_score: Optional[int] = None
    max_testable_score: Optional[int] = None
    has_acceptance_criteria: Optional[bool] = None
    exclude_penalized_stories: bool = False


@dataclass
class ReportCustomization:
    """Customization options for report generation."""
    title: Optional[str] = None
    description: Optional[str] = None
    include_evolution: bool = True
    include_feature_breakdown: bool = True
    include_story_details: bool = True
    include_invest_breakdown: bool = True  # New INVEST option
    include_invest_trends: bool = True     # New INVEST trends
    group_by: str = "feature"  # feature, score, state, work_item_type, quality_level
    sort_by: str = "title"  # title, score, date, state, ado_id, invest_score
    sort_order: str = "asc"  # asc, desc
    max_stories_per_feature: Optional[int] = None
    color_scheme: str = "default"  # default, dark, light, high-contrast


@dataclass
class ReportMetrics:
    """Aggregated metrics for a report."""
    total_stories: int
    analyzed_stories: int
    unanalyzed_stories: int
    avg_score: Optional[float]
    coverage_percentage: float
    score_distribution: Dict[int, int]  # score -> count
    features_count: int
    stories_by_feature: Dict[int, int]  # feature_id -> story_count
    # INVEST-specific metrics
    stories_with_invest: int
    stories_without_criteria: int
    invest_coverage: float
    criteria_coverage: float
    avg_invest_scores: Dict[str, float]  # criterion -> average score
    quality_distribution: Dict[str, int]  # quality_level -> count
    common_penalty_reasons: List[Dict[str, int]]  # [{"reason": "missing_criteria", "count": 5}]


@dataclass
class StoryWithAnalysis:
    """Story with its latest analysis and evolution data."""
    story: Story
    latest_analysis: Optional[Analysis]
    evolution: Optional[Dict]  # Evolution summary
    # INVEST-specific data
    invest_scores: Optional[Dict[str, int]] = None
    quality_level: Optional[str] = None
    has_acceptance_criteria: Optional[bool] = None
    penalty_reason: Optional[str] = None


@dataclass
class FeatureWithStories:
    """Feature with its stories and analyses."""
    feature: Feature
    stories: List[StoryWithAnalysis]
    metrics: Dict  # Feature-specific metrics
    # INVEST-specific metrics
    invest_metrics: Optional[Dict] = None


class ReportGenerator:
    """Service for generating various types of reports."""
    
    def __init__(
        self,
        project_repository: ProjectRepository,
        feature_repository: FeatureRepository,
        story_repository: StoryRepository,
        analysis_repository: AnalysisRepository,
        report_repository: ReportRepository,
        evolution_tracker: EvolutionTracker,
        nfr_repository: Optional[NFRRepository] = None,
        test_case_repository: Optional[TestCaseRepository] = None
    ):
        self.project_repository = project_repository
        self.feature_repository = feature_repository
        self.story_repository = story_repository
        self.analysis_repository = analysis_repository
        self.report_repository = report_repository
        self.evolution_tracker = evolution_tracker
        self.nfr_repository = nfr_repository
        self.test_case_repository = test_case_repository
        
        # Initialize Jinja2 environment (lazy loading)
        self.template_env = None
        
        # Output directory will be created when needed
        self.output_dir = Path(settings.reports_output_dir)
    
    def _ensure_template_env(self):
        """Ensure template environment is initialized."""
        if self.template_env is None:
            self.template_env = Environment(
                loader=FileSystemLoader(settings.reports_template_dir),
                autoescape=True
            )
    
    async def _ensure_output_dir(self):
        """Ensure output directory exists."""
        def _mkdir_sync():
            self.output_dir.mkdir(parents=True, exist_ok=True)
        
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            await loop.run_in_executor(executor, _mkdir_sync)
    
    async def _write_file_async(self, file_path: Path, content: str) -> int:
        """Write file content asynchronously to avoid greenlet issues."""
        def _write_sync():
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return os.path.getsize(file_path)
        
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            return await loop.run_in_executor(executor, _write_sync)
    
    async def _write_json_async(self, file_path: Path, data: dict) -> int:
        """Write JSON data asynchronously to avoid greenlet issues."""
        def _write_sync():
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return os.path.getsize(file_path)
        
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            return await loop.run_in_executor(executor, _write_sync)
    
    async def generate_project_report(
        self,
        project_id: int,
        filters: Optional[ReportFilters] = None,
        customization: Optional[ReportCustomization] = None,
        report_type: str = "html",
        title: Optional[str] = None,
        description: Optional[str] = None,
        generated_by: Optional[str] = None
    ) -> Report:
        """Generate a comprehensive project report."""
        logger.info(
            f"Generating {report_type} report for project {project_id}",
            extra={
                "project_id": project_id,
                "report_type": report_type,
                "filters": str(filters) if filters else None
            }
        )
        
        # Track report generation with comprehensive metrics
        with MetricsCollector.track_report_generation(str(project_id), report_type):
            # Get project
            project = await self.project_repository.get_by_id(project_id)
            if not project:
                raise ValueError(f"Project {project_id} not found")
            
            # Set default title if not provided
            if not title:
                if customization and customization.title:
                    title = customization.title
                else:
                    title = f"{project.name} - Quality Analysis Report"
            
            # Set description from customization if not provided
            if not description and customization and customization.description:
                description = customization.description
            
            # Create report record
            report = await self.report_repository.create_report(
                project_id=project_id,
                report_type=report_type,
                title=title,
                description=description,
                filters_json=json.dumps(filters.__dict__, default=str) if filters else None,
                generated_by=generated_by,
                expires_at=datetime.utcnow() + timedelta(hours=settings.reports_cache_ttl_hours)
            )
            
            try:
                # Update status to generating
                await self.report_repository.update_report_status(
                    report.id, "generating"
                )
                
                # Gather report data with timing metrics
                with MetricsCollector.time_report_data_aggregation(str(project_id)):
                    report_data = await self._gather_report_data(project, filters)
                
                # Apply customization
                if customization:
                    report_data = await self._apply_customization(report_data, customization)
                
                # Generate report file
                file_path, file_size = await self._generate_report_file(
                    report, project, report_data, report_type, customization
                )
                
                # Record report metrics
                MetricsCollector.record_report_file_size(report_type, file_size)
                MetricsCollector.record_report_stories_included(
                    str(project_id), 
                    report_type, 
                    len(report_data.get("stories", []))
                )
                
                # Calculate and record complexity score
                complexity_score = self._calculate_report_complexity(report_data)
                MetricsCollector.record_report_complexity_score(
                    str(project_id), 
                    report_type, 
                    complexity_score
                )
                
                # Update report with completion info
                await self.report_repository.update_report_status(
                    report.id,
                    "completed",
                    file_path=file_path,
                    file_size_bytes=file_size
                )
                
                # Update report metrics
                report.total_stories = report_data["metrics"].total_stories
                report.analyzed_stories = report_data["metrics"].analyzed_stories
                report.avg_score = report_data["metrics"].avg_score
                
                logger.info(
                    f"Report generated successfully: {file_path}",
                    extra={
                        "report_id": report.id,
                        "file_size": file_size,
                        "total_stories": report.total_stories,
                        "analyzed_stories": report.analyzed_stories
                    }
                )
                
                return report
                
            except Exception as e:
                logger.error(
                    f"Failed to generate report for project {project_id}: {e}",
                    extra={
                        "report_id": report.id,
                        "error": str(e)
                    }
            )
            
            # Update report with error
            await self.report_repository.update_report_status(
                report.id,
                "failed",
                error_message=str(e)
            )
            
            raise
    
    async def _gather_report_data(
        self,
        project: Project,
        filters: Optional[ReportFilters] = None
    ) -> Dict:
        """Gather all data needed for report generation."""
        logger.debug(f"Gathering report data for project {project.id}")
        
        # Get features for the project
        features = await self.feature_repository.get_by_project(project.id)
        
        # Get stories for the project
        stories = await self.story_repository.get_by_project(project.id)
        

        
        # Apply filters to stories first
        if filters:
            stories = await self._apply_story_filters(stories, filters)
        
        # Get analyses for filtered stories
        story_analyses = {}
        for story in stories:
            latest_analysis = await self.analysis_repository.get_latest_by_story(story.id)
            story_analyses[story.id] = latest_analysis
        
        # Build features with stories
        features_with_stories = []
        for feature in features:
            feature_stories = [s for s in stories if s.feature_id == feature.id]
            
            # Create StoryWithAnalysis objects
            stories_with_analysis = []
            for story in feature_stories:
                analysis = story_analyses.get(story.id)
                evolution = await self._get_story_evolution_summary(story.id)
                
                stories_with_analysis.append(StoryWithAnalysis(
                    story=story,
                    latest_analysis=analysis,
                    evolution=evolution
                ))
            
            # Calculate feature metrics
            feature_metrics = self._calculate_feature_metrics(stories_with_analysis)
            
            features_with_stories.append(FeatureWithStories(
                feature=feature,
                stories=stories_with_analysis,
                metrics=feature_metrics
            ))
        
        # Handle stories without features
        orphaned_stories = [s for s in stories if s.feature_id is None]
        if orphaned_stories:
            orphaned_stories_with_analysis = []
            for story in orphaned_stories:
                analysis = story_analyses.get(story.id)
                evolution = await self._get_story_evolution_summary(story.id)
                
                orphaned_stories_with_analysis.append(StoryWithAnalysis(
                    story=story,
                    latest_analysis=analysis,
                    evolution=evolution
                ))
            
            # Create a virtual "No Feature" group
            features_with_stories.append(FeatureWithStories(
                feature=Feature(
                    id=0,
                    project_id=project.id,
                    ado_id="no-feature",
                    title="Stories without Feature",
                    state="Active",
                    url=None
                ),
                stories=orphaned_stories_with_analysis,
                metrics=self._calculate_feature_metrics(orphaned_stories_with_analysis)
            ))
        
        # Calculate overall metrics
        metrics = self._calculate_report_metrics(stories, story_analyses, features)
        
        # Get evolution data
        evolution = await self.evolution_tracker.get_evolution_metrics(
            project_id=project.id,
            date_from=filters.date_from if filters else None,
            date_to=filters.date_to if filters else None
        )
        
        return {
            "project": project,
            "features": features_with_stories,
            "metrics": metrics,
            "evolution": evolution,
            "filters": filters,
            "generated_at": datetime.utcnow()
        }
    
    async def _apply_story_filters(
        self,
        stories: List[Story],
        filters: ReportFilters
    ) -> List[Story]:
        """Apply filters to story list."""
        filtered_stories = stories
        
        # Filter by single feature
        if filters.feature_id is not None:
            filtered_stories = [s for s in filtered_stories if s.feature_id == filters.feature_id]
        
        # Filter by multiple features
        if filters.feature_ids is not None and len(filters.feature_ids) > 0:
            filtered_stories = [s for s in filtered_stories if s.feature_id in filters.feature_ids]
        
        # Filter by work item types
        if filters.work_item_types is not None and len(filters.work_item_types) > 0:
            filtered_stories = [s for s in filtered_stories if s.work_item_type in filters.work_item_types]
        
        # Filter by states
        if filters.states is not None and len(filters.states) > 0:
            filtered_stories = [s for s in filtered_stories if s.state in filters.states]
        
        # Filter by date range
        if filters.date_from:
            filtered_stories = [s for s in filtered_stories if s.changed_date >= filters.date_from]
        
        if filters.date_to:
            filtered_stories = [s for s in filtered_stories if s.changed_date <= filters.date_to]
        
        # Filter by score (requires getting analyses)
        if filters.min_score is not None or filters.max_score is not None or not filters.include_unanalyzed:
            stories_with_scores = []
            for story in filtered_stories:
                analysis = await self.analysis_repository.get_latest_by_story(story.id)
                
                # Skip unanalyzed stories if not included
                if not filters.include_unanalyzed and not analysis:
                    continue
                
                # Apply score filters
                if analysis and analysis.overall_score is not None:
                    score = analysis.overall_score
                    
                    if filters.min_score is not None and score < filters.min_score:
                        continue
                    
                    if filters.max_score is not None and score > filters.max_score:
                        continue
                
                stories_with_scores.append(story)
            
            filtered_stories = stories_with_scores
        
        return filtered_stories
    
    async def _get_story_evolution_summary(self, story_id: int) -> Optional[Dict]:
        """Get evolution summary for a story."""
        try:
            evolution = await self.evolution_tracker.get_story_evolution(story_id)
            if evolution:
                return {
                    "trend": evolution.trend,
                    "score_delta": evolution.score_delta,
                    "analysis_count": evolution.analysis_count
                }
        except Exception as e:
            logger.warning(f"Failed to get evolution for story {story_id}: {e}")
        
        return None
    
    def _calculate_feature_metrics(
        self,
        stories_with_analysis: List[StoryWithAnalysis]
    ) -> Dict:
        """Calculate metrics for a feature."""
        total_stories = len(stories_with_analysis)
        analyzed_stories = len([s for s in stories_with_analysis if s.latest_analysis])
        
        scores = [
            s.latest_analysis.overall_score
            for s in stories_with_analysis
            if s.latest_analysis and s.latest_analysis.overall_score is not None
        ]
        
        avg_score = sum(scores) / len(scores) if scores else None
        
        return {
            "total_stories": total_stories,
            "analyzed_stories": analyzed_stories,
            "coverage_percentage": (analyzed_stories / total_stories * 100) if total_stories > 0 else 0,
            "avg_score": avg_score,
            "score_count": len(scores)
        }
    
    def _calculate_report_metrics(
        self,
        stories: List[Story],
        story_analyses: Dict[int, Optional[Analysis]],
        features: List[Feature]
    ) -> ReportMetrics:
        """Calculate overall report metrics."""
        total_stories = len(stories)
        analyzed_stories = len([s for s in stories if story_analyses.get(s.id)])
        unanalyzed_stories = total_stories - analyzed_stories
        
        # Calculate average score
        scores = [
            analysis.overall_score
            for analysis in story_analyses.values()
            if analysis and analysis.overall_score is not None
        ]
        
        avg_score = sum(scores) / len(scores) if scores else None
        
        # Calculate coverage percentage
        coverage_percentage = (analyzed_stories / total_stories * 100) if total_stories > 0 else 0
        
        # Calculate score distribution
        score_distribution = {}
        for score in range(1, 6):
            score_distribution[score] = len([s for s in scores if s == score])
        
        # Calculate stories by feature
        stories_by_feature = {}
        for feature in features:
            stories_by_feature[feature.id] = len([s for s in stories if s.feature_id == feature.id])
        
        return ReportMetrics(
            total_stories=total_stories,
            analyzed_stories=analyzed_stories,
            unanalyzed_stories=unanalyzed_stories,
            avg_score=avg_score,
            coverage_percentage=coverage_percentage,
            score_distribution=score_distribution,
            features_count=len(features),
            stories_by_feature=stories_by_feature
        )
    
    async def _generate_report_file(
        self,
        report: Report,
        project: Project,
        report_data: Dict,
        report_type: str,
        customization: Optional[ReportCustomization] = None
    ) -> tuple[str, int]:
        """Generate the actual report file."""
        if report_type == "html":
            return await self._generate_html_report(report, project, report_data, customization)
        elif report_type == "json":
            return await self._generate_json_report(report, project, report_data, customization)
        else:
            raise ValueError(f"Unsupported report type: {report_type}")
    
    async def _generate_html_report(
        self,
        report: Report,
        project: Project,
        report_data: Dict,
        customization: Optional[ReportCustomization] = None
    ) -> tuple[str, int]:
        """Generate HTML report."""
        self._ensure_template_env()
        template = self.template_env.get_template("project_report.html")
        
        # Prepare template context
        context = {
            "project": project,
            "report": report,
            "features": report_data["features"],
            "metrics": report_data["metrics"],
            "evolution": report_data["evolution"],
            "filters": report_data["filters"],
            "customization": customization,
            "generated_at": report_data["generated_at"],
            "filters_applied": self._format_filters_description(report_data["filters"]),
            "customization_applied": self._format_customization_description(customization)
        }
        
        # Render template with timing metrics
        with MetricsCollector.time_report_template_rendering("project_report.html"):
            html_content = template.render(**context)
        
        # Generate file path with customization info
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename_parts = [f"project_{project.id}_report_{timestamp}"]
        
        if customization:
            if customization.group_by != "feature":
                filename_parts.append(f"grouped_by_{customization.group_by}")
            if customization.sort_by != "title":
                filename_parts.append(f"sorted_by_{customization.sort_by}")
        
        filename = "_".join(filename_parts) + ".html"
        await self._ensure_output_dir()
        file_path = self.output_dir / filename
        
        # Write file asynchronously
        file_size = await self._write_file_async(file_path, html_content)
        
        return file_path, file_size
    
    async def _generate_json_report(
        self,
        report: Report,
        project: Project,
        report_data: Dict,
        customization: Optional[ReportCustomization] = None
    ) -> tuple[str, int]:
        """Generate JSON report."""
        # Convert data to JSON-serializable format
        json_data = {
            "project": {
                "id": project.id,
                "name": project.name,
                "client_id": project.client_id
            },
            "report": {
                "id": report.id,
                "title": report.title,
                "generated_at": report_data["generated_at"].isoformat()
            },
            "customization": {
                "group_by": customization.group_by,
                "sort_by": customization.sort_by,
                "sort_order": customization.sort_order,
                "include_evolution": customization.include_evolution,
                "include_feature_breakdown": customization.include_feature_breakdown,
                "include_story_details": customization.include_story_details,
                "max_stories_per_feature": customization.max_stories_per_feature,
                "color_scheme": customization.color_scheme
            } if customization else None,
            "filters": {
                "date_from": report_data["filters"].date_from.isoformat() if report_data["filters"] and report_data["filters"].date_from else None,
                "date_to": report_data["filters"].date_to.isoformat() if report_data["filters"] and report_data["filters"].date_to else None,
                "feature_id": report_data["filters"].feature_id if report_data["filters"] else None,
                "feature_ids": report_data["filters"].feature_ids if report_data["filters"] else None,
                "min_score": report_data["filters"].min_score if report_data["filters"] else None,
                "max_score": report_data["filters"].max_score if report_data["filters"] else None,
                "include_unanalyzed": report_data["filters"].include_unanalyzed if report_data["filters"] else True,
                "work_item_types": report_data["filters"].work_item_types if report_data["filters"] else None,
                "states": report_data["filters"].states if report_data["filters"] else None
            } if report_data["filters"] else None,
            "metrics": {
                "total_stories": report_data["metrics"].total_stories,
                "analyzed_stories": report_data["metrics"].analyzed_stories,
                "avg_score": report_data["metrics"].avg_score,
                "coverage_percentage": report_data["metrics"].coverage_percentage,
                "score_distribution": report_data["metrics"].score_distribution
            },
            "evolution": {
                "improvements": report_data["evolution"].improvements,
                "regressions": report_data["evolution"].regressions,
                "stable": report_data["evolution"].stable,
                "avg_score_change": report_data["evolution"].avg_score_change
            } if report_data["evolution"] else None,
            "features": []
        }
        
        # Add features data
        for feature_data in report_data["features"]:
            feature_json = {
                "id": feature_data.feature.id,
                "title": feature_data.feature.title,
                "state": feature_data.feature.state,
                "metrics": feature_data.metrics,
                "stories": []
            }
            
            for story_data in feature_data.stories:
                story_json = {
                    "id": story_data.story.id,
                    "ado_id": story_data.story.ado_id,
                    "title": story_data.story.title,
                    "description": story_data.story.description,
                    "state": story_data.story.state,
                    "work_item_type": story_data.story.work_item_type,
                    "latest_analysis": {
                        "overall_score": story_data.latest_analysis.overall_score,
                        "created_at": story_data.latest_analysis.created_at.isoformat(),
                        "model_name": story_data.latest_analysis.model_name
                    } if story_data.latest_analysis else None,
                    "evolution": story_data.evolution
                }
                feature_json["stories"].append(story_json)
            
            json_data["features"].append(feature_json)
        
        # Generate file path with customization info
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename_parts = [f"project_{project.id}_report_{timestamp}"]
        
        if customization:
            if customization.group_by != "feature":
                filename_parts.append(f"grouped_by_{customization.group_by}")
            if customization.sort_by != "title":
                filename_parts.append(f"sorted_by_{customization.sort_by}")
        
        filename = "_".join(filename_parts) + ".json"
        await self._ensure_output_dir()
        file_path = self.output_dir / filename
        
        # Write file asynchronously
        file_size = await self._write_json_async(file_path, json_data)
        
        return file_path, file_size
    
    async def _apply_customization(
        self,
        report_data: Dict,
        customization: ReportCustomization
    ) -> Dict:
        """Apply customization options to report data."""
        logger.debug("Applying report customization")
        
        # Apply sorting and grouping
        if customization.group_by or customization.sort_by:
            report_data["features"] = await self._apply_sorting_and_grouping(
                report_data["features"], customization
            )
        
        # Apply story limits per feature
        if customization.max_stories_per_feature:
            for feature_data in report_data["features"]:
                if len(feature_data.stories) > customization.max_stories_per_feature:
                    # Sort stories by score (best first) before limiting
                    sorted_stories = sorted(
                        feature_data.stories,
                        key=lambda s: s.latest_analysis.overall_score if s.latest_analysis and s.latest_analysis.overall_score else 0,
                        reverse=True
                    )
                    feature_data.stories = sorted_stories[:customization.max_stories_per_feature]
                    
                    # Update metrics after limiting
                    feature_data.metrics = self._calculate_feature_metrics(feature_data.stories)
        
        # Add customization info to report data
        report_data["customization"] = customization
        
        return report_data
    
    async def _apply_sorting_and_grouping(
        self,
        features_with_stories: List[FeatureWithStories],
        customization: ReportCustomization
    ) -> List[FeatureWithStories]:
        """Apply sorting and grouping to features and stories."""
        
        # Sort stories within each feature
        for feature_data in features_with_stories:
            feature_data.stories = self._sort_stories(feature_data.stories, customization)
        
        # Sort features
        if customization.sort_by in ["title", "score"]:
            reverse_order = customization.sort_order == "desc"
            
            if customization.sort_by == "title":
                features_with_stories.sort(
                    key=lambda f: f.feature.title.lower(),
                    reverse=reverse_order
                )
            elif customization.sort_by == "score":
                features_with_stories.sort(
                    key=lambda f: f.metrics.get("avg_score", 0) or 0,
                    reverse=reverse_order
                )
        
        # Apply grouping if different from default
        if customization.group_by != "feature":
            features_with_stories = await self._regroup_data(features_with_stories, customization.group_by)
        
        return features_with_stories
    
    def _sort_stories(
        self,
        stories: List[StoryWithAnalysis],
        customization: ReportCustomization
    ) -> List[StoryWithAnalysis]:
        """Sort stories based on customization options."""
        reverse_order = customization.sort_order == "desc"
        
        if customization.sort_by == "title":
            return sorted(stories, key=lambda s: s.story.title.lower(), reverse=reverse_order)
        elif customization.sort_by == "score":
            return sorted(
                stories,
                key=lambda s: s.latest_analysis.overall_score if s.latest_analysis and s.latest_analysis.overall_score else 0,
                reverse=reverse_order
            )
        elif customization.sort_by == "date":
            return sorted(stories, key=lambda s: s.story.changed_date, reverse=reverse_order)
        elif customization.sort_by == "state":
            return sorted(stories, key=lambda s: s.story.state, reverse=reverse_order)
        elif customization.sort_by == "ado_id":
            return sorted(stories, key=lambda s: s.story.ado_id, reverse=reverse_order)
        else:
            return stories
    
    async def _regroup_data(
        self,
        features_with_stories: List[FeatureWithStories],
        group_by: str
    ) -> List[FeatureWithStories]:
        """Regroup data by different criteria."""
        if group_by == "score":
            return await self._group_by_score(features_with_stories)
        elif group_by == "state":
            return await self._group_by_state(features_with_stories)
        elif group_by == "work_item_type":
            return await self._group_by_work_item_type(features_with_stories)
        else:
            return features_with_stories
    
    async def _group_by_score(
        self,
        features_with_stories: List[FeatureWithStories]
    ) -> List[FeatureWithStories]:
        """Group stories by score ranges."""
        score_groups = {
            "Excellent (5)": [],
            "Good (4)": [],
            "Average (3)": [],
            "Poor (2)": [],
            "Very Poor (1)": [],
            "Unanalyzed": []
        }
        
        # Collect all stories
        all_stories = []
        for feature_data in features_with_stories:
            all_stories.extend(feature_data.stories)
        
        # Group by score
        for story in all_stories:
            if story.latest_analysis and story.latest_analysis.overall_score:
                score = story.latest_analysis.overall_score
                if score == 5:
                    score_groups["Excellent (5)"].append(story)
                elif score == 4:
                    score_groups["Good (4)"].append(story)
                elif score == 3:
                    score_groups["Average (3)"].append(story)
                elif score == 2:
                    score_groups["Poor (2)"].append(story)
                elif score == 1:
                    score_groups["Very Poor (1)"].append(story)
            else:
                score_groups["Unanalyzed"].append(story)
        
        # Create virtual features for each score group
        grouped_features = []
        for group_name, stories in score_groups.items():
            if stories:  # Only include non-empty groups
                virtual_feature = Feature(
                    id=0,
                    project_id=stories[0].story.project_id,
                    ado_id=f"score-group-{group_name.lower().replace(' ', '-')}",
                    title=group_name,
                    state="Active",
                    url=None
                )
                
                grouped_features.append(FeatureWithStories(
                    feature=virtual_feature,
                    stories=stories,
                    metrics=self._calculate_feature_metrics(stories)
                ))
        
        return grouped_features
    
    async def _group_by_state(
        self,
        features_with_stories: List[FeatureWithStories]
    ) -> List[FeatureWithStories]:
        """Group stories by state."""
        state_groups = {}
        
        # Collect all stories and group by state
        for feature_data in features_with_stories:
            for story in feature_data.stories:
                state = story.story.state
                if state not in state_groups:
                    state_groups[state] = []
                state_groups[state].append(story)
        
        # Create virtual features for each state
        grouped_features = []
        for state, stories in state_groups.items():
            virtual_feature = Feature(
                id=0,
                project_id=stories[0].story.project_id,
                ado_id=f"state-{state.lower().replace(' ', '-')}",
                title=f"State: {state}",
                state="Active",
                url=None
            )
            
            grouped_features.append(FeatureWithStories(
                feature=virtual_feature,
                stories=stories,
                metrics=self._calculate_feature_metrics(stories)
            ))
        
        return grouped_features
    
    async def _group_by_work_item_type(
        self,
        features_with_stories: List[FeatureWithStories]
    ) -> List[FeatureWithStories]:
        """Group stories by work item type."""
        type_groups = {}
        
        # Collect all stories and group by work item type
        for feature_data in features_with_stories:
            for story in feature_data.stories:
                work_item_type = story.story.work_item_type
                if work_item_type not in type_groups:
                    type_groups[work_item_type] = []
                type_groups[work_item_type].append(story)
        
        # Create virtual features for each work item type
        grouped_features = []
        for work_item_type, stories in type_groups.items():
            virtual_feature = Feature(
                id=0,
                project_id=stories[0].story.project_id,
                ado_id=f"type-{work_item_type.lower().replace(' ', '-')}",
                title=f"Type: {work_item_type}",
                state="Active",
                url=None
            )
            
            grouped_features.append(FeatureWithStories(
                feature=virtual_feature,
                stories=stories,
                metrics=self._calculate_feature_metrics(stories)
            ))
        
        return grouped_features
    
    def _format_filters_description(self, filters: Optional[ReportFilters]) -> Optional[str]:
        """Format filters into human-readable description."""
        if not filters:
            return None
        
        descriptions = []
        
        if filters.date_from:
            descriptions.append(f"From {filters.date_from.strftime('%Y-%m-%d')}")
        
        if filters.date_to:
            descriptions.append(f"To {filters.date_to.strftime('%Y-%m-%d')}")
        
        if filters.feature_id:
            descriptions.append(f"Feature ID {filters.feature_id}")
        
        if filters.feature_ids:
            descriptions.append(f"Features: {', '.join(map(str, filters.feature_ids))}")
        
        if filters.work_item_types:
            descriptions.append(f"Types: {', '.join(filters.work_item_types)}")
        
        if filters.states:
            descriptions.append(f"States: {', '.join(filters.states)}")
        
        if filters.min_score:
            descriptions.append(f"Min Score {filters.min_score}")
        
        if filters.max_score:
            descriptions.append(f"Max Score {filters.max_score}")
        
        if not filters.include_unanalyzed:
            descriptions.append("Analyzed stories only")
        
        return ", ".join(descriptions) if descriptions else None
    
    def _format_customization_description(self, customization: Optional[ReportCustomization]) -> Optional[str]:
        """Format customization into human-readable description."""
        if not customization:
            return None
        
        descriptions = []
        
        if customization.group_by != "feature":
            descriptions.append(f"Grouped by {customization.group_by}")
        
        if customization.sort_by != "title":
            descriptions.append(f"Sorted by {customization.sort_by} ({customization.sort_order})")
        
        if customization.max_stories_per_feature:
            descriptions.append(f"Max {customization.max_stories_per_feature} stories per feature")
        
        if not customization.include_evolution:
            descriptions.append("Evolution tracking disabled")
        
        if not customization.include_feature_breakdown:
            descriptions.append("Feature breakdown disabled")
        
        if not customization.include_story_details:
            descriptions.append("Story details disabled")
        
        if customization.color_scheme != "default":
            descriptions.append(f"Color scheme: {customization.color_scheme}")
        
        return ", ".join(descriptions) if descriptions else None
    
    async def get_report_by_id(self, report_id: int) -> Optional[Report]:
        """Get report by ID."""
        return await self.report_repository.get_by_id(report_id)
    
    async def list_project_reports(
        self,
        project_id: int,
        active_only: bool = False
    ) -> List[Report]:
        """List reports for a project."""
        if active_only:
            return await self.report_repository.get_active_reports(project_id)
        else:
            return await self.report_repository.get_by_project(project_id)
    
    async def cleanup_expired_reports(self) -> int:
        """Clean up expired reports and their files."""
        logger.info("Starting cleanup of expired reports")
        
        # Get expired reports
        expired_reports = await self.report_repository.cleanup_expired_reports()
        
        # TODO: Also delete the actual files from disk
        # This would require tracking file paths and ensuring safe deletion
        
        logger.info(f"Cleaned up {expired_reports} expired reports")
        return expired_reports
    
    async def preview_project_report(
        self,
        project_id: int,
        filters: Optional[ReportFilters] = None
    ) -> Dict:
        """Generate a preview of what would be included in a report."""
        logger.debug(f"Generating report preview for project {project_id}")
        
        # Get project
        project = await self.project_repository.get_by_id(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")
        
        # Get basic data (similar to report generation but lighter)
        features = await self.feature_repository.get_by_project(project.id)
        stories = await self.story_repository.get_by_project(project.id)
        
        # Apply filters
        if filters:
            stories = await self._apply_story_filters(stories, filters)
        
        # Get sample analyses
        story_analyses = {}
        sample_stories = stories[:10]  # Only sample first 10 for preview
        
        for story in sample_stories:
            latest_analysis = await self.analysis_repository.get_latest_by_story(story.id)
            story_analyses[story.id] = latest_analysis
        
        # Calculate metrics
        metrics = self._calculate_report_metrics(stories, story_analyses, features)
        
        # Get evolution data
        evolution = await self.evolution_tracker.get_evolution_metrics(
            project_id=project.id,
            date_from=filters.date_from if filters else None,
            date_to=filters.date_to if filters else None
        )
        
        # Estimate file size and generation time
        estimated_file_size_kb = self._estimate_file_size(len(stories), len(features))
        estimated_generation_time_seconds = self._estimate_generation_time(len(stories))
        
        # Create sample stories data
        stories_sample = []
        for story in sample_stories:
            analysis = story_analyses.get(story.id)
            stories_sample.append({
                "id": story.id,
                "ado_id": story.ado_id,
                "title": story.title,
                "state": story.state,
                "work_item_type": story.work_item_type,
                "score": analysis.overall_score if analysis else None,
                "analyzed": analysis is not None
            })
        
        return {
            "metrics": {
                "total_stories": metrics.total_stories,
                "analyzed_stories": metrics.analyzed_stories,
                "unanalyzed_stories": metrics.unanalyzed_stories,
                "avg_score": metrics.avg_score,
                "coverage_percentage": metrics.coverage_percentage,
                "score_distribution": metrics.score_distribution,
                "features_count": metrics.features_count,
                "stories_by_feature": metrics.stories_by_feature
            },
            "evolution": {
                "total_changes": evolution.improvements + evolution.regressions + evolution.stable if evolution else 0,
                "improvements": evolution.improvements if evolution else 0,
                "regressions": evolution.regressions if evolution else 0,
                "stable": evolution.stable if evolution else 0,
                "avg_score_change": evolution.avg_score_change if evolution else 0,
                "most_improved_stories": evolution.most_improved_stories[:5] if evolution else [],
                "most_regressed_stories": evolution.most_regressed_stories[:5] if evolution else [],
                "period_start": evolution.period_start if evolution else None,
                "period_end": evolution.period_end if evolution else None
            } if evolution else None,
            "estimated_file_size_kb": estimated_file_size_kb,
            "estimated_generation_time_seconds": estimated_generation_time_seconds,
            "stories_sample": stories_sample
        }
    
    def _estimate_file_size(self, story_count: int, feature_count: int) -> int:
        """Estimate report file size in KB."""
        # Base HTML template size
        base_size_kb = 50
        
        # Estimate per story (HTML with analysis)
        per_story_kb = 2
        
        # Estimate per feature
        per_feature_kb = 1
        
        # Chart and CSS overhead
        chart_overhead_kb = 20
        
        estimated_kb = base_size_kb + (story_count * per_story_kb) + (feature_count * per_feature_kb) + chart_overhead_kb
        
        return max(estimated_kb, 10)  # Minimum 10KB
    
    def _estimate_generation_time(self, story_count: int) -> int:
        """Estimate report generation time in seconds."""
        # Base processing time
        base_time_seconds = 2
        
        # Time per story (database queries, template rendering)
        per_story_seconds = 0.1
        
        # Template rendering overhead
        template_overhead_seconds = 1
        
        estimated_seconds = base_time_seconds + (story_count * per_story_seconds) + template_overhead_seconds
        
        return max(int(estimated_seconds), 1)  # Minimum 1 second
    
    def _calculate_report_complexity(self, report_data: Dict) -> int:
        """Calculate report complexity score based on data volume and structure."""
        complexity_score = 0
        
        # Base complexity
        complexity_score += 1
        
        # Story count contribution (0-50 points)
        story_count = len(report_data.get("stories", []))
        complexity_score += min(story_count // 10, 50)
        
        # Feature count contribution (0-25 points)
        feature_count = len(report_data.get("features", []))
        complexity_score += min(feature_count * 2, 25)
        
        # Analysis count contribution (0-30 points)
        analysis_count = len(report_data.get("analyses", []))
        complexity_score += min(analysis_count // 5, 30)
        
        # Evolution data contribution (0-20 points)
        evolution_data = report_data.get("evolution", {})
        if evolution_data:
            evolution_entries = len(evolution_data.get("timeline", []))
            complexity_score += min(evolution_entries // 3, 20)
        
        # Filters complexity (0-15 points)
        filters = report_data.get("filters")
        if filters:
            filter_complexity = 0
            if hasattr(filters, 'date_from') and filters.date_from:
                filter_complexity += 3
            if hasattr(filters, 'feature_ids') and filters.feature_ids:
                filter_complexity += len(filters.feature_ids)
            if hasattr(filters, 'min_score') or hasattr(filters, 'max_score'):
                filter_complexity += 2
            complexity_score += min(filter_complexity, 15)
        
        # Customization complexity (0-10 points)
        customization = report_data.get("customization")
        if customization:
            custom_complexity = 0
            if hasattr(customization, 'include_evolution') and customization.include_evolution:
                custom_complexity += 3
            if hasattr(customization, 'group_by') and customization.group_by != "feature":
                custom_complexity += 2
            if hasattr(customization, 'sort_by') and customization.sort_by != "title":
                custom_complexity += 2
            complexity_score += min(custom_complexity, 10)
        
        return min(complexity_score, 500)  # Cap at 500 for very complex reports    

    def _calculate_invest_metrics(
        self, 
        stories_with_analysis: List[StoryWithAnalysis]
    ) -> Dict:
        """Calculate INVEST-specific metrics for stories."""
        
        total_stories = len(stories_with_analysis)
        stories_with_invest = 0
        stories_without_criteria = 0
        
        invest_scores_sum = {
            'independent': 0, 'negotiable': 0, 'valuable': 0,
            'estimable': 0, 'small': 0, 'testable': 0
        }
        invest_scores_count = {
            'independent': 0, 'negotiable': 0, 'valuable': 0,
            'estimable': 0, 'small': 0, 'testable': 0
        }
        
        quality_distribution = {
            'excellent': 0, 'good': 0, 'average': 0, 'poor': 0, 'critical': 0
        }
        
        penalty_reasons = {}
        
        for story_analysis in stories_with_analysis:
            analysis = story_analysis.latest_analysis
            
            if analysis and analysis.has_invest_analysis():
                stories_with_invest += 1
                
                # Aggregate INVEST scores
                invest_scores = analysis.get_invest_scores()
                for criterion, score in invest_scores.items():
                    if score is not None:
                        invest_scores_sum[criterion] += score
                        invest_scores_count[criterion] += 1
                
                # Count quality levels
                quality_level = analysis.get_quality_level()
                if quality_level in quality_distribution:
                    quality_distribution[quality_level] += 1
                
                # Track acceptance criteria
                if not analysis.has_acceptance_criteria:
                    stories_without_criteria += 1
                
                # Track penalty reasons
                if analysis.penalty_reason:
                    penalty_reasons[analysis.penalty_reason] = penalty_reasons.get(
                        analysis.penalty_reason, 0
                    ) + 1
        
        # Calculate averages
        avg_invest_scores = {}
        for criterion in invest_scores_sum:
            if invest_scores_count[criterion] > 0:
                avg_invest_scores[criterion] = round(
                    invest_scores_sum[criterion] / invest_scores_count[criterion], 2
                )
            else:
                avg_invest_scores[criterion] = 0.0
        
        # Calculate coverage percentages
        invest_coverage = stories_with_invest / total_stories if total_stories > 0 else 0.0
        criteria_coverage = (total_stories - stories_without_criteria) / total_stories if total_stories > 0 else 0.0
        
        # Format penalty reasons
        common_penalty_reasons = [
            {"reason": reason, "count": count}
            for reason, count in sorted(penalty_reasons.items(), key=lambda x: x[1], reverse=True)
        ]
        
        return {
            'stories_with_invest': stories_with_invest,
            'stories_without_criteria': stories_without_criteria,
            'invest_coverage': round(invest_coverage, 3),
            'criteria_coverage': round(criteria_coverage, 3),
            'avg_invest_scores': avg_invest_scores,
            'quality_distribution': quality_distribution,
            'common_penalty_reasons': common_penalty_reasons[:5]  # Top 5 issues
        }
    
    def _enhance_story_with_invest_data(self, story_analysis: StoryWithAnalysis) -> StoryWithAnalysis:
        """Enhance story analysis with INVEST-specific data."""
        
        if story_analysis.latest_analysis and story_analysis.latest_analysis.has_invest_analysis():
            analysis = story_analysis.latest_analysis
            
            story_analysis.invest_scores = analysis.get_invest_scores()
            story_analysis.quality_level = analysis.get_quality_level()
            story_analysis.has_acceptance_criteria = analysis.has_acceptance_criteria
            story_analysis.penalty_reason = analysis.penalty_reason
        else:
            story_analysis.invest_scores = None
            story_analysis.quality_level = "unknown"
            story_analysis.has_acceptance_criteria = None
            story_analysis.penalty_reason = None
        
        return story_analysis
    
    def _apply_invest_filters(
        self, 
        stories_with_analysis: List[StoryWithAnalysis], 
        filters: ReportFilters
    ) -> List[StoryWithAnalysis]:
        """Apply INVEST-specific filters to stories."""
        
        filtered_stories = stories_with_analysis
        
        # Filter by quality levels
        if filters.quality_levels:
            filtered_stories = [
                story for story in filtered_stories
                if story.quality_level in filters.quality_levels
            ]
        
        # Filter by acceptance criteria presence
        if filters.has_acceptance_criteria is not None:
            filtered_stories = [
                story for story in filtered_stories
                if story.has_acceptance_criteria == filters.has_acceptance_criteria
            ]
        
        # Filter by penalty reasons
        if filters.penalty_reasons:
            filtered_stories = [
                story for story in filtered_stories
                if story.penalty_reason in filters.penalty_reasons
            ]
        
        # Filter by minimum INVEST scores
        if filters.min_invest_score:
            def meets_invest_criteria(story):
                if not story.invest_scores:
                    return False
                
                for criterion, min_score in filters.min_invest_score.items():
                    story_score = story.invest_scores.get(criterion, 0)
                    if story_score < min_score:
                        return False
                return True
            
            filtered_stories = [
                story for story in filtered_stories
                if meets_invest_criteria(story)
            ]
        
        return filtered_stories
    
    def _sort_stories_by_invest(
        self, 
        stories_with_analysis: List[StoryWithAnalysis], 
        sort_by: str, 
        sort_order: str
    ) -> List[StoryWithAnalysis]:
        """Sort stories by INVEST-related criteria."""
        
        reverse = sort_order.lower() == "desc"
        
        if sort_by == "invest_score":
            # Sort by average INVEST score
            def get_invest_average(story):
                if not story.invest_scores:
                    return 0
                scores = [score for score in story.invest_scores.values() if score is not None]
                return sum(scores) / len(scores) if scores else 0
            
            return sorted(stories_with_analysis, key=get_invest_average, reverse=reverse)
        
        elif sort_by == "quality_level":
            # Sort by quality level (excellent -> critical)
            quality_order = {"excellent": 5, "good": 4, "average": 3, "poor": 2, "critical": 1, "unknown": 0}
            
            def get_quality_score(story):
                return quality_order.get(story.quality_level, 0)
            
            return sorted(stories_with_analysis, key=get_quality_score, reverse=reverse)
        
        elif sort_by == "testable_score":
            # Sort by testable score specifically
            def get_testable_score(story):
                if story.invest_scores and "testable" in story.invest_scores:
                    return story.invest_scores["testable"] or 0
                return 0
            
            return sorted(stories_with_analysis, key=get_testable_score, reverse=reverse)
        
        elif sort_by == "has_criteria":
            # Sort by acceptance criteria presence
            def has_criteria_sort_key(story):
                if story.has_acceptance_criteria is None:
                    return -1
                return 1 if story.has_acceptance_criteria else 0
            
            return sorted(stories_with_analysis, key=has_criteria_sort_key, reverse=reverse)
        
        # Default sorting (existing logic)
        return stories_with_analysis
    
    def generate_invest_summary_report(
        self,
        project_id: int,
        filters: Optional[ReportFilters] = None,
        customization: Optional[ReportCustomization] = None
    ) -> Dict:
        """Generate a summary report focused on INVEST metrics."""
        
        try:
            logger.info(f"Generating INVEST summary report for project {project_id}")
            
            # Get project
            project = await self.project_repository.get_by_id(project_id)
            if not project:
                raise ValueError(f"Project {project_id} not found")
            
            # Get stories with analysis
            stories_with_analysis = await self._get_stories_with_analysis(
                project_id, filters or ReportFilters()
            )
            
            # Enhance with INVEST data
            for story_analysis in stories_with_analysis:
                self._enhance_story_with_invest_data(story_analysis)
            
            # Apply INVEST filters
            if filters:
                stories_with_analysis = self._apply_invest_filters(stories_with_analysis, filters)
            
            # Calculate INVEST metrics
            invest_metrics = self._calculate_invest_metrics(stories_with_analysis)
            
            # Group by quality level
            stories_by_quality = {}
            for story_analysis in stories_with_analysis:
                quality = story_analysis.quality_level
                if quality not in stories_by_quality:
                    stories_by_quality[quality] = []
                stories_by_quality[quality].append(story_analysis)
            
            # Identify problem areas
            problem_areas = []
            
            if invest_metrics['stories_without_criteria'] > 0:
                problem_areas.append({
                    "issue": "Stories without acceptance criteria",
                    "count": invest_metrics['stories_without_criteria'],
                    "percentage": round(invest_metrics['stories_without_criteria'] / len(stories_with_analysis) * 100, 1)
                })
            
            # Low scoring criteria
            for criterion, avg_score in invest_metrics['avg_invest_scores'].items():
                if avg_score < 2.5:  # Below average
                    problem_areas.append({
                        "issue": f"Low {criterion} scores",
                        "average_score": avg_score,
                        "criterion": criterion
                    })
            
            return {
                "project_id": project_id,
                "project_name": project.name,
                "generated_at": datetime.utcnow().isoformat(),
                "total_stories": len(stories_with_analysis),
                "invest_metrics": invest_metrics,
                "stories_by_quality": {
                    quality: len(stories) for quality, stories in stories_by_quality.items()
                },
                "problem_areas": problem_areas,
                "recommendations": self._generate_invest_recommendations(invest_metrics, problem_areas)
            }
            
        except Exception as e:
            logger.error(f"Failed to generate INVEST summary report: {e}")
            raise
    
    def _generate_invest_recommendations(self, invest_metrics: Dict, problem_areas: List[Dict]) -> List[str]:
        """Generate recommendations based on INVEST metrics."""
        
        recommendations = []
        
        # Acceptance criteria recommendations
        if invest_metrics['stories_without_criteria'] > 0:
            percentage = invest_metrics['stories_without_criteria'] / (invest_metrics['stories_with_invest'] or 1) * 100
            if percentage > 20:
                recommendations.append(
                    f"CRITICAL: {percentage:.1f}% of stories lack acceptance criteria. "
                    "Focus on adding clear, testable acceptance criteria to improve story quality."
                )
            else:
                recommendations.append(
                    "Add acceptance criteria to remaining stories to improve testability."
                )
        
        # Low scoring criteria recommendations
        for criterion, avg_score in invest_metrics['avg_invest_scores'].items():
            if avg_score < 2.0:
                recommendations.append(
                    f"Improve {criterion} scores (current average: {avg_score:.1f}). "
                    f"Focus on making stories more {criterion.lower()}."
                )
        
        # Quality distribution recommendations
        quality_dist = invest_metrics['quality_distribution']
        poor_and_critical = quality_dist.get('poor', 0) + quality_dist.get('critical', 0)
        total_with_quality = sum(quality_dist.values())
        
        if total_with_quality > 0 and poor_and_critical / total_with_quality > 0.3:
            recommendations.append(
                "High percentage of poor/critical quality stories. "
                "Consider story refinement sessions to improve overall quality."
            )
        
        # Coverage recommendations
        if invest_metrics['invest_coverage'] < 0.8:
            recommendations.append(
                f"INVEST analysis coverage is {invest_metrics['invest_coverage']:.1%}. "
                "Run analysis on remaining stories to get complete quality picture."
            )
        
        return recommendations[:5]  # Limit to top 5 recommendations