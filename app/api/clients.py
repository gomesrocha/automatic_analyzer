"""Client management API endpoints."""

import logging
from typing import List


from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.models import (
    ClientCreateRequest,
    ClientResponse,
    ClientUpdateRequest,
    ErrorResponse,
    SyncStatsResponse,
)
from app.application.sync_orchestrator import SyncOrchestrator
from app.domain.entities import Client
from app.domain.exceptions import DomainInvariantError, ValidationError
from app.domain.services import ClientValidationService
from app.domain.value_objects import EncryptedPAT
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.settings.config import settings
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/clients", tags=["clients"])


def get_encryption_key() -> bytes:
    """Get encryption key for PAT encryption."""
    # In production, this should come from a secure key management service
    key = settings.secret_key.encode()
    # Ensure key is 32 bytes for Fernet
    if len(key) < 32:
        key = key.ljust(32, b'0')
    else:
        key = key[:32]
    return Fernet.generate_key() if settings.is_development else key


async def trigger_initial_sync(client_id: int, session: AsyncSession):
    """Background task to trigger initial sync for new client."""
    try:
        repository_factory = RepositoryFactory(session)
        sync_orchestrator = SyncOrchestrator(repository_factory)
        
        logger.info(
            f"Starting initial sync for client {client_id}",
            extra={"client_id": client_id}
        )
        
        stats = await sync_orchestrator.sync_client(client_id)
        
        logger.info(
            f"Initial sync completed for client {client_id}",
            extra={
                "client_id": client_id,
                "stories_processed": stats.stories_processed,
                "success_rate": stats.success_rate
            }
        )
        
    except Exception as e:
        logger.error(
            f"Initial sync failed for client {client_id}: {e}",
            extra={"client_id": client_id, "error": str(e)}
        )


@router.post(
    "/",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        409: {"model": ErrorResponse, "description": "Client already exists"},
    }
)
async def create_client(
    request: ClientCreateRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db_session)
) -> ClientResponse:
    """Create a new client and trigger initial synchronization."""
    try:
        # Validate input
        ClientValidationService.validate_client_name(request.name)
        ClientValidationService.validate_organization_name(request.organization)
        
        repository_factory = RepositoryFactory(session)
        client_repo = repository_factory.client_repository()
        
        # Check if client with same name already exists
        existing_client = await client_repo.get_by_name(request.name)
        if existing_client:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "CLIENT_EXISTS",
                    "message": f"Client with name '{request.name}' already exists",
                    "details": {"existing_client_id": existing_client.id}
                }
            )
        
        # Check if organization already exists
        existing_org = await client_repo.get_by_organization(request.organization)
        if existing_org:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "ORGANIZATION_EXISTS",
                    "message": f"Organization '{request.organization}' already exists",
                    "details": {"existing_client_id": existing_org.id}
                }
            )
        
        # Encrypt PAT
        encryption_key = get_encryption_key()
        encrypted_pat = EncryptedPAT.encrypt(request.pat, encryption_key)
        
        # Create client
        client = Client(
            name=request.name,
            organization=request.organization,
            pat=encrypted_pat.encrypted_value,
            is_active=True
        )
        
        created_client = await client_repo.create(client)
        
        # Trigger initial sync in background
        background_tasks.add_task(trigger_initial_sync, created_client.id, session)
        
        logger.info(
            f"Created client {created_client.name}",
            extra={
                "client_id": created_client.id,
                "client_name": created_client.name,
                "organization": created_client.organization
            }
        )
        
        return ClientResponse.model_validate(created_client)
        
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "VALIDATION_ERROR",
                "message": str(e),
                "details": e.details
            }
        )
    except DomainInvariantError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "DOMAIN_ERROR",
                "message": str(e)
            }
        )


@router.get(
    "/",
    response_model=List[ClientResponse],
    responses={
        200: {"description": "List of clients"}
    }
)
async def list_clients(
    session: AsyncSession = Depends(get_db_session)
) -> List[ClientResponse]:
    """List all clients."""
    repository_factory = RepositoryFactory(session)
    client_repo = repository_factory.client_repository()
    
    clients = await client_repo.list_all()
    
    logger.debug(
        f"Retrieved {len(clients)} clients",
        extra={"client_count": len(clients)}
    )
    
    return [ClientResponse.model_validate(client) for client in clients]


@router.get(
    "/{client_id}",
    response_model=ClientResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Client not found"}
    }
)
async def get_client(
    client_id: int,
    session: AsyncSession = Depends(get_db_session)
) -> ClientResponse:
    """Get a specific client by ID."""
    repository_factory = RepositoryFactory(session)
    client_repo = repository_factory.client_repository()
    
    client = await client_repo.get_by_id(client_id)
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "CLIENT_NOT_FOUND",
                "message": f"Client {client_id} not found"
            }
        )
    
    return ClientResponse.model_validate(client)


@router.put(
    "/{client_id}",
    response_model=ClientResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Client not found"},
        400: {"model": ErrorResponse, "description": "Validation error"}
    }
)
async def update_client(
    client_id: int,
    request: ClientUpdateRequest,
    session: AsyncSession = Depends(get_db_session)
) -> ClientResponse:
    """Update a client."""
    try:
        repository_factory = RepositoryFactory(session)
        client_repo = repository_factory.client_repository()
        
        client = await client_repo.get_by_id(client_id)
        if not client:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "CLIENT_NOT_FOUND",
                    "message": f"Client {client_id} not found"
                }
            )
        
        # Update fields if provided
        if request.name is not None:
            ClientValidationService.validate_client_name(request.name)
            client.name = request.name
        
        if request.organization is not None:
            ClientValidationService.validate_organization_name(request.organization)
            client.organization = request.organization
        
        if request.pat is not None:
            encryption_key = get_encryption_key()
            encrypted_pat = EncryptedPAT.encrypt(request.pat, encryption_key)
            client.pat = encrypted_pat.encrypted_value
        
        if request.is_active is not None:
            client.is_active = request.is_active
        
        updated_client = await client_repo.update(client)
        
        logger.info(
            f"Updated client {updated_client.name}",
            extra={
                "client_id": client_id,
                "client_name": updated_client.name
            }
        )
        
        return ClientResponse.model_validate(updated_client)
        
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "VALIDATION_ERROR",
                "message": str(e),
                "details": e.details
            }
        )
    except DomainInvariantError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "DOMAIN_ERROR",
                "message": str(e)
            }
        )


@router.delete(
    "/{client_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse, "description": "Client not found"}
    }
)
async def delete_client(
    client_id: int,
    session: AsyncSession = Depends(get_db_session)
):
    """Delete a client."""
    repository_factory = RepositoryFactory(session)
    client_repo = repository_factory.client_repository()
    
    client = await client_repo.get_by_id(client_id)
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "CLIENT_NOT_FOUND",
                "message": f"Client {client_id} not found"
            }
        )
    
    success = await client_repo.delete(client_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "DELETE_FAILED",
                "message": "Failed to delete client"
            }
        )
    
    logger.info(
        f"Deleted client {client.name}",
        extra={
            "client_id": client_id,
            "client_name": client.name
        }
    )