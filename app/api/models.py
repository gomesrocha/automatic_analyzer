"""API models for request/response serialization."""

from datetime import datetime
from typing import List, Optional


from pydantic import BaseModel, Field, validator


# Request Models
class ClientCreateRequest(BaseModel):
    """Request model for creating a client."""
    name: str = Field(..., min_length=2, max_length=255, description="Client display name")
    organization: str = Field(..., min_length=1, max_length=255, description="Azure DevOps organization name")
    pat: str = Field(..., min_length=10, description="Personal Access Token")


class ClientUpdateRequest(BaseModel):
    """Request model for updating a client."""
    name: Optional[str] = Field(None, min_length=2, max_length=255, description="Client display name")
    organization: Optional[str] = Field(None, min_length=1, max_length=255, description="Azure DevOps organization name")
    pat: Optional[str] = Field(None, min_length=10, description="Personal Access Token")
    is_active: Optional[bool] = Field(None, description="Whether client is active")


# Response Models
class ClientResponse(BaseModel):
    """Response model for client data."""
    id: int
    name: str
    organization: str
    is_active: bool
    last_sync_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class ProjectResponse(BaseModel):
    """Response model for project data."""
    id: int
    client_id: int
    ado_id: str
    name: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class FeatureResponse(BaseModel):
    """Response model for feature data."""
    id: int
    project_id: int
    ado_id: str
    title: str
    state: Optional[str]
    url: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class EpicResponse(BaseModel):
    """Response model for epic data - DEPRECATED: Use FeatureResponse instead."""
    id: int
    project_id: int
    ado_id: str
    title: str
    state: Optional[str]
    url: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


class StoryResponse(BaseModel):
    """Response model for story data."""
    id: int
    project_id: int
    feature_id: Optional[int]
    epic_id: Optional[int]  # DEPRECATED: Use feature_id instead
    ado_id: str
    work_item_type: str
    title: str
    description: Optional[str]
    acceptance_criteria: Optional[str]
    state: Optional[str]
    changed_date: datetime
    rev: int
    url: Optional[str]
    content_hash: str
    created_at: datetime
    updated_at: datetime
    analysis_overall: Optional[int] = Field(None, description="Overall score from latest analysis")
    
    class Config:
        from_attributes = True


class AnalysisResponse(BaseModel):
    """Response model for analysis data."""
    id: int
    story_id: int
    model_name: str
    created_at: datetime
    overall_score: Optional[int]
    smart_json: Optional[dict]
    feasibility: Optional[dict]
    testability: Optional[dict]
    analysis_text: Optional[str]
    
    @validator('smart_json', 'feasibility', 'testability', pre=True)
    def parse_json_fields(cls, v):
        """Parse JSON string fields to dict."""
        if isinstance(v, str):
            import json
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return None
        return v
    
    class Config:
        from_attributes = True


class SyncStatsResponse(BaseModel):
    """Response model for sync statistics."""
    client_id: str
    projects_discovered: int
    stories_processed: int
    stories_created: int
    stories_updated: int
    analyses_triggered: int
    errors_count: int
    duration_seconds: float
    success_rate: float


class ReanalysisResultResponse(BaseModel):
    """Response model for reanalysis results."""
    client_id: str
    total_stories: int
    successful_analyses: int
    failed_analyses: int
    success_rate: float
    duration_seconds: float
    errors: List[str]


class HealthResponse(BaseModel):
    """Response model for health checks."""
    status: str
    timestamp: datetime
    version: str = "1.0.0"
    checks: dict


class ErrorResponse(BaseModel):
    """Standard error response model."""
    code: str
    message: str
    details: Optional[dict] = None


# Pagination Models
class PaginationParams(BaseModel):
    """Pagination parameters."""
    limit: int = Field(default=100, ge=1, le=1000, description="Number of items to return")
    offset: int = Field(default=0, ge=0, description="Number of items to skip")


class PaginatedResponse(BaseModel):
    """Generic paginated response."""
    items: List[dict]
    total: int
    limit: int
    offset: int
    has_more: bool