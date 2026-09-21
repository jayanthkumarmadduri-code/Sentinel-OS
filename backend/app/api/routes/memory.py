"""Memory API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database import get_db
from app.memory import MemorySecurityError
from app.models.user import User
from app.schemas.memory import MemoryCreateRequest, MemoryListResponse, MemoryResponse, MemoryUpdateRequest

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/memory", tags=["Memory"])


def get_memory_service(db: Session = Depends(get_db)):
    """Dependency to get MemoryService instance."""
    if not settings.MEMORY_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Memory feature is disabled",
        )

    from app.memory import MemoryService
    from app.memory.security import MemorySecurityValidator
    from app.memory.short_term import InMemoryShortTermMemory

    try:
        validator = MemorySecurityValidator(
            max_content_length=settings.MEMORY_MAX_CONTENT_LENGTH,
            max_memories_per_user=settings.MEMORY_MAX_PER_USER,
            max_recall_limit=settings.MEMORY_RECALL_LIMIT,
        )

        short_term_memory = InMemoryShortTermMemory(max_history=settings.MEMORY_SHORT_TERM_LIMIT)

        return MemoryService(db, security_validator=validator, short_term_memory=short_term_memory)
    except Exception as exc:
        logger.error("Failed to initialize memory service: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Memory service is unavailable",
        ) from exc


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreateRequest,
    current_user: User = Depends(get_current_user),
    memory_service = Depends(get_memory_service),
) -> MemoryResponse:
    """Create a new memory for the authenticated user."""
    logger.debug("Creating memory for user: %s", current_user.username)

    try:
        memory = memory_service.remember(
            user_id=current_user.id,
            memory_type=payload.memory_type,
            content=payload.content,
        )
        return MemoryResponse(**memory)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        # Catch MemorySecurityError and other exceptions
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get("", response_model=MemoryListResponse)
def list_memories(
    limit: int = Query(default=10, ge=1, le=100),
    memory_type: str | None = Query(default=None, description="Filter by memory type"),
    current_user: User = Depends(get_current_user),
    memory_service = Depends(get_memory_service),
) -> MemoryListResponse:
    """List memories for the authenticated user."""
    logger.debug("Listing memories for user: %s", current_user.username)

    memories = memory_service.list_memories(
        user_id=current_user.id,
        limit=limit,
        memory_type=memory_type,
    )

    return MemoryListResponse(
        memories=[MemoryResponse(**m) for m in memories],
        count=len(memories),
    )


@router.get("/{memory_id}", response_model=MemoryResponse)
def get_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    memory_service = Depends(get_memory_service),
) -> MemoryResponse:
    """Retrieve a specific memory by ID."""
    logger.debug("Retrieving memory %d for user: %s", memory_id, current_user.username)

    memory = memory_service.get_memory(user_id=current_user.id, memory_id=memory_id)
    if memory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found",
        )

    return MemoryResponse(**memory)


@router.put("/{memory_id}", response_model=MemoryResponse)
def update_memory(
    memory_id: int,
    payload: MemoryUpdateRequest,
    current_user: User = Depends(get_current_user),
    memory_service = Depends(get_memory_service),
) -> MemoryResponse:
    """Update an existing memory."""
    logger.debug("Updating memory %d for user: %s", memory_id, current_user.username)

    # First check if memory exists and belongs to user
    existing = memory_service.get_memory(user_id=current_user.id, memory_id=memory_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found",
        )

    try:
        updated = memory_service.update_memory(
            user_id=current_user.id,
            memory_id=memory_id,
            content=payload.content,
            memory_type=payload.memory_type,
        )
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Memory not found",
            )

        memory = memory_service.get_memory(user_id=current_user.id, memory_id=memory_id)
        if memory is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Memory not found",
            )

        return MemoryResponse(**memory)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        # Catch MemorySecurityError and other exceptions
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    memory_service = Depends(get_memory_service),
) -> None:
    """Delete a memory."""
    logger.debug("Deleting memory %d for user: %s", memory_id, current_user.username)

    deleted = memory_service.forget(user_id=current_user.id, memory_id=memory_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found",
        )
