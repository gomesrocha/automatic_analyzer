"""Domain entities for the ADO Sync Analyzer system."""

import hashlib
from datetime import datetime
from typing import Optional
from uuid import uuid4

from pydantic import Field, computed_field
from sqlmodel import Column, DateTime, SQLModel, Text, UniqueConstraint


class Client(SQLModel, table=True):
    """Client entity representing an Azure DevOps organization."""
    
    __tablename__ = "clients"
    __table_args__ = (
        UniqueConstraint("name", name="uq_client_name"),
    )
    
    id: Optional[str] = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    name: str = Field(max_length=255, description="Client display name")
    organization: str = Field(max_length=255, description="Azure DevOps organization name")
    pat: str = Field(description="Personal Access Token (encrypted)")
    is_active: bool = Field(default=True, description="Whether client is active for sync")
    last_sync_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True)),
        description="Last successful sync timestamp"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Creation timestamp"
    )
    
    def __repr__(self) -> str:
        return f"Client(id={self.id}, name='{self.name}', organization='{self.organization}')"


class Project(SQLModel, table=True):
    """Project entity representing an Azure DevOps project."""
    
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("client_id", "ado_id", name="uq_project_client_ado"),
    )
    
    id: Optional[str] = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    client_id: str = Field(foreign_key="clients.id", description="Reference to client")
    ado_id: str = Field(max_length=255, description="Azure DevOps project ID")
    name: str = Field(max_length=255, description="Project name")
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Creation timestamp"
    )
    
    def __repr__(self) -> str:
        return f"Project(id={self.id}, name='{self.name}', ado_id='{self.ado_id}')"


class Feature(SQLModel, table=True):
    """Feature entity representing an Azure DevOps feature (formerly Epic)."""
    
    __tablename__ = "features"
    __table_args__ = (
        UniqueConstraint("project_id", "ado_id", name="uq_feature_project_ado"),
    )
    
    id: Optional[str] = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    project_id: str = Field(foreign_key="projects.id", description="Reference to project")
    ado_id: str = Field(max_length=255, description="Azure DevOps feature ID")
    title: str = Field(sa_column=Column(Text), description="Feature title")
    state: Optional[str] = Field(max_length=100, description="Feature state")
    url: Optional[str] = Field(sa_column=Column(Text), description="Feature URL")
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Creation timestamp"
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Last update timestamp"
    )
    
    def __repr__(self) -> str:
        return f"Feature(id={self.id}, title='{self.title}', ado_id='{self.ado_id}')"


# Legacy Epic class for backward compatibility during migration
class Epic(SQLModel, table=True):
    """Epic entity - DEPRECATED: Use Feature instead."""
    
    __tablename__ = "epics"
    __table_args__ = (
        UniqueConstraint("project_id", "ado_id", name="uq_epic_project_ado"),
    )
    
    id: Optional[str] = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    project_id: str = Field(foreign_key="projects.id", description="Reference to project")
    ado_id: str = Field(max_length=255, description="Azure DevOps epic ID")
    title: str = Field(sa_column=Column(Text), description="Epic title")
    state: Optional[str] = Field(max_length=100, description="Epic state")
    url: Optional[str] = Field(sa_column=Column(Text), description="Epic URL")
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Creation timestamp"
    )
    
    def __repr__(self) -> str:
        return f"Epic(id={self.id}, title='{self.title}', ado_id='{self.ado_id}')"


