"""API models for Non-Functional Requirements and Test Case generation."""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, validator


# NFR Models
class NFRGenerationRequest(BaseModel):
    """Request model for NFR generation."""
    regenerate: bool = Field(False, description="Force regeneration even if NFRs exist")
    categories: Optional[List[str]] = Field(
        None, 
        description="Filter generation to specific categories",
        example=["Performance", "Security", "Usability"]
    )
    priority_filter: Optional[str] = Field(
        None, 
        description="Filter by priority level",
        pattern="^(Alta|Média|Baixa|High|Medium|Low)$"
    )
    
    @validator('categories')
    def validate_categories(cls, v):
        if v is not None:
            valid_categories = {
                "Performance", "Security", "Usability", 
                "Reliability", "Scalability", "Maintainability"
            }
            for category in v:
                if category not in valid_categories:
                    raise ValueError(f"Invalid category: {category}. Valid categories: {valid_categories}")
        return v


class NonFunctionalRequirementResponse(BaseModel):
    """Response model for a single NFR."""
    id: int
    story_id: int
    category: str
    requirement: str
    priority: Optional[str] = None
    metric: Optional[str] = None
    generated_at: datetime
    model_version: Optional[str] = None
    confidence_score: Optional[float] = None
    
    class Config:
        from_attributes = True


class NFRResponse(BaseModel):
    """Response model for NFR generation/retrieval."""
    story_id: int
    requirements: List[NonFunctionalRequirementResponse]
    generated_at: Optional[datetime] = None
    model_version: Optional[str] = None
    total_count: int
    categories_included: List[str]
    summary: Dict[str, Any] = Field(default_factory=dict)


# Test Case Models
class TestCaseGenerationRequest(BaseModel):
    """Request model for test case generation."""
    regenerate: bool = Field(False, description="Force regeneration even if test cases exist")
    test_types: Optional[List[str]] = Field(
        None,
        description="Filter generation to specific test types",
        example=["Positive", "Negative", "Edge"]
    )
    priority_filter: Optional[str] = Field(
        None,
        description="Filter by priority level",
        pattern="^(Alta|Média|Baixa|High|Medium|Low)$"
    )
    
    @validator('test_types')
    def validate_test_types(cls, v):
        if v is not None:
            valid_types = {"Positive", "Negative", "Edge", "Positivo", "Negativo", "Borda"}
            for test_type in v:
                if test_type not in valid_types:
                    raise ValueError(f"Invalid test type: {test_type}. Valid types: {valid_types}")
        return v


class TestCaseResponse(BaseModel):
    """Response model for a single test case."""
    id: int
    story_id: int
    title: str
    description: Optional[str] = None
    preconditions: Optional[str] = None
    steps: List[str]  # Will be parsed from JSON
    expected_result: str
    test_type: str
    priority: Optional[str] = None
    generated_at: datetime
    model_version: Optional[str] = None
    
    class Config:
        from_attributes = True


class TestCaseListResponse(BaseModel):
    """Response model for test case generation/retrieval."""
    story_id: int
    test_cases: List[TestCaseResponse]
    generated_at: Optional[datetime] = None
    model_version: Optional[str] = None
    total_count: int
    test_types_included: List[str]
    summary: Dict[str, Any] = Field(default_factory=dict)


# Combined Models
class StoryGenerationRequest(BaseModel):
    """Request model for generating both NFRs and test cases."""
    generate_nfr: bool = Field(True, description="Generate Non-Functional Requirements")
    generate_test_cases: bool = Field(True, description="Generate Test Cases")
    regenerate: bool = Field(False, description="Force regeneration")
    nfr_categories: Optional[List[str]] = Field(None, description="NFR categories to generate")
    test_case_types: Optional[List[str]] = Field(None, description="Test case types to generate")


class StoryGenerationResponse(BaseModel):
    """Response model for combined generation."""
    story_id: int
    nfr_response: Optional[NFRResponse] = None
    test_case_response: Optional[TestCaseListResponse] = None
    generation_summary: Dict[str, Any] = Field(default_factory=dict)


# Summary and Statistics Models
class NFRSummaryResponse(BaseModel):
    """Summary statistics for NFRs."""
    story_id: int
    total_nfrs: int
    categories: List[str]
    category_counts: Dict[str, int]
    priority_distribution: Dict[str, int]
    has_metrics: int
    generated_at: Optional[datetime] = None
    model_versions: List[str]


class TestCaseSummaryResponse(BaseModel):
    """Summary statistics for test cases."""
    story_id: int
    total_test_cases: int
    test_types: List[str]
    type_counts: Dict[str, int]
    priority_distribution: Dict[str, int]
    avg_steps_per_case: float
    generated_at: Optional[datetime] = None
    model_versions: List[str]


# Error Models
class GenerationErrorResponse(BaseModel):
    """Error response for generation failures."""
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    suggestions: Optional[List[str]] = None
    fallback_used: bool = False


# Validation Models
class StoryValidationResponse(BaseModel):
    """Response for story validation before generation."""
    story_id: int
    is_valid: bool
    validation_issues: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    estimated_nfr_count: Optional[int] = None
    estimated_test_case_count: Optional[int] = None