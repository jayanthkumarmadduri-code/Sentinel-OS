from dataclasses import dataclass

from app.voice.base import (
    SpeechToTextProvider,
    TextToSpeechProvider,
    VoiceProviderConfigurationError,
    VoiceProviderRequestError,
)
from app.voice.models import AudioInput
from app.voice.providers import (
    MockSpeechToTextProvider,
    MockTextToSpeechProvider,
    OpenAISpeechToTextProvider,
    OpenAITextToSpeechProvider,
)
from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class VoiceServiceError(Exception):
    """Base service-level voice error."""


class VoiceServiceConfigurationError(VoiceServiceError):
    """Raised when the voice service cannot be initialized from configuration."""


class VoiceServiceProviderError(VoiceServiceError):
    """Raised when the provider fails to process voice request."""


@dataclass(frozen=True)
class VoiceServiceResponse:
    """Response from voice service operations."""
    data: dict
    provider: str
    model: str


def _build_stt_provider(settings: Settings) -> SpeechToTextProvider:
    """Build speech-to-text provider from settings."""
    provider_name = settings.VOICE_STT_PROVIDER.strip().lower()
    
    if provider_name == "mock":
        return MockSpeechToTextProvider(model_name=settings.VOICE_STT_MODEL)
    elif provider_name == "openai":
        if not settings.OPENAI_API_KEY:
            raise VoiceProviderConfigurationError(
                "OpenAI API key is required for OpenAI STT provider"
            )
        return OpenAISpeechToTextProvider(
            model_name=settings.VOICE_STT_MODEL,
            api_key=settings.OPENAI_API_KEY,
        )
    else:
        raise VoiceProviderConfigurationError(
            f"Unsupported STT provider configured: {settings.VOICE_STT_PROVIDER}"
        )


def _build_tts_provider(settings: Settings) -> TextToSpeechProvider:
    """Build text-to-speech provider from settings."""
    provider_name = settings.VOICE_TTS_PROVIDER.strip().lower()
    
    if provider_name == "mock":
        return MockTextToSpeechProvider(model_name=settings.VOICE_TTS_MODEL)
    elif provider_name == "openai":
        if not settings.OPENAI_API_KEY:
            raise VoiceProviderConfigurationError(
                "OpenAI API key is required for OpenAI TTS provider"
            )
        return OpenAITextToSpeechProvider(
            model_name=settings.VOICE_TTS_MODEL,
            voice=settings.VOICE_TTS_VOICE,
            api_key=settings.OPENAI_API_KEY,
        )
    else:
        raise VoiceProviderConfigurationError(
            f"Unsupported TTS provider configured: {settings.VOICE_TTS_PROVIDER}"
        )


class VoiceService:
    """Coordinates voice requests through the configured provider adapters."""

    def __init__(
        self,
        stt_provider: SpeechToTextProvider,
        tts_provider: TextToSpeechProvider,
    ) -> None:
        self.stt_provider = stt_provider
        self.tts_provider = tts_provider

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "VoiceService":
        app_settings = settings or get_settings()
        try:
            stt_provider = _build_stt_provider(app_settings)
            tts_provider = _build_tts_provider(app_settings)
        except VoiceProviderConfigurationError as exc:
            raise VoiceServiceConfigurationError("Voice provider configuration is invalid") from exc
        return cls(stt_provider, tts_provider)

    def transcribe(
        self,
        audio_input: AudioInput,
    ) -> VoiceServiceResponse:
        """Transcribe audio and return a structured transcript."""
        try:
            # Validate the audio input with configured limits
            settings = get_settings()
            audio_input.validate(max_audio_size=settings.VOICE_MAX_AUDIO_SIZE)

            # Transcribe the audio
            transcript = self.stt_provider.transcribe(audio_data=audio_input.audio_data)
        except ValueError as exc:
            logger.warning("Audio validation failed: %s", str(exc))
            raise VoiceServiceProviderError("Audio validation failed") from exc
        except VoiceProviderRequestError as exc:
            logger.warning("STT provider request failed: %s", self.stt_provider.provider_name)
            raise VoiceServiceProviderError("Speech-to-text request failed") from exc
        except Exception as exc:
            logger.exception(
                "Unexpected STT provider failure from %s",
                self.stt_provider.provider_name,
            )
            raise VoiceServiceProviderError("Speech-to-text request failed") from exc

        return VoiceServiceResponse(
            data=transcript,
            provider=self.stt_provider.provider_name,
            model=self.stt_provider.model_name,
        )

    def synthesize(
        self,
        text: str,
    ) -> VoiceServiceResponse:
        """Synthesize speech from text and return structured audio output."""
        try:
            # Validate text input
            if not text or not text.strip():
                raise ValueError("Text cannot be empty")

            # Synthesize speech
            audio_output = self.tts_provider.synthesize(text=text)
        except ValueError as exc:
            logger.warning("Text validation failed: %s", str(exc))
            raise VoiceServiceProviderError("Text validation failed") from exc
        except VoiceProviderRequestError as exc:
            logger.warning("TTS provider request failed: %s", self.tts_provider.provider_name)
            raise VoiceServiceProviderError("Text-to-speech request failed") from exc
        except Exception as exc:
            logger.exception(
                "Unexpected TTS provider failure from %s",
                self.tts_provider.provider_name,
            )
            raise VoiceServiceProviderError("Text-to-speech request failed") from exc

        return VoiceServiceResponse(
            data=audio_output,
            provider=self.tts_provider.provider_name,
            model=self.tts_provider.model_name,
        )


class UnavailableVoiceService:
    """Dependency fallback that preserves controlled API errors."""

    def transcribe(self, audio_input: AudioInput) -> VoiceServiceResponse:
        raise VoiceServiceConfigurationError("Voice provider configuration is invalid")

    def synthesize(self, text: str) -> VoiceServiceResponse:
        raise VoiceServiceConfigurationError("Voice provider configuration is invalid")


def get_voice_service() -> VoiceService | UnavailableVoiceService:
    try:
        return VoiceService.from_settings()
    except VoiceServiceConfigurationError:
        return UnavailableVoiceService()