class Story(SQLModel, table=True):
    """Story entity representing an Azure DevOps user story or PBI."""
    
    __tablename__ = "stories"
    __table_args__ = (
        UniqueConstraint("project_id", "ado_id", name="uq_story_project_ado"),
    )
    
    id: Optional[str] = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    project_id: str = Field(foreign_key="projects.id", description="Reference to project")
    feature_id: Optional[str] = Field(
        default=None,
        foreign_key="features.id",
        description="Reference to feature (optional)"
    )
    epic_id: Optional[str] = Field(
        default=None,
        foreign_key="epics.id",
        description="Reference to epic (DEPRECATED - use feature_id)"
    )
    
    # Enhanced tracking fields
    first_analysis_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True)),
        description="Timestamp of first analysis"
    )
    last_analysis_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True)),
        description="Timestamp of last analysis"
    )
    analysis_count: int = Field(
        default=0,
        description="Number of analyses performed"
    )
    ado_id: str = Field(max_length=255, description="Azure DevOps work item ID")
    work_item_type: str = Field(max_length=100, description="Work item type (User Story, PBI, etc.)")
    title: str = Field(sa_column=Column(Text), description="Story title")
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="Story description"
    )
    acceptance_criteria: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="Acceptance criteria"
    )
    state: Optional[str] = Field(max_length=100, description="Story state")
    changed_date: datetime = Field(
        sa_column=Column(DateTime(timezone=True)),
        description="Last changed date from ADO"
    )
    rev: int = Field(description="Revision number from ADO")
    url: Optional[str] = Field(sa_column=Column(Text), description="Story URL")
    content_hash: str = Field(
        max_length=64,
        description="SHA256 hash of content for change detection"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Creation timestamp"
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Last update timestamp"
    )
    
    @staticmethod
    def calculate_content_hash(
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None
    ) -> str:
        """Calculate SHA256 hash of story content for change detection."""
        content = (
            (title or "").strip() +
            (description or "").strip() +
            (acceptance_criteria or "").strip()
        )
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    @computed_field
    @property
    def current_content_hash(self) -> str:
        """Calculate current content hash based on current field values."""
        return self.calculate_content_hash(
            self.title,
            self.description,
            self.acceptance_criteria
        )
    
    def has_content_changed(self) -> bool:
        """Check if content has changed since last hash calculation."""
        return self.content_hash != self.current_content_hash
    
    def update_content_hash(self) -> None:
        """Update the stored content hash to current content."""
        self.content_hash = self.current_content_hash
        self.updated_at = datetime.utcnow()
    
    def __repr__(self) -> str:
        return f"Story(id={self.id}, title='{self.title[:50]}...', ado_id='{self.ado_id}')"


class Analysis(SQLModel, table=True):
    """Analysis entity representing AI-generated story analysis."""
    
    __tablename__ = "analyses"
    
    id: Optional[str] = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    story_id: str = Field(foreign_key="stories.id", description="Reference to story")
    model_name: str = Field(max_length=100, description="AI model used for analysis")
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Analysis creation timestamp"
    )
    overall_score: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
        description="Overall quality score (1-5)"
    )
    smart_json: Optional[dict] = Field(
        default=None,
        description="SMART criteria analysis (JSON)"
    )
    feasibility: Optional[dict] = Field(
        default=None,
        description="Feasibility analysis (JSON)"
    )
    testability: Optional[dict] = Field(
        default=None,
        description="Testability analysis (JSON)"
    )
    input_hash: str = Field(
        max_length=64,
        description="SHA256 hash of input content"
    )
    analysis_text: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="Raw analysis text or error message"
    )
    
    # Evolution tracking fields
    version: int = Field(
        default=1,
        description="Version number of this analysis for the story"
    )
    previous_score: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
        description="Previous overall score for comparison"
    )
    score_delta: Optional[int] = Field(
        default=None,
        description="Change in score from previous analysis"
    )
    change_reason: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Reason for analysis change (content_changed, reanalysis, etc.)"
    )
    model_version: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Version of the model used for analysis"
    )
    processing_time_ms: Optional[int] = Field(
        default=None,
        description="Processing time in milliseconds"
    )
    
    def __repr__(self) -> str:
        score_str = f"score={self.overall_score}" if self.overall_score else "no_score"
        version_str = f"v{self.version}" if self.version else "v1"
        return f"Analysis(id={self.id}, {score_str}, {version_str}, model='{self.model_name}')"