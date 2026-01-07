"""Simplified domain entities using SQLAlchemy directly."""

import hashlib
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Client(Base):
    """Client entity representing an Azure DevOps organization."""
    
    __tablename__ = "clients"
    __table_args__ = (
        UniqueConstraint("name", name="uq_client_name"),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    organization = Column(String(255), nullable=False)
    pat = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"Client(id={self.id}, name='{self.name}', organization='{self.organization}')"


class Project(Base):
    """Project entity representing an Azure DevOps project."""
    
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("client_id", "ado_id", name="uq_project_client_ado"),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    ado_id = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"Project(id={self.id}, name='{self.name}', ado_id='{self.ado_id}')"


class Feature(Base):
    """Feature entity representing an Azure DevOps feature (formerly Epic)."""
    
    __tablename__ = "features"
    __table_args__ = (
        UniqueConstraint("project_id", "ado_id", name="uq_feature_project_ado"),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    ado_id = Column(String(255), nullable=False)
    title = Column(Text, nullable=False)
    state = Column(String(100), nullable=True)
    url = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"Feature(id={self.id}, title='{self.title}', ado_id='{self.ado_id}')"


# Legacy Epic class for backward compatibility during migration
class Epic(Base):
    """Epic entity - DEPRECATED: Use Feature instead."""
    
    __tablename__ = "epics"
    __table_args__ = (
        UniqueConstraint("project_id", "ado_id", name="uq_epic_project_ado"),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    ado_id = Column(String(255), nullable=False)
    title = Column(Text, nullable=False)
    state = Column(String(100), nullable=True)
    url = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"Epic(id={self.id}, title='{self.title}', ado_id='{self.ado_id}')"


class Story(Base):
    """Story entity representing an Azure DevOps user story or PBI."""
    
    __tablename__ = "stories"
    __table_args__ = (
        UniqueConstraint("project_id", "ado_id", name="uq_story_project_ado"),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    feature_id = Column(Integer, ForeignKey("features.id"), nullable=True)
    epic_id = Column(Integer, ForeignKey("epics.id"), nullable=True)  # Legacy - will be migrated
    ado_id = Column(String(255), nullable=False)
    work_item_type = Column(String(100), nullable=False)
    title = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    acceptance_criteria = Column(Text, nullable=True)
    state = Column(String(100), nullable=True)
    changed_date = Column(DateTime(timezone=True), nullable=False)
    rev = Column(Integer, nullable=False)
    url = Column(Text, nullable=True)
    content_hash = Column(String(64), nullable=False)
    
    # Enhanced tracking fields
    first_analysis_at = Column(DateTime(timezone=True), nullable=True)
    last_analysis_at = Column(DateTime(timezone=True), nullable=True)
    analysis_count = Column(Integer, default=0, nullable=False)
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    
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
    
    def has_content_changed(self) -> bool:
        """Check if content has changed since last hash calculation."""
        current_hash = self.calculate_content_hash(
            self.title, self.description, self.acceptance_criteria
        )
        return self.content_hash != current_hash
    
    def update_content_hash(self) -> None:
        """Update the stored content hash to current content."""
        self.content_hash = self.calculate_content_hash(
            self.title, self.description, self.acceptance_criteria
        )
        self.updated_at = datetime.utcnow()
    
    # Relationships
    non_functional_requirements = relationship("NonFunctionalRequirement", back_populates="story", cascade="all, delete-orphan")
    test_cases = relationship("TestCase", back_populates="story", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"Story(id={self.id}, title='{self.title[:50]}...', ado_id='{self.ado_id}')"


class Analysis(Base):
    """Analysis entity representing AI-generated story analysis."""
    
    __tablename__ = "analyses"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False)
    model_name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    overall_score = Column(Integer, nullable=True)
    smart_json = Column(Text, nullable=True)  # JSON as text
    feasibility = Column(Text, nullable=True)  # JSON as text
    testability = Column(Text, nullable=True)  # JSON as text
    input_hash = Column(String(64), nullable=False)
    analysis_text = Column(Text, nullable=True)
    
    # Evolution tracking fields
    version = Column(Integer, default=1, nullable=False)
    previous_score = Column(Integer, nullable=True)
    score_delta = Column(Integer, nullable=True)
    change_reason = Column(String(100), nullable=True)  # content_changed, reanalysis, etc.
    model_version = Column(String(50), nullable=True)  # Version of the model used
    processing_time_ms = Column(Integer, nullable=True)  # Processing time in milliseconds
    
    # INVEST specific fields
    independent_score = Column(Integer, nullable=True)
    negotiable_score = Column(Integer, nullable=True)
    valuable_score = Column(Integer, nullable=True)
    estimable_score = Column(Integer, nullable=True)
    small_score = Column(Integer, nullable=True)
    testable_score = Column(Integer, nullable=True)
    
    # Penalty tracking
    has_acceptance_criteria = Column(Boolean, default=True, nullable=False)
    penalty_reason = Column(String(100), nullable=True)
    
    # INVEST analysis text
    invest_analysis_text = Column(Text, nullable=True)
    
    def __init__(self, **kwargs):
        """Initialize Analysis with JSON serialization for dict fields."""
        import json
        
        # Convert dict fields to JSON strings
        for field in ['smart_json', 'feasibility', 'testability']:
            if field in kwargs and kwargs[field] is not None:
                if isinstance(kwargs[field], dict):
                    kwargs[field] = json.dumps(kwargs[field])
        
        super().__init__(**kwargs)
    
    def validate_invest_scores(self) -> bool:
        """Validate that INVEST scores are in valid range (1-5)."""
        invest_fields = [
            self.independent_score, self.negotiable_score, self.valuable_score,
            self.estimable_score, self.small_score, self.testable_score
        ]
        
        for score in invest_fields:
            if score is not None and (score < 1 or score > 5):
                return False
        return True
    
    def get_invest_scores(self) -> dict:
        """Get INVEST scores as dictionary."""
        return {
            'independent': self.independent_score,
            'negotiable': self.negotiable_score,
            'valuable': self.valuable_score,
            'estimable': self.estimable_score,
            'small': self.small_score,
            'testable': self.testable_score
        }
    
    def set_invest_scores(self, scores: dict) -> None:
        """Set INVEST scores from dictionary."""
        self.independent_score = scores.get('independent')
        self.negotiable_score = scores.get('negotiable')
        self.valuable_score = scores.get('valuable')
        self.estimable_score = scores.get('estimable')
        self.small_score = scores.get('small')
        self.testable_score = scores.get('testable')
    
    def calculate_invest_average(self) -> Optional[float]:
        """Calculate average INVEST score."""
        scores = [
            score for score in [
                self.independent_score, self.negotiable_score, self.valuable_score,
                self.estimable_score, self.small_score, self.testable_score
            ] if score is not None
        ]
        
        if not scores:
            return None
        
        return sum(scores) / len(scores)
    
    def has_invest_analysis(self) -> bool:
        """Check if analysis has INVEST scores."""
        return any([
            self.independent_score is not None,
            self.negotiable_score is not None,
            self.valuable_score is not None,
            self.estimable_score is not None,
            self.small_score is not None,
            self.testable_score is not None
        ])
    
    def get_quality_level(self) -> str:
        """Get quality level based on overall score."""
        if self.overall_score is None:
            return "unknown"
        elif self.overall_score >= 5:
            return "excellent"
        elif self.overall_score >= 4:
            return "good"
        elif self.overall_score >= 3:
            return "average"
        elif self.overall_score >= 2:
            return "poor"
        else:
            return "critical"
    
    def __repr__(self) -> str:
        score_str = f"score={self.overall_score}" if self.overall_score else "no_score"
        version_str = f"v{self.version}" if self.version else "v1"
        invest_str = "INVEST" if self.has_invest_analysis() else "legacy"
        return f"Analysis(id={self.id}, {score_str}, {version_str}, {invest_str}, model='{self.model_name}')"


class Report(Base):
    """Report entity representing generated reports."""
    
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    report_type = Column(String(50), nullable=False)  # html, json, etc.
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    
    # Filters applied
    filters_json = Column(Text, nullable=True)  # JSON with filters
    
    # Report metrics
    total_stories = Column(Integer, nullable=False)
    analyzed_stories = Column(Integer, nullable=False)
    avg_score = Column(Float, nullable=True)
    
    # Generated files
    file_path = Column(String(500), nullable=True)
    file_size_bytes = Column(Integer, nullable=True)
    
    # Metadata
    generated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    generated_by = Column(String(100), nullable=True)  # user/system
    expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # Status
    status = Column(String(20), default="pending", nullable=False)  # pending, generating, completed, failed
    error_message = Column(Text, nullable=True)
    
    def __repr__(self) -> str:
        return f"Report(id={self.id}, type='{self.report_type}', status='{self.status}')"


class NonFunctionalRequirement(Base):
    """Non-functional requirement entity generated from user stories."""
    
    __tablename__ = "non_functional_requirements"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False)
    
    # Requirement details
    category = Column(String(100), nullable=False)  # Performance, Security, Usability, etc.
    requirement = Column(Text, nullable=False)
    priority = Column(String(20), nullable=True)  # High, Medium, Low
    metric = Column(String(255), nullable=True)  # Quantifiable metric if applicable
    
    # Generation metadata
    generated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    model_version = Column(String(100), nullable=True)
    confidence_score = Column(Float, nullable=True)  # 0.0 to 1.0
    
    # Relationships
    story = relationship("Story", back_populates="non_functional_requirements")
    
    def __repr__(self) -> str:
        return f"NonFunctionalRequirement(id={self.id}, category='{self.category}', story_id={self.story_id})"


class TestCase(Base):
    """Test case entity generated from user stories."""
    
    __tablename__ = "test_cases"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False)
    
    # Test case details
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    preconditions = Column(Text, nullable=True)
    steps = Column(Text, nullable=False)  # JSON string with list of steps
    expected_result = Column(Text, nullable=False)
    test_type = Column(String(50), nullable=False)  # Positive, Negative, Edge
    priority = Column(String(20), nullable=True)  # High, Medium, Low
    
    # Generation metadata
    generated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    model_version = Column(String(100), nullable=True)
    
    # Relationships
    story = relationship("Story", back_populates="test_cases")
    
    def __repr__(self) -> str:
        return f"TestCase(id={self.id}, title='{self.title}', type='{self.test_type}', story_id={self.story_id})"