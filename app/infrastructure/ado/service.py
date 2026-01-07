"""Azure DevOps service layer with business logic."""

import logging
from datetime import datetime
from typing import List, Optional

from app.domain.exceptions import AdoClientError, ValidationError
from app.domain.services import HierarchyResolutionService
from app.infrastructure.ado.client import AdoClient, ProjectResponse, WorkItemResponse
from app.infrastructure.ado.mappers import WorkItemMapper

logger = logging.getLogger(__name__)


class AdoService:
    """Service layer for Azure DevOps operations."""
    
    def __init__(self, client: AdoClient):
        self.client = client
        self.mapper = WorkItemMapper()
    
    async def discover_projects(self, organization: str, pat: str) -> List[ProjectResponse]:
        """Discover all projects in an ADO organization."""
        try:
            projects = await self.client.get_projects(organization, pat)
            
            logger.info(
                f"Discovered {len(projects)} projects in organization {organization}",
                extra={
                    "organization": organization,
                    "project_count": len(projects),
                    "project_names": [p.name for p in projects]
                }
            )
            
            return projects
            
        except Exception as e:
            logger.error(
                f"Failed to discover projects in organization {organization}: {e}",
                extra={"organization": organization, "error": str(e)}
            )
            raise
    
    def build_incremental_wiql(
        self,
        since_date: Optional[datetime] = None,
        work_item_types: List[str] = None
    ) -> str:
        """Build WIQL query for incremental sync."""
        if work_item_types is None:
            work_item_types = ["User Story", "Product Backlog Item"]
        
        # Base query for user stories and PBIs
        wiql_parts = [
            "SELECT [System.Id], [System.Title], [System.State], [System.ChangedDate]",
            "FROM WorkItems",
            f"WHERE [System.WorkItemType] IN ({', '.join(repr(wit) for wit in work_item_types)})"
        ]
        
        # Add date filter if provided
        if since_date:
            date_str = since_date.strftime("%Y-%m-%d")
            wiql_parts.append(f"AND [System.ChangedDate] >= '{date_str}'")
        
        # Order by changed date for incremental processing
        wiql_parts.append("ORDER BY [System.ChangedDate] ASC")
        
        wiql = " ".join(wiql_parts)
        
        logger.debug(
            "Built WIQL query for incremental sync",
            extra={
                "wiql": wiql,
                "since_date": since_date.isoformat() if since_date else None,
                "work_item_types": work_item_types
            }
        )
        
        return wiql
    
    async def get_work_items_since(
        self,
        organization: str,
        project: str,
        pat: str,
        since_date: Optional[datetime] = None,
        batch_size: int = 200
    ) -> List[WorkItemResponse]:
        """Get work items modified since a specific date."""
        try:
            # Build and execute WIQL query
            wiql = self.build_incremental_wiql(since_date)
            wiql_response = await self.client.query_work_items(
                organization, project, wiql, pat
            )
            
            if not wiql_response.workItems:
                logger.info(
                    f"No work items found since {since_date}",
                    extra={
                        "organization": organization,
                        "project": project,
                        "since_date": since_date.isoformat() if since_date else None
                    }
                )
                return []
            
            # Get work items in batches
            work_items = []
            work_item_ids = [wi.id for wi in wiql_response.workItems]
            
            for i in range(0, len(work_item_ids), batch_size):
                batch_ids = work_item_ids[i:i + batch_size]
                batch_items = await self.client.get_work_items_batch(
                    organization, batch_ids, pat
                )
                work_items.extend(batch_items)
                
                logger.debug(
                    f"Retrieved batch {i//batch_size + 1} with {len(batch_items)} items",
                    extra={
                        "organization": organization,
                        "project": project,
                        "batch_number": i//batch_size + 1,
                        "batch_size": len(batch_items)
                    }
                )
            
            logger.info(
                f"Retrieved {len(work_items)} work items since {since_date}",
                extra={
                    "organization": organization,
                    "project": project,
                    "total_items": len(work_items),
                    "since_date": since_date.isoformat() if since_date else None
                }
            )
            
            return work_items
            
        except Exception as e:
            logger.error(
                f"Failed to get work items since {since_date}: {e}",
                extra={
                    "organization": organization,
                    "project": project,
                    "since_date": since_date.isoformat() if since_date else None,
                    "error": str(e)
                }
            )
            raise
    
    async def resolve_feature_for_story(
        self,
        organization: str,
        pat: str,
        story: WorkItemResponse
    ) -> Optional[WorkItemResponse]:
        """Resolve feature for a story using hierarchy relations."""
        try:
            if not story.relations:
                return None
            
            # Find hierarchy-reverse relation (parent)
            feature_id = HierarchyResolutionService.extract_feature_id_from_relations(
                [{"rel": rel.rel, "url": rel.url} for rel in story.relations]
            )
            
            if not feature_id:
                return None
            
            # Get the feature work item
            feature_items = await self.client.get_work_items_batch(
                organization, [int(feature_id)], pat
            )
            
            if feature_items:
                feature = feature_items[0]
                
                # Verify it's actually a feature/epic
                work_item_type = feature.fields.get("System.WorkItemType", "")
                if work_item_type.lower() in ["epic", "feature"]:
                    logger.debug(
                        f"Resolved feature {feature_id} for story {story.id}",
                        extra={
                            "story_id": story.id,
                            "feature_id": feature_id,
                            "feature_title": feature.fields.get("System.Title", "")
                        }
                    )
                    return feature
                else:
                    logger.warning(
                        f"Parent work item {feature_id} is not a feature (type: {work_item_type})",
                        extra={
                            "story_id": story.id,
                            "parent_id": feature_id,
                            "parent_type": work_item_type
                        }
                    )
            
            return None
            
        except Exception as e:
            logger.warning(
                f"Failed to resolve feature for story {story.id}: {e}",
                extra={
                    "story_id": story.id,
                    "error": str(e)
                }
            )
            return None
    
    def extract_work_item_data(self, work_item: WorkItemResponse) -> dict:
        """Extract and normalize work item data."""
        return self.mapper.map_work_item_to_dict(work_item)
    
    def validate_work_item_for_sync(self, work_item: WorkItemResponse) -> bool:
        """Validate if work item should be synchronized."""
        try:
            fields = work_item.fields
            
            # Must have required fields
            # Note: System.Id is not in fields, but work_item.id is available
            required_fields = ["System.Title", "System.WorkItemType", "System.ChangedDate"]
            for field in required_fields:
                if field not in fields or not fields[field]:
                    logger.warning(
                        f"Work item {work_item.id} missing required field {field}",
                        extra={"work_item_id": work_item.id, "missing_field": field}
                    )
                    return False
            
            # Check if work item has an ID (from the main object, not fields)
            if not work_item.id:
                logger.warning(
                    f"Work item missing ID",
                    extra={"work_item": str(work_item)}
                )
                return False
            
            # Must be a supported work item type
            work_item_type = fields.get("System.WorkItemType", "")
            supported_types = ["User Story", "Product Backlog Item", "Bug"]
            if work_item_type not in supported_types:
                logger.debug(
                    f"Work item {work_item.id} has unsupported type {work_item_type}",
                    extra={
                        "work_item_id": work_item.id,
                        "work_item_type": work_item_type,
                        "supported_types": supported_types
                    }
                )
                return False
            
            return True
            
        except Exception as e:
            logger.error(
                f"Error validating work item {work_item.id}: {e}",
                extra={"work_item_id": work_item.id, "error": str(e)}
            )
            return False    

    async def get_changed_work_items(
        self,
        organization: str,
        project: str,
        since: datetime,
        pat: str,
        batch_size: int = 200
    ) -> List[WorkItemResponse]:
        """Get work items that have changed since a specific datetime."""
        try:
            logger.info(
                f"Querying changed work items for project {project} since {since}",
                extra={
                    "organization": organization,
                    "project": project,
                    "since": since.isoformat(),
                    "batch_size": batch_size
                }
            )
            
            # Build WIQL query for changed items
            wiql = self._build_changed_items_wiql(since)
            
            # Execute WIQL query
            wiql_response = await self.client.query_work_items(
                organization, project, wiql, pat
            )
            
            if not wiql_response.workItems:
                logger.info(
                    f"No changed work items found for project {project} since {since}",
                    extra={
                        "organization": organization,
                        "project": project,
                        "since": since.isoformat()
                    }
                )
                return []
            
            # Get work item IDs
            work_item_ids = [item.id for item in wiql_response.workItems]
            
            logger.info(
                f"Found {len(work_item_ids)} changed work items",
                extra={
                    "organization": organization,
                    "project": project,
                    "changed_items_count": len(work_item_ids)
                }
            )
            
            # Fetch full work item details in batches
            all_work_items = []
            for i in range(0, len(work_item_ids), batch_size):
                batch_ids = work_item_ids[i:i + batch_size]
                
                logger.debug(
                    f"Fetching batch {i // batch_size + 1} of {len(work_item_ids) // batch_size + 1}",
                    extra={
                        "batch_size": len(batch_ids),
                        "batch_start": i
                    }
                )
                
                batch_items = await self.client.get_work_items_batch(
                    organization, batch_ids, pat
                )
                
                # Filter and validate work items
                valid_items = []
                for item in batch_items:
                    if self.validate_work_item_for_sync(item):
                        valid_items.append(item)
                    else:
                        logger.debug(
                            f"Skipping invalid work item {item.id}",
                            extra={"work_item_id": item.id}
                        )
                
                all_work_items.extend(valid_items)
            
            logger.info(
                f"Retrieved {len(all_work_items)} valid changed work items",
                extra={
                    "organization": organization,
                    "project": project,
                    "total_found": len(work_item_ids),
                    "valid_items": len(all_work_items)
                }
            )
            
            return all_work_items
            
        except Exception as e:
            logger.error(
                f"Failed to get changed work items for project {project}: {e}",
                extra={
                    "organization": organization,
                    "project": project,
                    "since": since.isoformat(),
                    "error": str(e)
                }
            )
            raise AdoClientError(f"Failed to get changed work items: {e}")
    
    def _build_changed_items_wiql(self, since: datetime) -> str:
        """Build WIQL query for items changed since a specific date."""
        
        # Format date for WIQL (ADO expects specific format)
        since_str = since.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        
        wiql = f"""
        SELECT [System.Id], [System.Title], [System.State], [System.ChangedDate], [System.Rev]
        FROM WorkItems
        WHERE [System.WorkItemType] IN ('User Story', 'Product Backlog Item', 'Bug', 'Task')
        AND [System.ChangedDate] >= '{since_str}'
        ORDER BY [System.ChangedDate] ASC
        """
        
        logger.debug(
            "Built WIQL query for changed items",
            extra={
                "wiql": wiql.strip(),
                "since": since.isoformat()
            }
        )
        
        return wiql.strip()
    
    async def get_work_items_for_project(
        self,
        organization: str,
        project: str,
        pat: str,
        batch_size: int = 200
    ) -> List[WorkItemResponse]:
        """Get all work items for a project (for full sync)."""
        try:
            logger.info(
                f"Getting all work items for project {project}",
                extra={
                    "organization": organization,
                    "project": project,
                    "batch_size": batch_size
                }
            )
            
            # Build WIQL query for all items
            wiql = self._build_all_items_wiql()
            
            # Execute WIQL query
            wiql_response = await self.client.query_work_items(
                organization, project, wiql, pat
            )
            
            if not wiql_response.workItems:
                logger.info(
                    f"No work items found for project {project}",
                    extra={
                        "organization": organization,
                        "project": project
                    }
                )
                return []
            
            # Get work item IDs
            work_item_ids = [item.id for item in wiql_response.workItems]
            
            logger.info(
                f"Found {len(work_item_ids)} work items in project {project}",
                extra={
                    "organization": organization,
                    "project": project,
                    "total_items": len(work_item_ids)
                }
            )
            
            # Fetch full work item details in batches
            all_work_items = []
            for i in range(0, len(work_item_ids), batch_size):
                batch_ids = work_item_ids[i:i + batch_size]
                
                logger.debug(
                    f"Fetching batch {i // batch_size + 1} of {len(work_item_ids) // batch_size + 1}",
                    extra={
                        "batch_size": len(batch_ids),
                        "batch_start": i
                    }
                )
                
                batch_items = await self.client.get_work_items_batch(
                    organization, batch_ids, pat
                )
                
                # Filter and validate work items
                valid_items = []
                for item in batch_items:
                    if self.validate_work_item_for_sync(item):
                        valid_items.append(item)
                
                all_work_items.extend(valid_items)
            
            logger.info(
                f"Retrieved {len(all_work_items)} valid work items for project {project}",
                extra={
                    "organization": organization,
                    "project": project,
                    "total_found": len(work_item_ids),
                    "valid_items": len(all_work_items)
                }
            )
            
            return all_work_items
            
        except Exception as e:
            logger.error(
                f"Failed to get work items for project {project}: {e}",
                extra={
                    "organization": organization,
                    "project": project,
                    "error": str(e)
                }
            )
            raise AdoClientError(f"Failed to get work items for project: {e}")
    
    def _build_all_items_wiql(self) -> str:
        """Build WIQL query for all relevant work items."""
        
        wiql = """
        SELECT [System.Id], [System.Title], [System.State], [System.ChangedDate], [System.Rev]
        FROM WorkItems
        WHERE [System.WorkItemType] IN ('User Story', 'Product Backlog Item', 'Bug', 'Task')
        AND [System.State] <> 'Removed'
        ORDER BY [System.Id] ASC
        """
        
        return wiql.strip()
    
    async def get_work_item_revisions(
        self,
        organization: str,
        work_item_id: int,
        pat: str,
        since: Optional[datetime] = None
    ) -> List[dict]:
        """Get revision history for a work item."""
        try:
            logger.debug(
                f"Getting revisions for work item {work_item_id}",
                extra={
                    "organization": organization,
                    "work_item_id": work_item_id,
                    "since": since.isoformat() if since else None
                }
            )
            
            # This would require additional ADO client method
            # For now, return empty list as revisions are not critical for basic incremental sync
            logger.warning(
                f"Work item revision history not implemented yet for item {work_item_id}"
            )
            
            return []
            
        except Exception as e:
            logger.error(
                f"Failed to get revisions for work item {work_item_id}: {e}",
                extra={
                    "organization": organization,
                    "work_item_id": work_item_id,
                    "error": str(e)
                }
            )
            return []
    
    def validate_work_item_for_incremental_sync(self, work_item: WorkItemResponse) -> bool:
        """Validate if work item should be included in incremental sync."""
        
        # Use existing validation as base
        if not self.validate_work_item_for_sync(work_item):
            return False
        
        # Additional checks for incremental sync
        work_item_type = work_item.fields.get("System.WorkItemType", "")
        state = work_item.fields.get("System.State", "")
        
        # Skip removed items in incremental sync
        if state.lower() == "removed":
            logger.debug(
                f"Skipping removed work item {work_item.id}",
                extra={"work_item_id": work_item.id, "state": state}
            )
            return False
        
        # Only process relevant work item types
        relevant_types = {"User Story", "Product Backlog Item", "Bug", "Task"}
        if work_item_type not in relevant_types:
            logger.debug(
                f"Skipping work item {work_item.id} with type {work_item_type}",
                extra={"work_item_id": work_item.id, "work_item_type": work_item_type}
            )
            return False
        
        return True
    
    def get_incremental_sync_config(self) -> dict:
        """Get configuration for incremental sync."""
        return {
            "supported_work_item_types": ["User Story", "Product Backlog Item", "Bug", "Task"],
            "excluded_states": ["Removed"],
            "batch_size": 200,
            "max_items_per_sync": 1000,
            "required_fields": [
                "System.Id", "System.Title", "System.State", 
                "System.ChangedDate", "System.Rev", "System.WorkItemType",
                "System.Description", "Microsoft.VSTS.Common.AcceptanceCriteria"
            ]
        }