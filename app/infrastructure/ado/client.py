"""Azure DevOps HTTP client with authentication and error handling."""

import base64
import logging
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel

from app.domain.exceptions import (
    AdoAuthenticationError,
    AdoClientError,
    AdoRateLimitError,
    AdoTimeoutError,
)
from app.domain.value_objects import EncryptedPAT
from app.settings.config import settings

logger = logging.getLogger(__name__)


class ProjectResponse(BaseModel):
    """Response model for ADO project."""
    id: str
    name: str
    description: Optional[str] = None
    url: Optional[str] = None
    state: Optional[str] = None


class WorkItemReference(BaseModel):
    """Response model for work item reference from WIQL."""
    id: int
    url: str


class WiqlResponse(BaseModel):
    """Response model for WIQL query."""
    queryType: str
    queryResultType: str
    workItems: List[WorkItemReference]


class WorkItemRelation(BaseModel):
    """Response model for work item relation."""
    rel: str
    url: str
    attributes: Optional[Dict[str, Any]] = None


class WorkItemFields(BaseModel):
    """Response model for work item fields."""
    # System fields
    id: int = None
    rev: int = None
    work_item_type: str = None
    title: str = None
    state: str = None
    changed_date: str = None
    created_date: str = None
    
    # Custom fields (using dict to handle dynamic field names)
    description: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    
    class Config:
        extra = "allow"  # Allow additional fields


class WorkItemResponse(BaseModel):
    """Response model for work item."""
    id: int
    rev: int
    fields: Dict[str, Any]
    relations: Optional[List[WorkItemRelation]] = None
    url: Optional[str] = None


class AdoClient:
    """Azure DevOps HTTP client."""
    
    def __init__(self, timeout_seconds: int = None):
        self.timeout_seconds = timeout_seconds or settings.http_timeout_seconds
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout_seconds),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
    
    def _create_auth_header(self, pat: str) -> str:
        """Create Basic authentication header for ADO."""
        # ADO uses empty username with PAT as password
        credentials = f":{pat}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        return f"Basic {encoded_credentials}"
    
    def _mask_sensitive_data(self, data: Any) -> Any:
        """Mask sensitive data in logs."""
        if isinstance(data, str):
            return EncryptedPAT.mask_pat_in_text(data)
        elif isinstance(data, dict):
            return {k: self._mask_sensitive_data(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._mask_sensitive_data(item) for item in data]
        return data
    
    async def _make_request(
        self,
        method: str,
        url: str,
        pat: str,
        **kwargs
    ) -> httpx.Response:
        """Make HTTP request with error handling."""
        if not self._client:
            raise RuntimeError("AdoClient must be used as async context manager")
        
        headers = {
            "Authorization": self._create_auth_header(pat),
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        # Add custom headers if provided
        if "headers" in kwargs:
            headers.update(kwargs.pop("headers"))
        
        try:
            logger.debug(
                f"ADO API request: {method} {url}",
                extra={
                    "method": method,
                    "url": self._mask_sensitive_data(url),
                    "headers": self._mask_sensitive_data(headers)
                }
            )
            
            response = await self._client.request(
                method=method,
                url=url,
                headers=headers,
                **kwargs
            )
            
            logger.debug(
                f"ADO API response: {response.status_code}",
                extra={
                    "status_code": response.status_code,
                    "response_size": len(response.content)
                }
            )
            
            # Handle different error status codes
            if response.status_code == 401:
                raise AdoAuthenticationError(
                    "Authentication failed. Check PAT validity.",
                    status_code=response.status_code,
                    response_body=response.text
                )
            elif response.status_code == 429:
                raise AdoRateLimitError(
                    "Rate limit exceeded. Please retry later.",
                    status_code=response.status_code,
                    response_body=response.text
                )
            elif response.status_code >= 500:
                raise AdoClientError(
                    f"ADO server error: {response.status_code}",
                    status_code=response.status_code,
                    response_body=response.text
                )
            elif response.status_code >= 400:
                raise AdoClientError(
                    f"ADO client error: {response.status_code}",
                    status_code=response.status_code,
                    response_body=response.text
                )
            
            return response
            
        except httpx.TimeoutException as e:
            raise AdoTimeoutError(f"Request timeout: {e}")
        except httpx.RequestError as e:
            raise AdoClientError(f"Request error: {e}")
    
    async def get_projects(self, organization: str, pat: str) -> List[ProjectResponse]:
        """Get all projects from ADO organization."""
        url = f"https://dev.azure.com/{organization}/_apis/projects"
        params = {
            "stateFilter": "all",
            "api-version": "7.1"
        }
        
        response = await self._make_request("GET", url, pat, params=params)
        data = response.json()
        
        projects = []
        for project_data in data.get("value", []):
            projects.append(ProjectResponse(
                id=project_data["id"],
                name=project_data["name"],
                description=project_data.get("description"),
                url=project_data.get("url"),
                state=project_data.get("state")
            ))
        
        logger.info(
            f"Retrieved {len(projects)} projects from organization {organization}",
            extra={"organization": organization, "project_count": len(projects)}
        )
        
        return projects
    
    async def query_work_items(
        self,
        organization: str,
        project: str,
        wiql: str,
        pat: str
    ) -> WiqlResponse:
        """Execute WIQL query to get work item IDs."""
        url = f"https://dev.azure.com/{organization}/{project}/_apis/wit/wiql"
        params = {"api-version": "7.1"}
        
        payload = {"query": wiql}
        
        response = await self._make_request(
            "POST", url, pat, params=params, json=payload
        )
        data = response.json()
        
        work_items = []
        for item in data.get("workItems", []):
            work_items.append(WorkItemReference(
                id=item["id"],
                url=item["url"]
            ))
        
        logger.info(
            f"WIQL query returned {len(work_items)} work items",
            extra={
                "organization": organization,
                "project": project,
                "work_item_count": len(work_items)
            }
        )
        
        return WiqlResponse(
            queryType=data.get("queryType", ""),
            queryResultType=data.get("queryResultType", ""),
            workItems=work_items
        )
    
    async def get_work_items_batch(
        self,
        organization: str,
        ids: List[int],
        pat: str
    ) -> List[WorkItemResponse]:
        """Get work items by IDs in batch."""
        if not ids:
            return []
        
        url = f"https://dev.azure.com/{organization}/_apis/wit/workitems"
        params = {
            "ids": ",".join(map(str, ids)),
            "$expand": "Relations",
            "api-version": "7.1"
        }
        
        response = await self._make_request("GET", url, pat, params=params)
        data = response.json()
        
        work_items = []
        for item_data in data.get("value", []):
            relations = []
            if "relations" in item_data:
                for rel in item_data["relations"]:
                    relations.append(WorkItemRelation(
                        rel=rel["rel"],
                        url=rel["url"],
                        attributes=rel.get("attributes")
                    ))
            
            work_items.append(WorkItemResponse(
                id=item_data["id"],
                rev=item_data["rev"],
                fields=item_data.get("fields", {}),
                relations=relations if relations else None,
                url=item_data.get("url")
            ))
        
        logger.info(
            f"Retrieved {len(work_items)} work items in batch",
            extra={
                "organization": organization,
                "requested_count": len(ids),
                "retrieved_count": len(work_items)
            }
        )
        
        return work_items