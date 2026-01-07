"""Value objects and data models for INVEST criteria validation."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum


class SyncType(Enum):
    """Types of synchronization."""
    FULL = "full"
    INCREMENTAL = "incremental"


class SyncStatus(Enum):
    """Synchronization status."""
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class QualityLevel(Enum):
    """Quality levels based on scores."""
    CRITICAL = "critical"  # 1
    POOR = "poor"         # 2
    AVERAGE = "average"   # 3
    GOOD = "good"         # 4
    EXCELLENT = "excellent"  # 5
    
    @classmethod
    def from_score(cls, score: Optional[int]) -> 'QualityLevel':
        """Get quality level from score."""
        if score is None:
            return cls.CRITICAL
        elif score >= 5:
            return cls.EXCELLENT
        elif score >= 4:
            return cls.GOOD
        elif score >= 3:
            return cls.AVERAGE
        elif score >= 2:
            return cls.POOR
        else:
            return cls.CRITICAL


@dataclass
class INVESTScores:
    """INVEST scores for a User Story."""
    independent: int
    negotiable: int
    valuable: int
    estimable: int
    small: int
    testable: int
    
    def __post_init__(self):
        """Validate scores after initialization."""
        for field_name, value in self.__dict__.items():
            if not isinstance(value, int) or value < 1 or value > 5:
                raise ValueError(f"INVEST score {field_name} must be an integer between 1 and 5, got {value}")
    
    def to_dict(self) -> Dict[str, int]:
        """Convert to dictionary."""
        return {
            'independent': self.independent,
            'negotiable': self.negotiable,
            'valuable': self.valuable,
            'estimable': self.estimable,
            'small': self.small,
            'testable': self.testable
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> 'INVESTScores':
        """Create from dictionary."""
        return cls(
            independent=data.get('independent', 1),
            negotiable=data.get('negotiable', 1),
            valuable=data.get('valuable', 1),
            estimable=data.get('estimable', 1),
            small=data.get('small', 1),
            testable=data.get('testable', 1)
        )
    
    def average(self) -> float:
        """Calculate average score."""
        scores = [
            self.independent, self.negotiable, self.valuable,
            self.estimable, self.small, self.testable
        ]
        return sum(scores) / len(scores)
    
    def get_low_scores(self, threshold: int = 2) -> List[str]:
        """Get list of criteria with low scores."""
        low_criteria = []
        criteria_map = {
            'independent': self.independent,
            'negotiable': self.negotiable,
            'valuable': self.valuable,
            'estimable': self.estimable,
            'small': self.small,
            'testable': self.testable
        }
        
        for criterion, score in criteria_map.items():
            if score <= threshold:
                low_criteria.append(criterion)
        
        return low_criteria
    
    def get_quality_level(self) -> QualityLevel:
        """Get overall quality level based on average score."""
        return QualityLevel.from_score(round(self.average()))


@dataclass
class INVESTAnalysis:
    """Complete INVEST analysis result."""
    story_id: int
    independent_score: int
    negotiable_score: int
    valuable_score: int
    estimable_score: int
    small_score: int
    testable_score: int
    overall_score: int
    has_acceptance_criteria: bool
    penalty_reason: Optional[str] = None
    recommendations: Optional[str] = None
    raw_analysis: Optional[str] = None
    analysis_timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def __post_init__(self):
        """Validate analysis after initialization."""
        # Validate overall score
        if not isinstance(self.overall_score, int) or self.overall_score < 1 or self.overall_score > 5:
            raise ValueError(f"Overall score must be between 1 and 5, got {self.overall_score}")
    
    @property
    def invest_scores(self) -> INVESTScores:
        """Get INVEST scores as INVESTScores object."""
        return INVESTScores(
            independent=self.independent_score,
            negotiable=self.negotiable_score,
            valuable=self.valuable_score,
            estimable=self.estimable_score,
            small=self.small_score,
            testable=self.testable_score
        )
    
    @property
    def quality_level(self) -> QualityLevel:
        """Get quality level based on overall score."""
        return QualityLevel.from_score(self.overall_score)
    
    @property
    def has_penalty(self) -> bool:
        """Check if analysis has penalty applied."""
        return self.penalty_reason is not None
    
    @property
    def is_testable(self) -> bool:
        """Check if story is considered testable."""
        return self.testable_score >= 3 and self.has_acceptance_criteria
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'story_id': self.story_id,
            'invest_scores': self.invest_scores.to_dict(),
            'overall_score': self.overall_score,
            'quality_level': self.quality_level.value,
            'has_acceptance_criteria': self.has_acceptance_criteria,
            'penalty_reason': self.penalty_reason,
            'recommendations': self.recommendations,
            'is_testable': self.is_testable,
            'analysis_timestamp': self.analysis_timestamp.isoformat()
        }


@dataclass
class IncrementalSyncResult:
    """Result of incremental synchronization."""
    project_id: int
    sync_type: SyncType
    items_checked: int = 0
    items_changed: int = 0
    items_processed: int = 0
    errors_count: int = 0
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    status: SyncStatus = SyncStatus.RUNNING
    error_message: Optional[str] = None
    errors: List[Dict[str, Any]] = field(default_factory=list)
    
    def mark_completed(self, success: bool = True, error_message: Optional[str] = None):
        """Mark sync as completed."""
        self.completed_at = datetime.utcnow()
        self.status = SyncStatus.COMPLETED if success else SyncStatus.FAILED
        if error_message:
            self.error_message = error_message
    
    def add_error(self, item_id: str, error: str):
        """Add error to the sync result."""
        self.errors.append({
            'item_id': item_id,
            'error': error,
            'timestamp': datetime.utcnow().isoformat()
        })
        self.errors_count += 1
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate sync duration in seconds."""
        if not self.completed_at:
            return None
        return (self.completed_at - self.started_at).total_seconds()
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.items_checked == 0:
            return 1.0
        return (self.items_processed - self.errors_count) / self.items_checked
    
    @property
    def change_rate(self) -> float:
        """Calculate change rate (changed / checked)."""
        if self.items_checked == 0:
            return 0.0
        return self.items_changed / self.items_checked
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'project_id': self.project_id,
            'sync_type': self.sync_type.value,
            'items_checked': self.items_checked,
            'items_changed': self.items_changed,
            'items_processed': self.items_processed,
            'errors_count': self.errors_count,
            'started_at': self.started_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'status': self.status.value,
            'error_message': self.error_message,
            'duration_seconds': self.duration_seconds,
            'success_rate': self.success_rate,
            'change_rate': self.change_rate,
            'errors': self.errors
        }


