"""API models for report generation and filtering."""

from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field, validator


class ReportFilterRequest(BaseModel):
    """Request model for report filters."""
    date_from: Optional[datetime] = Field(None, description="Start date for filtering stories")
    date_to: Optional[datetime] = Field(None, description="End date for filtering stories")
    feature_id: Optional[int] = Field(None, description="Filter by specific feature ID")
    feature_ids: Optional[List[int]] = Field(None, description="Filter by multiple feature IDs")
    min_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum analysis score")
    max_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum analysis score")
    include_unanalyzed: bool = Field(True, description="Include stories without analysis")
    work_item_types: Optional[List[str]] = Field(None, description="Filter by work item types")
    states: Optional[List[str]] = Field(None, description="Filter by story states")
    
    # INVEST-specific filters
    min_invest_score: Optional[float] = Field(None, ge=1.0, le=5.0, description="Minimum INVEST score")
    max_invest_score: Optional[float] = Field(None, ge=1.0, le=5.0, description="Maximum INVEST score")
    min_independent_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum Independent score")
    max_independent_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum Independent score")
    min_negotiable_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum Negotiable score")
    max_negotiable_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum Negotiable score")
    min_valuable_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum Valuable score")
    max_valuable_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum Valuable score")
    min_estimable_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum Estimable score")
    max_estimable_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum Estimable score")
    min_small_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum Small score")
    max_small_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum Small score")
    min_testable_score: Optional[int] = Field(None, ge=1, le=5, description="Minimum Testable score")
    max_testable_score: Optional[int] = Field(None, ge=1, le=5, description="Maximum Testable score")
    
    # Acceptance criteria filters
    has_acceptance_criteria: Optional[bool] = Field(None, description="Filter by acceptance criteria presence")
    exclude_penalized_stories: bool = Field(False, description="Exclude stories with INVEST penalties")
    
    @validator('max_score')
    def validate_score_range(cls, v, values):
        """Validate that max_score is greater than min_score."""
        min_score = values.get('min_score')
        if min_score is not None and v is not None and v < min_score:
            raise ValueError('max_score must be greater than or equal to min_score')
        return v
    
    @validator('max_invest_score')
    def validate_invest_score_range(cls, v, values):
        """Validate that max_invest_score is greater than min_invest_score."""
        min_invest_score = values.get('min_invest_score')
        if min_invest_score is not None and v is not None and v < min_invest_score:
            raise ValueError('max_invest_score must be greater than or equal to min_invest_score')
        return v
    
    @validator('date_to')
    def validate_date_range(cls, v, values):
        """Validate that date_to is after date_from."""
        date_from = values.get('date_from')
        if date_from is not None and v is not None and v < date_from:
            raise ValueError('date_to must be after date_from')
        return v


class ReportCustomizationRequest(BaseModel):
    """Request model for report customization options."""
    title: Optional[str] = Field(None, max_length=255, description="Custom report title")
    description: Optional[str] = Field(None, max_length=1000, description="Report description")
    include_evolution: bool = Field(True, description="Include evolution metrics")
    include_feature_breakdown: bool = Field(True, description="Include feature breakdown")
    include_story_details: bool = Field(True, description="Include individual story details")
    group_by: Optional[str] = Field("feature", description="Group stories by: feature, score, state")
    sort_by: Optional[str] = Field("title", description="Sort stories by: title, score, date, state")
    sort_order: str = Field("asc", description="Sort order: asc or desc")
    max_stories_per_feature: Optional[int] = Field(None, ge=1, description="Limit stories per feature")
    color_scheme: str = Field("default", description="Color scheme: default, dark, light")
    
    @validator('group_by')
    def validate_group_by(cls, v):
        """Validate group_by options."""
        valid_options = ["feature", "score", "state", "work_item_type"]
        if v and v not in valid_options:
            raise ValueError(f'group_by must be one of: {valid_options}')
        return v
    
    @validator('sort_by')
    def validate_sort_by(cls, v):
        """Validate sort_by options."""
        valid_options = ["title", "score", "date", "state", "ado_id"]
        if v and v not in valid_options:
            raise ValueError(f'sort_by must be one of: {valid_options}')
        return v
    
    @validator('sort_order')
    def validate_sort_order(cls, v):
        """Validate sort_order options."""
        if v not in ["asc", "desc"]:
            raise ValueError('sort_order must be "asc" or "desc"')
        return v
    
    @validator('color_scheme')
    def validate_color_scheme(cls, v):
        """Validate color_scheme options."""
        valid_schemes = ["default", "dark", "light", "high-contrast"]
        if v not in valid_schemes:
            raise ValueError(f'color_scheme must be one of: {valid_schemes}')
        return v


