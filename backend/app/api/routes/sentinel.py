from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.ai.service import (
    AIService,
    AIServiceConfigurationError,
    AIServiceProviderError,
    get_ai_service,
)
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database import get_db
from app.models.user import User
from app.orchestrator import OrchestrationRequest, SentinelOrchestrator
from app.schemas.sentinel import SentinelChatRequest, SentinelChatResponse
from app.tools import get_default_tool_registry

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/sentinel", tags=["Sentinel"])


def get_memory_service(db: Session = Depends(get_db)):
    """Dependency to get MemoryService instance if enabled."""
    if not settings.MEMORY_ENABLED:
        return None

    from app.memory import MemoryService
    from app.memory.security import MemorySecurityValidator
    from app.memory.short_term import InMemoryShortTermMemory

    try:
        validator = MemorySecurityValidator(
            max_content_length=settings.MEMORY_MAX_CONTENT_LENGTH,
            max_memories_per_user=settings.MEMORY_MAX_PER_USER,
            max_recall_limit=settings.MEMORY_RECALL_LIMIT,
        )

        short_term_memory = InMemoryShortTermMemory(
            max_history=settings.MEMORY_SHORT_TERM_LIMIT
        )

        return MemoryService(db, security_validator=validator, short_term_memory=short_term_memory)
    except Exception as exc:
        # If memory service fails to initialize, return None to disable memory
        logger.warning("Failed to initialize memory service, running without memory: %s", exc)
        return None


@router.post("/chat", response_model=SentinelChatResponse)
def sentinel_chat(
    payload: SentinelChatRequest,
    current_user: User = Depends(get_current_user),
    ai_service: AIService = Depends(get_ai_service),
    memory_service = Depends(get_memory_service),
) -> SentinelChatResponse:
    """Process a user request through the Sentinel Orchestrator."""
    logger.debug("Processing sentinel chat request for user: %s", current_user.username)

    try:
        # Create orchestrator with injected AIService and tool registry
        # Model selection disabled by default for this phase
        tool_registry = get_default_tool_registry()
        orchestrator = SentinelOrchestrator(
            ai_service=ai_service,
            tool_registry=tool_registry,
            use_model_selection=False,
            memory_service=memory_service,
            user_id=current_user.id if memory_service else None,
        )

        # Create orchestration request
        request = OrchestrationRequest(message=payload.message)

        # Process through orchestrator
        result = orchestrator.process_request(request)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except AIServiceConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider is not configured",
        ) from exc
    except AIServiceProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI provider request failed",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected orchestrator failure")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Orchestrator is currently unavailable",
        ) from exc

    return SentinelChatResponse(
        response=result.response,
        intent=result.intent.value,
        requires_tool=result.requires_tool,
        tool_name=result.tool_name,
        status=result.status,
    )