@dataclass
class ChangeDetectionResult:
    """Result of change detection for a work item."""
    item_id: str
    needs_processing: bool
    change_reasons: List[str] = field(default_factory=list)
    content_changed: bool = False
    revision_changed: bool = False
    state_changed: bool = False
    
    def add_change_reason(self, reason: str):
        """Add a change reason."""
        if reason not in self.change_reasons:
            self.change_reasons.append(reason)
    
    @property
    def has_changes(self) -> bool:
        """Check if any changes were detected."""
        return len(self.change_reasons) > 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'item_id': self.item_id,
            'needs_processing': self.needs_processing,
            'change_reasons': self.change_reasons,
            'content_changed': self.content_changed,
            'revision_changed': self.revision_changed,
            'state_changed': self.state_changed,
            'has_changes': self.has_changes
        }


@dataclass
class INVESTMetrics:
    """Aggregated INVEST metrics for reporting."""
    total_stories: int
    stories_with_invest: int
    stories_without_criteria: int
    average_scores: Dict[str, float]
    score_distribution: Dict[str, int]  # quality_level -> count
    low_scoring_criteria: List[str]  # criteria that commonly score low
    
    @property
    def invest_coverage(self) -> float:
        """Percentage of stories with INVEST analysis."""
        if self.total_stories == 0:
            return 0.0
        return self.stories_with_invest / self.total_stories
    
    @property
    def criteria_coverage(self) -> float:
        """Percentage of stories with acceptance criteria."""
        if self.total_stories == 0:
            return 0.0
        return (self.total_stories - self.stories_without_criteria) / self.total_stories
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'total_stories': self.total_stories,
            'stories_with_invest': self.stories_with_invest,
            'stories_without_criteria': self.stories_without_criteria,
            'invest_coverage': self.invest_coverage,
            'criteria_coverage': self.criteria_coverage,
            'average_scores': self.average_scores,
            'score_distribution': self.score_distribution,
            'low_scoring_criteria': self.low_scoring_criteria
        }


@dataclass
class SyncConfiguration:
    """Configuration for incremental sync."""
    batch_size: int = 100
    max_retries: int = 3
    retry_delay_seconds: int = 5
    change_detection_sensitivity: float = 0.8  # 0.0 = detect all changes, 1.0 = detect only major changes
    sync_frequency_minutes: int = 15
    history_retention_days: int = 30
    
    def validate(self) -> bool:
        """Validate configuration values."""
        if self.batch_size <= 0 or self.batch_size > 1000:
            return False
        if self.max_retries < 0 or self.max_retries > 10:
            return False
        if self.retry_delay_seconds < 1 or self.retry_delay_seconds > 300:
            return False
        if self.change_detection_sensitivity < 0.0 or self.change_detection_sensitivity > 1.0:
            return False
        if self.sync_frequency_minutes < 1 or self.sync_frequency_minutes > 1440:
            return False
        if self.history_retention_days < 1 or self.history_retention_days > 365:
            return False
        return True