class ReportGenerationRequest(BaseModel):
    """Complete request model for report generation."""
    report_type: str = Field("html", description="Report type: html, json, pdf")
    filters: Optional[ReportFilterRequest] = Field(None, description="Report filters")
    customization: Optional[ReportCustomizationRequest] = Field(None, description="Report customization")
    generated_by: Optional[str] = Field(None, max_length=100, description="User or system generating report")
    expires_in_hours: Optional[int] = Field(24, ge=1, le=168, description="Report expiration in hours")
    
    @validator('report_type')
    def validate_report_type(cls, v):
        """Validate report type."""
        valid_types = ["html", "json", "pdf"]
        if v not in valid_types:
            raise ValueError(f'report_type must be one of: {valid_types}')
        return v


class ReportResponse(BaseModel):
    """Response model for generated reports."""
    id: int
    project_id: int
    report_type: str
    title: str
    description: Optional[str]
    status: str
    total_stories: int
    analyzed_stories: int
    avg_score: Optional[float]
    file_path: Optional[str]
    file_size_bytes: Optional[int]
    generated_at: datetime
    generated_by: Optional[str]
    expires_at: Optional[datetime]
    filters_applied: Optional[str]
    error_message: Optional[str]
    
    class Config:
        from_attributes = True


class ReportListResponse(BaseModel):
    """Response model for listing reports."""
    reports: List[ReportResponse]
    total_count: int
    active_count: int
    expired_count: int


class ReportMetricsResponse(BaseModel):
    """Response model for report metrics."""
    total_stories: int
    analyzed_stories: int
    unanalyzed_stories: int
    avg_score: Optional[float]
    coverage_percentage: float
    score_distribution: Dict[int, int]
    features_count: int
    stories_by_feature: Dict[str, int]  # feature_name -> count
    
    # INVEST metrics
    avg_invest_score: Optional[float] = Field(None, description="Average INVEST score")
    invest_coverage_percentage: Optional[float] = Field(None, description="Percentage of stories with INVEST analysis")
    stories_without_criteria: Optional[int] = Field(None, description="Number of stories without acceptance criteria")
    stories_with_penalties: Optional[int] = Field(None, description="Number of stories with INVEST penalties")
    
    # Individual INVEST criteria averages
    avg_independent_score: Optional[float] = Field(None, description="Average Independent score")
    avg_negotiable_score: Optional[float] = Field(None, description="Average Negotiable score")
    avg_valuable_score: Optional[float] = Field(None, description="Average Valuable score")
    avg_estimable_score: Optional[float] = Field(None, description="Average Estimable score")
    avg_small_score: Optional[float] = Field(None, description="Average Small score")
    avg_testable_score: Optional[float] = Field(None, description="Average Testable score")
    
    # INVEST score distribution
    invest_score_distribution: Optional[Dict[str, int]] = Field(None, description="Distribution of INVEST scores by range")
    invest_recommendations: Optional[List[str]] = Field(None, description="INVEST improvement recommendations")
    
    class Config:
        from_attributes = True


class EvolutionMetricsResponse(BaseModel):
    """Response model for evolution metrics."""
    total_changes: int
    improvements: int
    regressions: int
    stable: int
    avg_score_change: float
    most_improved_stories: List[Dict]
    most_regressed_stories: List[Dict]
    period_start: datetime
    period_end: datetime
    
    class Config:
        from_attributes = True


class ReportPreviewRequest(BaseModel):
    """Request model for report preview (metrics only)."""
    filters: Optional[ReportFilterRequest] = Field(None, description="Preview filters")


class ReportPreviewResponse(BaseModel):
    """Response model for report preview."""
    metrics: ReportMetricsResponse
    evolution: Optional[EvolutionMetricsResponse]
    estimated_file_size_kb: int
    estimated_generation_time_seconds: int
    stories_sample: List[Dict]  # Sample of stories that would be included


class ReportTemplateInfo(BaseModel):
    """Information about available report templates."""
    name: str
    description: str
    supported_formats: List[str]
    customization_options: List[str]
    preview_url: Optional[str]


class ReportTemplatesResponse(BaseModel):
    """Response model for available report templates."""
    templates: List[ReportTemplateInfo]
    default_template: str