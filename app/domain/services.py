"""Domain services for business logic that doesn't belong to a single entity."""

import hashlib
from datetime import datetime, timedelta
from typing import List, Optional

from app.domain.entities import Analysis, Story
from app.domain.exceptions import DomainInvariantError
from app.domain.value_objects import AnalysisComponents


class ContentHashService:
    """Service for managing content hash calculations and comparisons."""
    
    @staticmethod
    def calculate_story_hash(
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None
    ) -> str:
        """Calculate SHA256 hash of story content."""
        content = (
            (title or "").strip() +
            (description or "").strip() +
            (acceptance_criteria or "").strip()
        )
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    @staticmethod
    def has_content_changed(story: Story) -> bool:
        """Check if story content has changed since last hash."""
        current_hash = ContentHashService.calculate_story_hash(
            story.title,
            story.description,
            story.acceptance_criteria
        )
        return story.content_hash != current_hash
    
    @staticmethod
    def should_trigger_analysis(story: Story, force_reanalysis: bool = False) -> bool:
        """Determine if analysis should be triggered for a story."""
        if force_reanalysis:
            return True
        
        return ContentHashService.has_content_changed(story)


class SyncWindowService:
    """Service for managing synchronization time windows."""
    
    @staticmethod
    def calculate_sync_since(last_sync: Optional[datetime]) -> Optional[datetime]:
        """Calculate the 'since' timestamp for incremental sync with safety window."""
        if last_sync is None:
            return None
        
        # Subtract 1 day as safety window to avoid missing items due to clock skew
        safety_window = timedelta(days=1)
        return last_sync - safety_window
    
    @staticmethod
    def is_sync_needed(
        last_sync: Optional[datetime],
        interval_minutes: int
    ) -> bool:
        """Check if sync is needed based on last sync time and interval."""
        if last_sync is None:
            return True
        
        next_sync_time = last_sync + timedelta(minutes=interval_minutes)
        return datetime.utcnow() >= next_sync_time


class AnalysisValidationService:
    """Service for validating analysis results and components."""
    
    @staticmethod
    def validate_analysis_components(components: AnalysisComponents) -> None:
        """Validate analysis components for business rules."""
        if components.overall_score is not None:
            if not (1 <= components.overall_score <= 5):
                raise DomainInvariantError(
                    f"Overall score must be between 1-5, got {components.overall_score}"
                )
    
    @staticmethod
    def is_analysis_recent(analysis: Analysis, max_age_days: int = 30) -> bool:
        """Check if analysis is recent enough to be considered valid."""
        age = datetime.utcnow() - analysis.created_at
        return age.days <= max_age_days
    
    @staticmethod
    def get_latest_analysis(analyses: List[Analysis]) -> Optional[Analysis]:
        """Get the most recent analysis from a list."""
        if not analyses:
            return None
        
        return max(analyses, key=lambda a: a.created_at)


class HierarchyResolutionService:
    """Service for resolving work item hierarchies."""
    
    @staticmethod
    def extract_feature_id_from_relations(relations: List[dict]) -> Optional[str]:
        """Extract feature ID from ADO work item relations."""
        for relation in relations:
            if relation.get("rel") == "System.LinkTypes.Hierarchy-Reverse":
                # Extract ID from URL like: https://dev.azure.com/org/_apis/wit/workItems/12345
                url = relation.get("url", "")
                if "/workItems/" in url:
                    try:
                        feature_id = url.split("/workItems/")[-1]
                        return feature_id
                    except (IndexError, ValueError):
                        continue
        
        return None
    
    @staticmethod
    def extract_epic_id_from_relations(relations: List[dict]) -> Optional[str]:
        """Extract epic ID from ADO work item relations - DEPRECATED: Use extract_feature_id_from_relations."""
        return HierarchyResolutionService.extract_feature_id_from_relations(relations)
    
    @staticmethod
    def validate_hierarchy_cycle(
        story_id: str,
        feature_id: Optional[str],
        visited_ids: Optional[set] = None
    ) -> None:
        """Validate that hierarchy doesn't create cycles."""
        if visited_ids is None:
            visited_ids = set()
        
        if story_id in visited_ids:
            raise DomainInvariantError(f"Hierarchy cycle detected involving story {story_id}")
        
        if feature_id and feature_id == story_id:
            raise DomainInvariantError(f"Story {story_id} cannot be its own feature")


class ClientValidationService:
    """Service for client-related business validations."""
    
    @staticmethod
    def validate_client_name(name: str) -> None:
        """Validate client name according to business rules."""
        if not name or not name.strip():
            raise DomainInvariantError("Client name cannot be empty")
        
        if len(name.strip()) < 2:
            raise DomainInvariantError("Client name must be at least 2 characters")
        
        if len(name.strip()) > 255:
            raise DomainInvariantError("Client name cannot exceed 255 characters")
    
    @staticmethod
    def validate_organization_name(organization: str) -> None:
        """Validate organization name according to business rules."""
        if not organization or not organization.strip():
            raise DomainInvariantError("Organization name cannot be empty")
        
        # ADO organization names have specific constraints
        import re
        if not re.match(r'^[a-zA-Z0-9\-_]+$', organization.strip()):
            raise DomainInvariantError(
                "Organization name can only contain letters, numbers, hyphens, and underscores"
            )