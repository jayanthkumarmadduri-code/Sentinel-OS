from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.service import (
    AIService,
    AIServiceConfigurationError,
    AIServiceProviderError,
    get_ai_service,
)
from app.api.deps import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.schemas.ai import AIChatRequest, AIChatResponse

logger = get_logger(__name__)

router = APIRouter(prefix="/ai", tags=["AI"])


@router.post("/chat", response_model=AIChatResponse)
def chat(
    payload: AIChatRequest,
    _: User = Depends(get_current_user),
    ai_service: AIService = Depends(get_ai_service),
) -> AIChatResponse:
    try:
        result = ai_service.generate_response(
            message=payload.message,
            conversation_history=[
                {"role": item.role, "content": item.content}
                for item in (payload.conversation_history or [])
            ],
        )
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
        logger.exception("Unexpected AI service failure")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AI service is currently unavailable",
        ) from exc

    return AIChatResponse(
        response=result.response,
        provider=result.provider,
        model=result.model,
    )
