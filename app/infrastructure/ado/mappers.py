"""Mappers for converting ADO responses to domain objects."""

import logging
from datetime import datetime
from typing import Any, Dict, Optional

from app.domain.exceptions import ValidationError
from app.infrastructure.ado.client import WorkItemResponse

logger = logging.getLogger(__name__)


class WorkItemMapper:
    """Maps ADO work item responses to domain-friendly data structures."""
    
    def map_work_item_to_dict(self, work_item: WorkItemResponse) -> Dict[str, Any]:
        """Map ADO work item to normalized dictionary."""
        try:
            fields = work_item.fields
            
            # Extract basic fields
            data = {
                "ado_id": str(work_item.id),
                "rev": work_item.rev,
                "work_item_type": fields.get("System.WorkItemType", ""),
                "title": fields.get("System.Title", ""),
                "state": fields.get("System.State"),
                "url": work_item.url,
            }
            
            # Parse changed date
            changed_date_str = fields.get("System.ChangedDate")
            if changed_date_str:
                data["changed_date"] = self._parse_ado_datetime(changed_date_str)
            else:
                raise ValidationError(f"Work item {work_item.id} missing ChangedDate")
            
            # Extract description (can be in different fields)
            description = (
                fields.get("System.Description") or
                fields.get("Microsoft.VSTS.Common.DescriptionHTML") or
                fields.get("System.History")
            )
            if description:
                data["description"] = self._clean_html_content(description)
            
            # Extract acceptance criteria
            acceptance_criteria = (
                fields.get("Microsoft.VSTS.Common.AcceptanceCriteria") or
                fields.get("System.AcceptanceCriteria") or
                fields.get("Custom.AcceptanceCriteria")
            )
            if acceptance_criteria:
                data["acceptance_criteria"] = self._clean_html_content(acceptance_criteria)
            
            # Extract relations for hierarchy resolution
            if work_item.relations:
                data["relations"] = [
                    {"rel": rel.rel, "url": rel.url}
                    for rel in work_item.relations
                ]
            
            return data
            
        except Exception as e:
            logger.error(
                f"Failed to map work item {work_item.id}: {e}",
                extra={"work_item_id": work_item.id, "error": str(e)}
            )
            raise ValidationError(f"Failed to map work item {work_item.id}: {e}")
    
    def _parse_ado_datetime(self, date_str: str) -> datetime:
        """Parse ADO datetime string to datetime object."""
        try:
            # ADO typically returns ISO format with timezone
            # Example: "2023-12-01T10:30:00.000Z"
            if date_str.endswith('Z'):
                date_str = date_str[:-1] + '+00:00'
            
            # Try different datetime formats
            formats = [
                "%Y-%m-%dT%H:%M:%S.%f%z",  # With microseconds and timezone
                "%Y-%m-%dT%H:%M:%S%z",     # Without microseconds but with timezone
                "%Y-%m-%dT%H:%M:%S.%fZ",   # With microseconds, Z timezone
                "%Y-%m-%dT%H:%M:%SZ",      # Without microseconds, Z timezone
                "%Y-%m-%dT%H:%M:%S.%f",    # With microseconds, no timezone
                "%Y-%m-%dT%H:%M:%S",       # Without microseconds, no timezone
            ]
            
            for fmt in formats:
                try:
                    dt = datetime.strptime(date_str, fmt)
                    # If no timezone info, assume UTC
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=datetime.now().astimezone().tzinfo)
                    return dt.astimezone().replace(tzinfo=None)  # Convert to local time, remove timezone
                except ValueError:
                    continue
            
            raise ValueError(f"Unable to parse datetime: {date_str}")
            
        except Exception as e:
            logger.warning(
                f"Failed to parse ADO datetime '{date_str}': {e}",
                extra={"date_string": date_str, "error": str(e)}
            )
            # Fallback to current time
            return datetime.utcnow()
    
    def _clean_html_content(self, content: str) -> str:
        """Clean HTML content from ADO fields."""
        if not content:
            return ""
        
        try:
            import re
            
            # Remove HTML tags
            content = re.sub(r'<[^>]+>', '', content)
            
            # Decode HTML entities
            import html
            content = html.unescape(content)
            
            # Clean up whitespace
            content = re.sub(r'\s+', ' ', content).strip()
            
            return content
            
        except Exception as e:
            logger.warning(
                f"Failed to clean HTML content: {e}",
                extra={"error": str(e)}
            )
            # Return original content if cleaning fails
            return content.strip() if content else ""
    
    def extract_feature_id_from_relations(self, relations: list) -> Optional[str]:
        """Extract feature ID from work item relations."""
        if not relations:
            return None
        
        for relation in relations:
            rel_type = relation.get("rel", "")
            if rel_type == "System.LinkTypes.Hierarchy-Reverse":
                url = relation.get("url", "")
                if "/workItems/" in url:
                    try:
                        # Extract ID from URL like: https://dev.azure.com/org/_apis/wit/workItems/12345
                        feature_id = url.split("/workItems/")[-1]
                        return feature_id
                    except (IndexError, ValueError) as e:
                        logger.warning(
                            f"Failed to extract feature ID from URL {url}: {e}",
                            extra={"url": url, "error": str(e)}
                        )
                        continue
        
        return None