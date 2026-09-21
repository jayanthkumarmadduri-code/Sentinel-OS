from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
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
from app.orchestrator.service import SentinelOrchestrator
from app.orchestrator.models import OrchestrationRequest
from app.tools import get_default_tool_registry
from app.voice.models import AudioInput
from app.voice.service import VoiceService, VoiceServiceProviderError, get_voice_service

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/voice", tags=["voice"])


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
        logger.warning("Failed to initialize memory service, running without memory: %s", exc)
        return None


def get_orchestrator(
    current_user: User = Depends(get_current_user),
    ai_service: AIService = Depends(get_ai_service),
    memory_service = Depends(get_memory_service),
) -> SentinelOrchestrator:
    """Create orchestrator instance for voice chat."""
    tool_registry = get_default_tool_registry()
    
    orchestrator = SentinelOrchestrator(
        ai_service=ai_service,
        tool_registry=tool_registry,
        use_model_selection=False,
        memory_service=memory_service,
        user_id=current_user.id if memory_service else None,
    )
    
    return orchestrator


@router.post("/transcribe", status_code=status.HTTP_200_OK)
async def transcribe_audio(
    audio: UploadFile = File(..., description="Audio file to transcribe"),
    current_user = Depends(get_current_user),
    voice_service: VoiceService = Depends(get_voice_service),
) -> dict:
    """Transcribe audio and return a structured transcript."""
    try:
        # Read audio data
        audio_data = await audio.read()

        # Get MIME type from uploaded file
        mime_type = audio.content_type or "audio/wav"

        # Create audio input
        audio_input = AudioInput(
            audio_data=audio_data,
            mime_type=mime_type,
            filename=audio.filename,
        )

        # Transcribe audio
        response = voice_service.transcribe(audio_input)

        return {
            "transcript": response.data,
            "provider": response.provider,
            "model": response.model,
        }

    except (ValueError, VoiceServiceProviderError) as exc:
        logger.warning("Audio validation failed: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Audio transcription failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Audio transcription failed",
        )


@router.post("/synthesize", status_code=status.HTTP_200_OK)
async def synthesize_speech(
    text: str = Form(..., description="Text to synthesize into speech"),
    current_user = Depends(get_current_user),
    voice_service: VoiceService = Depends(get_voice_service),
) -> dict:
    """Synthesize speech from text and return structured audio output."""
    try:
        # Synthesize speech
        response = voice_service.synthesize(text)

        return {
            "audio_output": response.data,
            "provider": response.provider,
            "model": response.model,
        }

    except (ValueError, VoiceServiceProviderError) as exc:
        logger.warning("Text validation failed: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Speech synthesis failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Speech synthesis failed",
        )


@router.post("/chat", status_code=status.HTTP_200_OK)
async def voice_chat(
    audio: UploadFile = File(..., description="Audio file to transcribe and process"),
    current_user: User = Depends(get_current_user),
    voice_service: VoiceService = Depends(get_voice_service),
    orchestrator: SentinelOrchestrator = Depends(get_orchestrator),
) -> dict:
    """Combined voice chat endpoint: transcribe → orchestrate → synthesize."""
    try:
        # Step 1: Read and validate audio
        audio_data = await audio.read()
        mime_type = audio.content_type or "audio/wav"
        
        audio_input = AudioInput(
            audio_data=audio_data,
            mime_type=mime_type,
            filename=audio.filename,
        )

        # Step 2: Transcribe audio
        transcribe_response = voice_service.transcribe(audio_input)
        transcript = transcribe_response.data.get("text", "")
        
        if not transcript:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Audio transcription failed or produced empty transcript",
            )

        # Step 3: Process transcript through orchestrator
        orchestration_request = OrchestrationRequest(message=transcript)
        orchestration_result = orchestrator.process_request(orchestration_request)
        
        response_text = orchestration_result.response

        # Step 4: Synthesize response
        synthesize_response = voice_service.synthesize(response_text)

        return {
            "transcript": transcript,
            "response": response_text,
            "audio_output": synthesize_response.data,
            "stt_provider": transcribe_response.provider,
            "stt_model": transcribe_response.model,
            "tts_provider": synthesize_response.provider,
            "tts_model": synthesize_response.model,
            "orchestrator_status": orchestration_result.status,
        }

    except (ValueError, VoiceServiceProviderError) as exc:
        logger.warning("Voice chat failed: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as exc:
        logger.exception("Voice chat failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Voice chat processing failed",
        )