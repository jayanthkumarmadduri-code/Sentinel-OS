from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.user import User
from app.voice.hardware.base import Microphone, Speaker
from app.voice.hardware.microphone import MockMicrophone, SoundDeviceMicrophone
from app.voice.hardware.speaker import MockSpeaker, SoundDeviceSpeaker
from app.voice.session import VoiceSession, SessionState
from app.voice.presence.processor import VoicePresenceProcessor
from app.voice.service import VoiceService, get_voice_service
from app.api.routes.voice import get_orchestrator

logger = get_logger(__name__)

router = APIRouter(prefix="/voice/session", tags=["voice-session"])
_sessions: dict[int, VoiceSession] = {}


def get_microphone() -> Microphone:
    """Get microphone instance based on configuration."""
    settings = get_settings()
    
    if not settings.VOICE_HARDWARE_ENABLED:
        # Return mock microphone for testing/hardware-disabled mode
        return MockMicrophone(
            sample_rate=settings.VOICE_INPUT_SAMPLE_RATE,
            channels=settings.VOICE_INPUT_CHANNELS,
            max_duration_seconds=settings.VOICE_MAX_RECORD_SECONDS,
        )
    
    return SoundDeviceMicrophone(
        sample_rate=settings.VOICE_INPUT_SAMPLE_RATE,
        channels=settings.VOICE_INPUT_CHANNELS,
        max_duration_seconds=settings.VOICE_MAX_RECORD_SECONDS,
    )


def get_speaker() -> Speaker:
    """Get speaker instance based on configuration."""
    settings = get_settings()
    
    if not settings.VOICE_HARDWARE_ENABLED:
        # Return mock speaker for testing/hardware-disabled mode
        return MockSpeaker()
    
    return SoundDeviceSpeaker()


@router.post("/start", status_code=status.HTTP_200_OK)
async def start_voice_session(
    current_user: User = Depends(get_current_user),
    microphone: Microphone = Depends(get_microphone),
    speaker: Speaker = Depends(get_speaker),
    voice_service: VoiceService = Depends(get_voice_service),
    orchestrator = Depends(get_orchestrator),
) -> dict:
    """Start a voice session."""
    try:
        existing = _sessions.get(current_user.id)
        if existing and existing.state != SessionState.IDLE:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Voice session is already active")
        settings = get_settings()
        session = VoiceSession(
            microphone=microphone,
            speaker=speaker,
            voice_service=voice_service,
            orchestrator=orchestrator,
            presence_processor=VoicePresenceProcessor(settings.VOICE_OUTPUT_GAIN, settings.VOICE_PRE_SILENCE_MS, settings.VOICE_POST_SILENCE_MS),
            max_record_seconds=settings.VOICE_MAX_RECORD_SECONDS,
            silence_threshold=settings.VOICE_SILENCE_THRESHOLD,
            silence_duration=settings.VOICE_SILENCE_DURATION,
        )
        session.start()
        _sessions[current_user.id] = session
        
        return {
            "state": session.state.value,
            "message": "Voice session started",
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to start voice session")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start voice session",
        )


@router.post("/stop", status_code=status.HTTP_200_OK)
async def stop_voice_session(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Stop the current voice session."""
    session = _sessions.pop(current_user.id, None)
    if session:
        session.stop()
    return {
        "state": SessionState.IDLE.value,
        "message": "Voice session stopped",
    }


@router.get("/state", status_code=status.HTTP_200_OK)
async def get_session_state(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Get current voice session state."""
    session = _sessions.get(current_user.id)
    return {
        "state": session.state.value if session else SessionState.IDLE.value,
        "hardware_enabled": get_settings().VOICE_HARDWARE_ENABLED,
    }
