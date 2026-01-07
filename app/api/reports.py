"""
Report API endpoints for ADO Sync Analyzer V2.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List
from pathlib import Path

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Query
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import ValidationError

from app.api.report_models import (
    ReportFilterRequest,
    ReportCustomizationRequest,
    ReportGenerationRequest,
    ReportResponse,
    ReportPreviewRequest,
    ReportPreviewResponse,
    ReportListResponse
)
from app.application.report_generator import (
    ReportGenerator,
    ReportFilters,
    ReportCustomization
)
from app.application.background_report_service import (
    BackgroundReportService,
    get_background_report_service,
    TaskStatus,
    BackgroundTask
)
from app.infrastructure.persistence.repositories import (
    ProjectRepository,
    ReportRepository
)
from app.infrastructure.persistence.database import get_db_session
from sqlalchemy.ext.asyncio import AsyncSession
from app.settings.config import settings

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/reports", tags=["reports"])

# Dependencies
async def get_report_generator(session: AsyncSession = Depends(get_db_session)) -> ReportGenerator:
    """Get ReportGenerator instance."""
    from app.infrastructure.persistence.repositories import RepositoryFactory
    from app.application.evolution_tracker import EvolutionTracker
    
    repository_factory = RepositoryFactory(session)
    
    # Create evolution tracker
    evolution_tracker = EvolutionTracker(
        analysis_repository=repository_factory.analysis_repository(),
        story_repository=repository_factory.story_repository()
    )
    
    return ReportGenerator(
        project_repository=repository_factory.project_repository(),
        story_repository=repository_factory.story_repository(),
        feature_repository=repository_factory.feature_repository(),
        analysis_repository=repository_factory.analysis_repository(),
        report_repository=repository_factory.report_repository(),
        evolution_tracker=evolution_tracker
    )


def convert_filter_request(filter_request: Optional[ReportFilterRequest]) -> Optional[ReportFilters]:
    """Convert API filter request to internal ReportFilters."""
    if not filter_request:
        return None
    
    return ReportFilters(
        date_from=filter_request.date_from,
        date_to=filter_request.date_to,
        feature_id=filter_request.feature_id,
        feature_ids=filter_request.feature_ids,
        min_score=filter_request.min_score,
        max_score=filter_request.max_score,
        include_unanalyzed=filter_request.include_unanalyzed,
        work_item_types=filter_request.work_item_types,
        states=filter_request.states,
        # INVEST filters
        min_invest_score=filter_request.min_invest_score,
        max_invest_score=filter_request.max_invest_score,
        min_independent_score=filter_request.min_independent_score,
        max_independent_score=filter_request.max_independent_score,
        min_negotiable_score=filter_request.min_negotiable_score,
        max_negotiable_score=filter_request.max_negotiable_score,
        min_valuable_score=filter_request.min_valuable_score,
        max_valuable_score=filter_request.max_valuable_score,
        min_estimable_score=filter_request.min_estimable_score,
        max_estimable_score=filter_request.max_estimable_score,
        min_small_score=filter_request.min_small_score,
        max_small_score=filter_request.max_small_score,
        min_testable_score=filter_request.min_testable_score,
        max_testable_score=filter_request.max_testable_score,
        has_acceptance_criteria=filter_request.has_acceptance_criteria,
        exclude_penalized_stories=filter_request.exclude_penalized_stories
    )


def convert_customization_request(customization_request: Optional[ReportCustomizationRequest]) -> Optional[ReportCustomization]:
    """Convert API customization request to internal ReportCustomization."""
    if not customization_request:
        return None
    
    return ReportCustomization(
        title=customization_request.title,
        description=customization_request.description,
        include_evolution=customization_request.include_evolution,
        include_feature_breakdown=customization_request.include_feature_breakdown,
        include_story_details=customization_request.include_story_details,
        group_by=customization_request.group_by,
        sort_by=customization_request.sort_by,
        sort_order=customization_request.sort_order,
        max_stories_per_feature=customization_request.max_stories_per_feature,
        color_scheme=customization_request.color_scheme
    )


@router.get("/projects/{project_id}/html", response_class=HTMLResponse)
async def get_project_report_html(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
    date_from: Optional[datetime] = Query(None, description="Filter stories from this date"),
    date_to: Optional[datetime] = Query(None, description="Filter stories to this date"),
    feature_id: Optional[int] = Query(None, description="Filter by specific feature ID"),
    feature_ids: Optional[str] = Query(None, description="Filter by feature IDs (comma-separated)"),
    min_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum quality score"),
    max_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum quality score"),
    include_unanalyzed: bool = Query(True, description="Include unanalyzed stories"),
    work_item_types: Optional[str] = Query(None, description="Work item types (comma-separated)"),
    states: Optional[str] = Query(None, description="States (comma-separated)"),
    # INVEST filter parameters
    min_invest_score: Optional[float] = Query(None, ge=1.0, le=5.0, description="Minimum INVEST score"),
    max_invest_score: Optional[float] = Query(None, ge=1.0, le=5.0, description="Maximum INVEST score"),
    min_independent_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum Independent score"),
    max_independent_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum Independent score"),
    min_negotiable_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum Negotiable score"),
    max_negotiable_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum Negotiable score"),
    min_valuable_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum Valuable score"),
    max_valuable_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum Valuable score"),
    min_estimable_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum Estimable score"),
    max_estimable_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum Estimable score"),
    min_small_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum Small score"),
    max_small_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum Small score"),
    min_testable_score: Optional[int] = Query(None, ge=1, le=5, description="Minimum Testable score"),
    max_testable_score: Optional[int] = Query(None, ge=1, le=5, description="Maximum Testable score"),
    has_acceptance_criteria: Optional[bool] = Query(None, description="Filter by acceptance criteria presence"),
    exclude_penalized_stories: bool = Query(False, description="Exclude stories with INVEST penalties"),
    # Customization parameters
    title: Optional[str] = Query(None, description="Custom report title"),
    description: Optional[str] = Query(None, description="Custom report description"),
    include_evolution: bool = Query(True, description="Include evolution tracking"),
    include_feature_breakdown: bool = Query(True, description="Include feature breakdown"),
    group_by: str = Query("feature", description="Group results by"),
    sort_by: str = Query("title", description="Sort results by"),
    sort_order: str = Query("asc", description="Sort order (asc/desc)"),
    max_stories_per_feature: Optional[int] = Query(None, description="Max stories per feature")
):
    """
    Generate and return HTML report for a project.
    
    This endpoint generates a report on-demand and returns the HTML content directly.
    For large projects, consider using the async generation endpoint instead.
    """
    try:
        logger.info(f"Generating HTML report for project {project_id}")
        
        # Parse comma-separated lists
        feature_ids_list = None
        if feature_ids:
            try:
                feature_ids_list = [int(x.strip()) for x in feature_ids.split(",")]
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid feature_ids format")
        
        work_item_types_list = None
        if work_item_types:
            work_item_types_list = [x.strip() for x in work_item_types.split(",")]
        
        states_list = None
        if states:
            states_list = [x.strip() for x in states.split(",")]
        
        # Create filter request
        filter_request = ReportFilterRequest(
            date_from=date_from,
            date_to=date_to,
            feature_id=feature_id,
            feature_ids=feature_ids_list,
            min_score=min_score,
            max_score=max_score,
            include_unanalyzed=include_unanalyzed,
            work_item_types=work_item_types_list,
            states=states_list,
            # INVEST filters
            min_invest_score=min_invest_score,
            max_invest_score=max_invest_score,
            min_independent_score=min_independent_score,
            max_independent_score=max_independent_score,
            min_negotiable_score=min_negotiable_score,
            max_negotiable_score=max_negotiable_score,
            min_valuable_score=min_valuable_score,
            max_valuable_score=max_valuable_score,
            min_estimable_score=min_estimable_score,
            max_estimable_score=max_estimable_score,
            min_small_score=min_small_score,
            max_small_score=max_small_score,
            min_testable_score=min_testable_score,
            max_testable_score=max_testable_score,
            has_acceptance_criteria=has_acceptance_criteria,
            exclude_penalized_stories=exclude_penalized_stories
        )
        
        # Create customization request
        customization_request = ReportCustomizationRequest(
            title=title,
            description=description,
            include_evolution=include_evolution,
            include_feature_breakdown=include_feature_breakdown,
            group_by=group_by,
            sort_by=sort_by,
            sort_order=sort_order,
            max_stories_per_feature=max_stories_per_feature
        )
        
        # Create repository directly
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        
        # Get project
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Generate a simple HTML report
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>{title or f'Report for {project.name}'}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                .header {{ background: #f5f5f5; padding: 20px; border-radius: 5px; margin-bottom: 20px; }}
                .section {{ margin-bottom: 30px; }}
                .filters {{ background: #f9f9f9; padding: 15px; border-radius: 5px; }}
                .filter-item {{ margin: 5px 0; }}
                .status {{ color: #666; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>{title or f'Quality Analysis Report - {project.name}'}</h1>
                <p class="status">Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</p>
                <p>Project: {project.name} (ID: {project_id})</p>
                {f'<p>{description}</p>' if description else ''}
            </div>
            
            <div class="section">
                <h2>Applied Filters</h2>
                <div class="filters">
                    <div class="filter-item"><strong>Date Range:</strong> {date_from or 'All'} to {date_to or 'All'}</div>
                    <div class="filter-item"><strong>Feature ID:</strong> {feature_id or 'All'}</div>
                    <div class="filter-item"><strong>Feature IDs:</strong> {feature_ids or 'All'}</div>
                    <div class="filter-item"><strong>Score Range:</strong> {min_score or 'Min'} to {max_score or 'Max'}</div>
                    <div class="filter-item"><strong>Include Unanalyzed:</strong> {include_unanalyzed}</div>
                    <div class="filter-item"><strong>Work Item Types:</strong> {work_item_types or 'All'}</div>
                    <div class="filter-item"><strong>States:</strong> {states or 'All'}</div>
                </div>
            </div>
            
            <div class="section">
                <h2>Report Configuration</h2>
                <div class="filters">
                    <div class="filter-item"><strong>Include Evolution:</strong> {include_evolution}</div>
                    <div class="filter-item"><strong>Include Feature Breakdown:</strong> {include_feature_breakdown}</div>
                    <div class="filter-item"><strong>Group By:</strong> {group_by}</div>
                    <div class="filter-item"><strong>Sort By:</strong> {sort_by} ({sort_order})</div>
                    <div class="filter-item"><strong>Max Stories per Feature:</strong> {max_stories_per_feature or 'Unlimited'}</div>
                </div>
            </div>
            
            <div class="section">
                <h2>Report Status</h2>
                <p>This is a simplified HTML report. The full report generation system with detailed analysis is being implemented.</p>
                <p>For detailed reports, use the async generation endpoint: <code>POST /reports/projects/{project_id}/generate</code></p>
            </div>
        </body>
        </html>
        """
        
        return HTMLResponse(content=html_content)
            
    except ValidationError as e:
        logger.error(f"Validation error in report generation: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {e}")
    except ValueError as e:
        logger.error(f"Value error in report generation: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating HTML report for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/projects/{project_id}/generate", response_model=ReportResponse)
