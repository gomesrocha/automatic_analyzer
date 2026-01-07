"""Change detection engine for work items in incremental sync."""

import logging
from datetime import datetime
from typing import Optional

from app.domain.entities import Story
from app.domain.invest_value_objects import ChangeDetectionResult
from app.infrastructure.ado.client import WorkItemResponse
from app.infrastructure.persistence.repositories import RepositoryFactory

logger = logging.getLogger(__name__)


class ChangeDetectionEngine:
    """Detects meaningful changes in work items for incremental sync."""
    
    def __init__(self, repository_factory: RepositoryFactory):
        self.story_repository = repository_factory.story_repository()
        
        # Configuration for change sensitivity
        self.detect_title_changes = True
        self.detect_description_changes = True
        self.detect_criteria_changes = True
        self.detect_state_changes = True
        self.detect_metadata_changes = False  # Usually not important for analysis
        
        # Significant state changes that should trigger reanalysis
        self.significant_states = {
            "Active", "Resolved", "Closed", "Removed", "New", "Approved"
        }
    
    async def analyze_changes(
        self, 
        work_item: WorkItemResponse, 
        last_sync: datetime
    ) -> ChangeDetectionResult:
        """Analyze changes in a work item since last sync."""
        
        result = ChangeDetectionResult(
            item_id=str(work_item.id),
            needs_processing=False
        )
        
        try:
            # Get existing story from database
            existing_story = await self.story_repository.get_by_ado_id(str(work_item.id))
            
            if not existing_story:
                # New story, needs processing
                result.needs_processing = True
                result.add_change_reason("new_story")
                
                logger.debug(
                    f"New story detected: {work_item.id}",
                    extra={"work_item_id": work_item.id}
                )
                
                return result
            
            # Check revision number first
            if work_item.rev > existing_story.rev:
                result.revision_changed = True
                result.add_change_reason("revision_updated")
                
                # Check if content actually changed
                content_changed = await self._analyze_content_changes(existing_story, work_item)
                
                if content_changed:
                    result.needs_processing = True
                    
                logger.debug(
                    f"Revision changed for story {work_item.id}: {existing_story.rev} -> {work_item.rev}",
                    extra={
                        "work_item_id": work_item.id,
                        "old_rev": existing_story.rev,
                        "new_rev": work_item.rev,
                        "content_changed": content_changed
                    }
                )
            
            # Check if work item was modified since last sync
            changed_date = self._extract_changed_date(work_item)
            if changed_date and changed_date > last_sync:
                result.add_change_reason("modified_since_last_sync")
                
                # Only mark for processing if we haven't already determined it needs processing
                if not result.needs_processing:
                    content_changed = await self._analyze_content_changes(existing_story, work_item)
                    if content_changed:
                        result.needs_processing = True
            
            return result
            
        except Exception as e:
            logger.error(
                f"Failed to analyze changes for work item {work_item.id}: {e}",
                extra={
                    "work_item_id": work_item.id,
                    "error": str(e)
                }
            )
            
            # On error, assume it needs processing to be safe
            result.needs_processing = True
            result.add_change_reason(f"analysis_error: {str(e)}")
            return result
    
    async def _analyze_content_changes(
        self, 
        existing_story: Story, 
        work_item: WorkItemResponse
    ) -> bool:
        """Analyze if meaningful content has changed."""
        
        # Extract current content from work item
        current_title = work_item.fields.get("System.Title", "")
        current_description = work_item.fields.get("System.Description", "")
        current_criteria = work_item.fields.get("Microsoft.VSTS.Common.AcceptanceCriteria", "")
        current_state = work_item.fields.get("System.State", "")
        
        changes_detected = []
        
        # Check title changes
        if self.detect_title_changes and self._has_title_changed(existing_story, current_title):
            changes_detected.append("title")
        
        # Check description changes
        if self.detect_description_changes and self._has_description_changed(existing_story, current_description):
            changes_detected.append("description")
        
        # Check acceptance criteria changes
        if self.detect_criteria_changes and self._has_criteria_changed(existing_story, current_criteria):
            changes_detected.append("acceptance_criteria")
        
        # Check state changes
        if self.detect_state_changes and self._has_significant_state_change(existing_story, current_state):
            changes_detected.append("state")
        
        if changes_detected:
            logger.debug(
                f"Content changes detected for story {existing_story.id}",
                extra={
                    "story_id": existing_story.id,
                    "changes": changes_detected
                }
            )
            return True
        
        return False
    
    def _has_title_changed(self, existing_story: Story, current_title: str) -> bool:
        """Check if title has changed significantly."""
        old_title = (existing_story.title or "").strip()
        new_title = (current_title or "").strip()
        
        # Simple comparison - any change in title is significant
        return old_title != new_title
    
    def _has_description_changed(self, existing_story: Story, current_description: str) -> bool:
        """Check if description has changed significantly."""
        old_description = (existing_story.description or "").strip()
        new_description = (current_description or "").strip()
        
        # Remove HTML tags for comparison (ADO sometimes adds/removes HTML)
        old_clean = self._clean_html_content(old_description)
        new_clean = self._clean_html_content(new_description)
        
        # Consider significant if content length changed by more than 10% or content differs
        if old_clean != new_clean:
            length_diff = abs(len(new_clean) - len(old_clean))
            if length_diff > max(10, len(old_clean) * 0.1):  # 10% change or at least 10 chars
                return True
            
            # Check for meaningful word changes
            old_words = set(old_clean.lower().split())
            new_words = set(new_clean.lower().split())
            
            # If more than 20% of words changed, consider it significant
            if old_words and new_words:
                common_words = old_words.intersection(new_words)
                total_unique_words = len(old_words.union(new_words))
                if total_unique_words > 0:
                    similarity = len(common_words) / total_unique_words
                    return similarity < 0.8  # Less than 80% similarity
        
        return False
    
    def _has_criteria_changed(self, existing_story: Story, current_criteria: str) -> bool:
        """Check if acceptance criteria have changed."""
        old_criteria = (existing_story.acceptance_criteria or "").strip()
        new_criteria = (current_criteria or "").strip()
        
        # Clean HTML content
        old_clean = self._clean_html_content(old_criteria)
        new_clean = self._clean_html_content(new_criteria)
        
        # Any change in acceptance criteria is significant for INVEST analysis
        return old_clean != new_clean
    
    def _has_significant_state_change(self, existing_story: Story, current_state: str) -> bool:
        """Check if state change is significant enough to trigger reanalysis."""
        old_state = (existing_story.state or "").strip()
        new_state = (current_state or "").strip()
        
        if old_state == new_state:
            return False
        
        # Only consider changes involving significant states
        return (old_state in self.significant_states or 
                new_state in self.significant_states)
    
    def _clean_html_content(self, content: str) -> str:
        """Clean HTML content for comparison."""
        if not content:
            return ""
        
        import re
        
        # Remove HTML tags
        content = re.sub(r'<[^>]+>', '', content)
        
        # Normalize whitespace
        content = re.sub(r'\s+', ' ', content)
        
        # Remove common HTML entities
        content = content.replace('&nbsp;', ' ')
        content = content.replace('&amp;', '&')
        content = content.replace('&lt;', '<')
        content = content.replace('&gt;', '>')
        content = content.replace('&quot;', '"')
        
        return content.strip()
    
    def _extract_changed_date(self, work_item: WorkItemResponse) -> Optional[datetime]:
        """Extract changed date from work item."""
        try:
            changed_date_str = work_item.fields.get("System.ChangedDate")
            if changed_date_str:
                # Parse ISO format datetime
                if isinstance(changed_date_str, str):
                    # Remove timezone info if present for simple parsing
                    if 'T' in changed_date_str:
                        date_part = changed_date_str.split('T')[0]
                        time_part = changed_date_str.split('T')[1]
                        if '+' in time_part:
                            time_part = time_part.split('+')[0]
                        elif 'Z' in time_part:
                            time_part = time_part.replace('Z', '')
                        
                        datetime_str = f"{date_part}T{time_part}"
                        return datetime.fromisoformat(datetime_str)
                
                elif isinstance(changed_date_str, datetime):
                    return changed_date_str
            
            return None
            
        except Exception as e:
            logger.warning(
                f"Failed to parse changed date for work item {work_item.id}: {e}",
                extra={
                    "work_item_id": work_item.id,
                    "changed_date_raw": work_item.fields.get("System.ChangedDate"),
                    "error": str(e)
                }
            )
            return None
    
    async def needs_processing(
        self, 
        work_item: WorkItemResponse, 
        last_sync: datetime
    ) -> bool:
        """Simple check if work item needs processing (backward compatibility)."""
        result = await self.analyze_changes(work_item, last_sync)
        return result.needs_processing
    
    def configure_detection_sensitivity(
        self,
        detect_title_changes: bool = True,
        detect_description_changes: bool = True,
        detect_criteria_changes: bool = True,
        detect_state_changes: bool = True,
        detect_metadata_changes: bool = False
    ) -> None:
        """Configure what types of changes to detect."""
        self.detect_title_changes = detect_title_changes
        self.detect_description_changes = detect_description_changes
        self.detect_criteria_changes = detect_criteria_changes
        self.detect_state_changes = detect_state_changes
        self.detect_metadata_changes = detect_metadata_changes
        
        logger.info(
            "Change detection sensitivity configured",
            extra={
                "detect_title": detect_title_changes,
                "detect_description": detect_description_changes,
                "detect_criteria": detect_criteria_changes,
                "detect_state": detect_state_changes,
                "detect_metadata": detect_metadata_changes
            }
        )
    
    def add_significant_state(self, state: str) -> None:
        """Add a state that should trigger reanalysis when changed."""
        self.significant_states.add(state)
        logger.debug(f"Added significant state: {state}")
    
    def remove_significant_state(self, state: str) -> None:
        """Remove a state from significant states."""
        self.significant_states.discard(state)
        logger.debug(f"Removed significant state: {state}")
    
    def get_detection_config(self) -> dict:
        """Get current detection configuration."""
        return {
            "detect_title_changes": self.detect_title_changes,
            "detect_description_changes": self.detect_description_changes,
            "detect_criteria_changes": self.detect_criteria_changes,
            "detect_state_changes": self.detect_state_changes,
            "detect_metadata_changes": self.detect_metadata_changes,
            "significant_states": list(self.significant_states)
        }