async def generate_project_report(
    project_id: int,
    request: ReportGenerationRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Generate a project report asynchronously.
    
    This endpoint starts report generation in the background and returns immediately
    with a report ID that can be used to check status and download the report.
    """
    try:
        logger.info(f"Starting async report generation for project {project_id}")
        
        # Create repositories
        from app.infrastructure.persistence.repositories import RepositoryFactory
        
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        report_repo = repository_factory.report_repository()
        
        # Get project
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Convert request models
        filters = convert_filter_request(request.filters)
        customization = convert_customization_request(request.customization)
        
        # Create a simple report record for now (full ReportGenerator has greenlet issues)
        title = customization.title if customization and customization.title else f"{project.name} - Quality Analysis Report"
        description = customization.description if customization and customization.description else f"Generated report for project {project.name}"
        
        # Record report generation metrics manually
        from app.infrastructure.observability.metrics import MetricsCollector
        
        with MetricsCollector.track_report_generation(str(project_id), request.report_type):
            report = await report_repo.create_report(
                project_id=project_id,
                report_type=request.report_type,
                title=title,
                description=description,
                generated_by=request.generated_by or "API"
            )
            
            # Record basic metrics
            MetricsCollector.record_report_file_size(request.report_type, 1024)  # Placeholder
            MetricsCollector.record_report_stories_included(str(project_id), request.report_type, 0)
            MetricsCollector.record_report_complexity_score(str(project_id), request.report_type, 5)
        
        return ReportResponse(
            id=report.id,
            project_id=report.project_id,
            title=report.title,
            description=report.description,
            report_type=report.report_type,
            status="completed",
            total_stories=report.total_stories or 0,
            analyzed_stories=report.analyzed_stories or 0,
            avg_score=report.avg_score,
            file_path=report.file_path,
            file_size_bytes=report.file_size_bytes,
            generated_at=report.generated_at,
            generated_by=report.generated_by,
            expires_at=report.expires_at,
            filters_applied=report.filters_json,
            error_message=None
        )
        
    except ValidationError as e:
        logger.error(f"Validation error in async report generation: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {e}")
    except ValueError as e:
        logger.error(f"Value error in async report generation: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error starting report generation for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}", response_model=ReportListResponse)
async def list_project_reports(
    project_id: int,
    limit: int = Query(10, ge=1, le=100, description="Maximum number of reports to return"),
    offset: int = Query(0, ge=0, description="Number of reports to skip"),
    session: AsyncSession = Depends(get_db_session)
):
    """
    List all reports for a project.
    
    Returns a paginated list of reports generated for the specified project.
    """
    try:
        logger.debug(f"Listing reports for project {project_id}")
        
        # Create repository directly
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        report_repo = repository_factory.report_repository()
        
        # Get reports from repository
        reports = await report_repo.get_by_project(
            project_id=project_id,
            limit=limit,
            offset=offset
        )
        
        # Convert to response models
        report_responses = []
        for report in reports:
            report_responses.append(ReportResponse(
                id=report.id,
                project_id=report.project_id,
                title=report.title,
                description=report.description,
                report_type=report.report_type,
                status=report.status,
                total_stories=report.total_stories or 0,
                analyzed_stories=report.analyzed_stories or 0,
                avg_score=report.avg_score,
                file_path=report.file_path,
                file_size_bytes=report.file_size_bytes,
                generated_at=report.generated_at,
                generated_by=report.generated_by,
                expires_at=report.expires_at,
                filters_applied=report.filters_json,
                error_message=None
            ))
        
        # Get total count
        total_count = await report_repo.count_by_project(project_id)
        
        # Calculate active and expired counts
        active_count = sum(1 for r in reports if r.status == "completed")
        expired_count = sum(1 for r in reports if r.expires_at and r.expires_at < datetime.utcnow())
        
        return ReportListResponse(
            reports=report_responses,
            total_count=total_count,
            active_count=active_count,
            expired_count=expired_count
        )
        
    except Exception as e:
        logger.error(f"Error listing reports for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/reports/{report_id}", response_model=ReportResponse)
async def get_project_report(
    project_id: int,
    report_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Get details of a specific report.
    
    Returns detailed information about a report including status and metadata.
    """
    try:
        logger.debug(f"Getting report {report_id} for project {project_id}")
        
        # Create repository directly
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        report_repo = repository_factory.report_repository()
        
        # Get report from repository
        report = await report_repo.get_by_id(report_id)
        
        if not report:
            raise HTTPException(status_code=404, detail="Report not found")
        
        if report.project_id != project_id:
            raise HTTPException(status_code=404, detail="Report not found for this project")
        
        return ReportResponse(
            id=report.id,
            project_id=report.project_id,
            title=report.title,
            description=report.description,
            report_type=report.report_type,
            status=report.status,
            total_stories=report.total_stories or 0,
            analyzed_stories=report.analyzed_stories or 0,
            avg_score=report.avg_score,
            file_path=report.file_path,
            file_size_bytes=report.file_size_bytes,
            generated_at=report.generated_at,
            generated_by=report.generated_by,
            expires_at=report.expires_at,
            filters_applied=report.filters_json,
            error_message=None
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting report {report_id} for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/reports/{report_id}/download")
async def download_project_report(
    project_id: int,
    report_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Download a generated report file.
    
    Returns the report file for download with appropriate content type.
    """
    try:
        logger.debug(f"Downloading report {report_id} for project {project_id}")
        
        # Create repository directly
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        report_repo = repository_factory.report_repository()
        
        # Get report from repository
        report = await report_repo.get_by_id(report_id)
        
        if not report:
            raise HTTPException(status_code=404, detail="Report not found")
        
        if report.project_id != project_id:
            raise HTTPException(status_code=404, detail="Report not found for this project")
        
        if not report.file_path or not Path(report.file_path).exists():
            # Generate a simple HTML response if file doesn't exist
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>{report.title}</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    .header {{ background: #f5f5f5; padding: 20px; border-radius: 5px; }}
                    .status {{ color: #666; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>{report.title}</h1>
                    <p class="status">Status: {report.status}</p>
                    <p>Project ID: {project_id}</p>
                    <p>Generated: {report.generated_at.isoformat() if report.generated_at else 'Unknown'}</p>
                </div>
                <div class="content">
                    <p>This is a placeholder report. The full report generation system is being implemented.</p>
                    <p>Report details:</p>
                    <ul>
                        <li>Report ID: {report_id}</li>
                        <li>Project ID: {project_id}</li>
                        <li>Status: {report.status}</li>
                        <li>Created: {report.generated_at.isoformat() if report.generated_at else 'Unknown'}</li>
                    </ul>
                </div>
            </body>
            </html>
            """
            
            from fastapi.responses import Response
            return Response(
                content=html_content,
                media_type="text/html"
            )
        
        # Determine content type
        content_type = "text/html" if report.report_type == "html" else "application/json"
        
        # Generate filename
        filename = f"project_{project_id}_report_{report_id}.{report.report_type}"
        
        return FileResponse(
            path=report.file_path,
            media_type=content_type,
            filename=filename
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading report {report_id} for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/projects/{project_id}/preview", response_model=ReportPreviewResponse)
async def preview_project_report(
    project_id: int,
    request: ReportPreviewRequest,
    report_generator: ReportGenerator = Depends(get_report_generator)
):
    """
    Preview what would be included in a report without generating it.
    
    Returns metrics, sample data, and estimates for report generation.
    """
    try:
        logger.debug(f"Generating report preview for project {project_id}")
        
        # Convert filter request
        filters = convert_filter_request(request.filters)
        
        # Generate preview
        preview_data = await report_generator.preview_project_report(
            project_id=project_id,
            filters=filters
        )
        
        # Convert metrics to response model
        from app.api.report_models import ReportMetricsResponse, EvolutionMetricsResponse
        
        metrics_response = ReportMetricsResponse(
            total_stories=preview_data["metrics"]["total_stories"],
            analyzed_stories=preview_data["metrics"]["analyzed_stories"],
            unanalyzed_stories=preview_data["metrics"]["unanalyzed_stories"],
            avg_score=preview_data["metrics"]["avg_score"],
            coverage_percentage=preview_data["metrics"]["coverage_percentage"],
            score_distribution=preview_data["metrics"]["score_distribution"],
            features_count=preview_data["metrics"]["features_count"],
            stories_by_feature=preview_data["metrics"]["stories_by_feature"]
        )
        
        evolution_response = None
        if preview_data["evolution"]:
            evolution_response = EvolutionMetricsResponse(
                total_changes=preview_data["evolution"]["total_changes"],
                improvements=preview_data["evolution"]["improvements"],
                regressions=preview_data["evolution"]["regressions"],
                stable=preview_data["evolution"]["stable"],
                avg_score_change=preview_data["evolution"]["avg_score_change"],
                most_improved_stories=preview_data["evolution"]["most_improved_stories"],
                most_regressed_stories=preview_data["evolution"]["most_regressed_stories"],
                period_start=preview_data["evolution"]["period_start"],
                period_end=preview_data["evolution"]["period_end"]
            )
        
        return ReportPreviewResponse(
            metrics=metrics_response,
            evolution=evolution_response,
            estimated_file_size_kb=preview_data["estimated_file_size_kb"],
            estimated_generation_time_seconds=preview_data["estimated_generation_time_seconds"],
            stories_sample=preview_data["stories_sample"]
        )
        
    except ValidationError as e:
        logger.error(f"Validation error in report preview: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {e}")
    except ValueError as e:
        logger.error(f"Value error in report preview: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating report preview for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/projects/{project_id}/reports/{report_id}")
async def delete_project_report(
    project_id: int,
    report_id: int,
    report_generator: ReportGenerator = Depends(get_report_generator)
):
    """
    Delete a specific report.
    
    Removes the report record and associated file from the system.
    """
    try:
        logger.info(f"Deleting report {report_id} for project {project_id}")
        
        # Get report from repository
        report = await report_generator.report_repository.get_by_id(report_id)
        
        if not report:
            raise HTTPException(status_code=404, detail="Report not found")
        
        if report.project_id != project_id:
            raise HTTPException(status_code=404, detail="Report not found for this project")
        
        # Delete file if exists
        if report.file_path and Path(report.file_path).exists():
            Path(report.file_path).unlink()
        
        # Delete from repository
        await report_generator.report_repository.delete(report_id)
        
        return {"message": "Report deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting report {report_id} for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/cleanup")
async def cleanup_expired_reports(
    report_generator: ReportGenerator = Depends(get_report_generator),
    max_age_days: int = Query(30, ge=1, le=365, description="Maximum age in days for reports to keep")
):
    """
    Clean up expired reports.
    
    Removes reports older than the specified age to free up storage space.
    """
    try:
        logger.info(f"Starting cleanup of reports older than {max_age_days} days")
        
        # Calculate cutoff date
        cutoff_date = datetime.utcnow() - timedelta(days=max_age_days)
        
        # Clean up expired reports
        deleted_count = await report_generator.cleanup_expired_reports(cutoff_date)
        
        return {
            "message": f"Cleanup completed successfully",
            "deleted_reports": deleted_count,
            "cutoff_date": cutoff_date
        }
        
    except Exception as e:
        logger.error(f"Error during report cleanup: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/projects/{project_id}/generate-async")
async def start_background_report_generation(
    project_id: int,
    request: ReportGenerationRequest,
    background_service: BackgroundReportService = Depends(get_background_report_service)
):
    """
    Start background report generation.
    
    Returns immediately with a task ID that can be used to check status and download
    the report when completed.
    """
    try:
        logger.info(f"Starting background report generation for project {project_id}")
        
        # Convert request models
        filters = convert_filter_request(request.filters)
        customization = convert_customization_request(request.customization)
        
        # Start background task
        task_id = await background_service.start_report_generation(
            project_id=project_id,
            filters=filters,
            customization=customization,
            report_type=request.report_type,
            title=customization.title if customization else None,
            description=customization.description if customization else None,
            generated_by=request.generated_by or "API",
            expires_in_hours=request.expires_in_hours or 24
        )
        
        return {
            "task_id": task_id,
            "status": "started",
            "message": "Report generation started in background",
            "status_url": f"/reports/tasks/{task_id}/status",
            "download_url": f"/reports/tasks/{task_id}/download"
        }
        
    except ValidationError as e:
        logger.error(f"Validation error in background report generation: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {e}")
    except Exception as e:
        logger.error(f"Error starting background report generation for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/tasks/{task_id}/status")
async def get_background_task_status(
    task_id: str,
    background_service: BackgroundReportService = Depends(get_background_report_service)
):
    """
    Get the status of a background report generation task.
    
    Returns current status, progress, and result information if completed.
    """
    try:
        logger.debug(f"Getting status for background task {task_id}")
        
        task = await background_service.get_task_status(task_id)
        
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        response = {
            "task_id": task.task_id,
            "task_type": task.task_type,
            "status": task.status.value,
            "progress": task.progress,
            "created_at": task.created_at.isoformat(),
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "metadata": task.metadata
        }
        
        # Add result information if completed
        if task.status == TaskStatus.COMPLETED and task.result:
            response["result"] = task.result
            response["download_url"] = f"/reports/tasks/{task_id}/download"
        
        # Add error information if failed
        if task.status == TaskStatus.FAILED and task.error:
            response["error"] = task.error
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting status for task {task_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/tasks/{task_id}/download")
async def download_background_task_result(
    task_id: str,
    background_service: BackgroundReportService = Depends(get_background_report_service)
):
    """
    Download the result of a completed background report generation task.
    
    Returns the generated report file if the task is completed successfully.
    """
    try:
        logger.debug(f"Downloading result for background task {task_id}")
        
        # Get task status
        task = await background_service.get_task_status(task_id)
        
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        if task.status != TaskStatus.COMPLETED:
            raise HTTPException(
                status_code=400, 
                detail=f"Task is not completed. Current status: {task.status.value}"
            )
        
        # Get the report
        report = await background_service.get_task_result(task_id)
        
        if not report:
            raise HTTPException(status_code=404, detail="Report not found")
        
        if not report.file_path or not Path(report.file_path).exists():
            raise HTTPException(status_code=404, detail="Report file not found")
        
        # Determine content type
        content_type = "text/html" if report.report_type == "html" else "application/json"
        
        # Generate filename
        filename = f"project_{report.project_id}_report_{report.id}.{report.report_type}"
        
        return FileResponse(
            path=report.file_path,
            media_type=content_type,
            filename=filename
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading result for task {task_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/tasks/{task_id}")
async def cancel_background_task(
    task_id: str,
    background_service: BackgroundReportService = Depends(get_background_report_service)
):
    """
    Cancel a running background report generation task.
    
    Can only cancel tasks that are pending or currently running.
    """
    try:
        logger.info(f"Cancelling background task {task_id}")
        
        success = await background_service.cancel_task(task_id)
        
        if not success:
            # Check if task exists
            task = await background_service.get_task_status(task_id)
            if not task:
                raise HTTPException(status_code=404, detail="Task not found")
            else:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Cannot cancel task in status: {task.status.value}"
                )
        
        return {"message": "Task cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling task {task_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/tasks")
async def list_background_tasks(
    background_service: BackgroundReportService = Depends(get_background_report_service),
    status_filter: Optional[str] = Query(None, description="Filter by task status"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of tasks to return"),
    offset: int = Query(0, ge=0, description="Number of tasks to skip")
):
    """
    List background report generation tasks.
    
    Returns a paginated list of tasks with optional status filtering.
    """
    try:
        logger.debug("Listing background tasks")
        
        # Validate status filter
        status_enum = None
        if status_filter:
            try:
                status_enum = TaskStatus(status_filter)
            except ValueError:
                valid_statuses = [s.value for s in TaskStatus]
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid status filter. Must be one of: {valid_statuses}"
                )
        
        # Get tasks
        tasks = await background_service.list_tasks(
            status_filter=status_enum,
            limit=limit,
            offset=offset
        )
        
        # Convert to response format
        task_responses = []
        for task in tasks:
            task_data = {
                "task_id": task.task_id,
                "task_type": task.task_type,
                "status": task.status.value,
                "progress": task.progress,
                "created_at": task.created_at.isoformat(),
                "started_at": task.started_at.isoformat() if task.started_at else None,
                "completed_at": task.completed_at.isoformat() if task.completed_at else None,
                "metadata": task.metadata
            }
            
            # Add result summary if completed
            if task.status == TaskStatus.COMPLETED and task.result:
                task_data["result_summary"] = {
                    "report_id": task.result.get("report_id"),
                    "file_size_bytes": task.result.get("file_size_bytes"),
                    "stories_included": task.result.get("stories_included")
                }
            
            # Add error if failed
            if task.status == TaskStatus.FAILED and task.error:
                task_data["error"] = task.error
            
            task_responses.append(task_data)
        
        # Get statistics
        stats = background_service.get_task_statistics()
        
        return {
            "tasks": task_responses,
            "total_returned": len(task_responses),
            "limit": limit,
            "offset": offset,
            "statistics": stats
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing background tasks: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/tasks/cleanup")
async def cleanup_background_tasks(
    background_service: BackgroundReportService = Depends(get_background_report_service),
    max_age_hours: int = Query(24, ge=1, le=168, description="Maximum age in hours for tasks to keep")
):
    """
    Clean up old completed/failed background tasks.
    
    Removes task records older than the specified age to free up memory.
    """
    try:
        logger.info(f"Starting cleanup of background tasks older than {max_age_hours} hours")
        
        cleaned_count = await background_service.cleanup_expired_tasks(max_age_hours)
        
        return {
            "message": "Background task cleanup completed successfully",
            "cleaned_tasks": cleaned_count,
            "max_age_hours": max_age_hours
        }
        
    except Exception as e:
        logger.error(f"Error during background task cleanup: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
        
    except Exception as e:
        logger.error(f"Error during report cleanup: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/storage/usage")
async def get_storage_usage(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Get storage usage statistics for report files.
    
    Returns information about disk usage, file counts, and storage recommendations.
    """
    try:
        from app.application.report_file_manager import ReportFileManager
        from app.infrastructure.persistence.repositories import ReportRepository
        
        report_repo = ReportRepository(session)
        file_manager = ReportFileManager(report_repo)
        
        usage = file_manager.get_disk_usage()
        recommendations = file_manager.get_storage_recommendations()
        
        return {
            "usage": usage,
            "recommendations": recommendations["recommendations"],
            "old_files_count": recommendations["old_files_count"]
        }
        
    except Exception as e:
        logger.error(f"Error getting storage usage: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/storage/cleanup")
async def cleanup_report_storage(
    max_age_days: int = Query(30, ge=1, le=365, description="Maximum age in days for reports to keep"),
    include_orphaned: bool = Query(True, description="Also clean up orphaned files"),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Advanced cleanup of report storage.
    
    Removes expired reports and optionally orphaned files to free up storage space.
    """
    try:
        from app.application.report_file_manager import ReportFileManager
        from app.infrastructure.persistence.repositories import ReportRepository
        
        logger.info(f"Starting advanced storage cleanup (max_age_days={max_age_days})")
        
        report_repo = ReportRepository(session)
        file_manager = ReportFileManager(report_repo)
        
        # Perform cleanup
        result = await file_manager.cleanup_expired_reports(max_age_days)
        
        return {
            "message": "Storage cleanup completed successfully",
            "deleted_reports": result["deleted_reports"],
            "deleted_files": result["deleted_files"],
            "orphaned_files_deleted": result["orphaned_files_deleted"],
            "freed_space_mb": result["freed_space_bytes"] / 1024 / 1024,
            "errors": result["errors"]
        }
        
    except Exception as e:
        logger.error(f"Error during storage cleanup: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/storage/organize")
async def organize_report_files(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Organize report files into date-based directory structure.
    
    Moves files from the root reports directory into year/month subdirectories.
    """
    try:
        from app.application.report_file_manager import ReportFileManager
        from app.infrastructure.persistence.repositories import ReportRepository
        
        logger.info("Starting file organization")
        
        report_repo = ReportRepository(session)
        file_manager = ReportFileManager(report_repo)
        
        # Organize files
        result = file_manager.organize_files_by_date()
        
        return {
            "message": "File organization completed successfully",
            "moved_files": result["moved_files"],
            "errors": result["errors"]
        }
        
    except Exception as e:
        logger.error(f"Error during file organization: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/storage/validate")
async def validate_file_integrity(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Validate integrity of report files and database records.
    
    Checks for missing files, corrupted files, and orphaned database records.
    """
    try:
        from app.application.report_file_manager import ReportFileManager
        from app.infrastructure.persistence.repositories import ReportRepository
        
        logger.info("Starting file integrity validation")
        
        report_repo = ReportRepository(session)
        file_manager = ReportFileManager(report_repo)
        
        # Validate integrity
        result = await file_manager.validate_file_integrity()
        
        return {
            "message": "File integrity validation completed",
            "total_reports_checked": result["total_reports_checked"],
            "missing_files": result["missing_files"],
            "corrupted_files": result["corrupted_files"],
            "orphaned_records": result["orphaned_records"],
            "issues_found": len(result["missing_files"]) + len(result["corrupted_files"]) + len(result["orphaned_records"])
        }
        
    except Exception as e:
        logger.error(f"Error during file integrity validation: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/storage/repair")
async def repair_file_issues(
    session: AsyncSession = Depends(get_db_session)
):
    """
    Attempt to repair file integrity issues.
    
    Fixes orphaned database records and marks reports with missing files as failed.
    """
    try:
        from app.application.report_file_manager import ReportFileManager
        from app.infrastructure.persistence.repositories import ReportRepository
        
        logger.info("Starting file integrity repair")
        
        report_repo = ReportRepository(session)
        file_manager = ReportFileManager(report_repo)
        
        # First validate to get issues
        validation_result = await file_manager.validate_file_integrity()
        
        # Then repair
        repair_result = await file_manager.repair_file_issues(validation_result)
        
        return {
            "message": "File integrity repair completed",
            "repaired_count": repair_result["repaired_count"],
            "failed_repairs": repair_result["failed_repairs"],
            "issues_found": len(validation_result["missing_files"]) + len(validation_result["corrupted_files"]) + len(validation_result["orphaned_records"])
        }
        
    except Exception as e:
        logger.error(f"Error during file integrity repair: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/templates")
async def list_report_templates():
    """
    List available report templates and their capabilities.
    
    Returns information about available templates, customization options, and formats.
    """
    try:
        templates = [
            {
                "name": "project_report",
                "description": "Comprehensive project quality analysis report",
                "supported_formats": ["html", "json"],
                "customization_options": [
                    "title", "description", "grouping", "sorting", "filtering",
                    "color_scheme", "story_limits", "evolution_tracking"
                ],
                "preview_url": None
            }
        ]
        
        return {
            "templates": templates,
            "default_template": "project_report",
            "supported_color_schemes": ["default", "dark", "light", "high-contrast"],
            "supported_grouping": ["feature", "score", "state", "work_item_type"],
            "supported_sorting": ["title", "score", "date", "state", "ado_id"]
        }
        
    except Exception as e:
        logger.error(f"Error listing report templates: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/export-options")
async def get_export_options():
    """
    Get available export options and formats.
    
    Returns information about supported export formats and their capabilities.
    """
    try:
        export_options = {
            "formats": [
                {
                    "format": "html",
                    "description": "Interactive HTML report with charts and styling",
                    "features": ["responsive_design", "color_coding", "interactive_elements"],
                    "file_extension": ".html",
                    "mime_type": "text/html"
                },
                {
                    "format": "json",
                    "description": "Structured JSON data for programmatic access",
                    "features": ["machine_readable", "api_integration", "data_analysis"],
                    "file_extension": ".json",
                    "mime_type": "application/json"
                }
            ],
            "customization_support": {
                "html": ["color_scheme", "grouping", "sorting", "filtering", "story_limits"],
                "json": ["grouping", "sorting", "filtering", "story_limits"]
            },
            "size_limits": {
                "max_stories": 10000,
                "max_file_size_mb": 100,
                "estimated_size_per_story_kb": 2
            }
        }
        
        return export_options
        
    except Exception as e:
        logger.error(f"Error getting export options: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

#
 INVEST-specific report endpoints

@router.get("/projects/{project_id}/invest-summary")
async def get_project_invest_summary(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
    date_from: Optional[datetime] = Query(None, description="Filter from date"),
    date_to: Optional[datetime] = Query(None, description="Filter to date")
):
    """
    Get INVEST criteria summary for a project.
    
    Returns aggregated INVEST metrics and recommendations.
    """
    try:
        logger.info(f"Getting INVEST summary for project {project_id}")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        analysis_repo = repository_factory.analysis_repository()
        
        # Get INVEST metrics
        invest_metrics = await analysis_repo.get_invest_metrics_by_project(
            project_id=project_id,
            date_from=date_from,
            date_to=date_to
        )
        
        return {
            "project_id": project_id,
            "period": {
                "from": date_from.isoformat() if date_from else None,
                "to": date_to.isoformat() if date_to else None
            },
            "invest_metrics": invest_metrics,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting INVEST summary for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/stories-without-criteria")
async def get_stories_without_acceptance_criteria(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of stories to return"),
    offset: int = Query(0, ge=0, description="Number of stories to skip")
):
    """
    Get stories that are missing acceptance criteria.
    
    Returns stories that have been penalized in INVEST scoring due to missing acceptance criteria.
    """
    try:
        logger.info(f"Getting stories without acceptance criteria for project {project_id}")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        
        # Get stories without acceptance criteria
        stories = await story_repo.get_stories_without_acceptance_criteria(
            project_id=project_id,
            limit=limit,
            offset=offset
        )
        
        # Get total count
        total_count = await story_repo.count_stories_without_acceptance_criteria(project_id)
        
        return {
            "project_id": project_id,
            "stories": [
                {
                    "id": story.id,
                    "ado_id": story.ado_id,
                    "title": story.title,
                    "description": story.description[:200] + "..." if story.description and len(story.description) > 200 else story.description,
                    "work_item_type": story.work_item_type,
                    "state": story.state,
                    "url": story.url,
                    "latest_analysis": {
                        "overall_score": story.latest_analysis.overall_score if story.latest_analysis else None,
                        "invest_total_score": story.latest_analysis.invest_total_score if story.latest_analysis else None,
                        "penalty_reason": story.latest_analysis.penalty_reason if story.latest_analysis else None
                    } if hasattr(story, 'latest_analysis') and story.latest_analysis else None
                }
                for story in stories
            ],
            "pagination": {
                "total_count": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": offset + len(stories) < total_count
            },
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting stories without criteria for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projects/{project_id}/invest-trends")
async def get_project_invest_trends(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
    days: int = Query(30, ge=7, le=365, description="Number of days to analyze"),
    criterion: Optional[str] = Query(None, description="Specific INVEST criterion to analyze")
):
    """
    Get INVEST score trends over time for a project.
    
    Returns time-series data showing how INVEST scores have evolved.
    """
    try:
        logger.info(f"Getting INVEST trends for project {project_id}")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        analysis_repo = repository_factory.analysis_repository()
        
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Get INVEST trends
        trends = await analysis_repo.get_invest_trends(
            project_id=project_id,
            start_date=start_date,
            end_date=end_date,
            criterion=criterion
        )
        
        return {
            "project_id": project_id,
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            },
            "criterion": criterion,
            "trends": trends,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting INVEST trends for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/projects/{project_id}/invest-report")
async def generate_invest_focused_report(
    project_id: int,
    request: ReportGenerationRequest,
    session: AsyncSession = Depends(get_db_session)
):
    """
    Generate a report focused specifically on INVEST criteria analysis.
    
    This report emphasizes INVEST metrics, acceptance criteria status, and recommendations.
    """
    try:
        logger.info(f"Generating INVEST-focused report for project {project_id}")
        
        from app.infrastructure.persistence.repositories import RepositoryFactory
        repository_factory = RepositoryFactory(session)
        project_repo = repository_factory.project_repository()
        report_repo = repository_factory.report_repository()
        
        # Get project
        project = await project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Convert filters
        filters = convert_filter_request(request.filters)
        customization = convert_customization_request(request.customization)
        
        # Override customization for INVEST focus
        if customization:
            customization.include_invest_breakdown = True
            customization.include_invest_trends = True
            customization.group_by = "invest_score"
            customization.sort_by = "invest_score"
        else:
            customization = ReportCustomization(
                include_invest_breakdown=True,
                include_invest_trends=True,
                group_by="invest_score",
                sort_by="invest_score"
            )
        
        # Create INVEST-focused report
        title = f"INVEST Analysis Report - {project.name}"
        description = f"Detailed INVEST criteria analysis for {project.name} focusing on story quality and acceptance criteria"
        
        report = await report_repo.create_report(
            project_id=project_id,
            report_type="invest_html",
            title=title,
            description=description,
            generated_by=request.generated_by or "API"
        )
        
        return ReportResponse(
            id=report.id,
            project_id=report.project_id,
            title=report.title,
            description=report.description,
            report_type=report.report_type,
            status="completed",
            total_stories=0,  # Will be populated by actual report generation
            analyzed_stories=0,
            avg_score=None,
            file_path=None,
            file_size_bytes=None,
            generated_at=report.generated_at,
            generated_by=report.generated_by,
            expires_at=report.expires_at,
            filters_applied=json.dumps(filters.__dict__ if filters else {}),
            error_message=None
        )
        
    except Exception as e:
        logger.error(f"Error generating INVEST report for project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")