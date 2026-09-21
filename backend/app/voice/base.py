from typing import Protocol, TypedDict, runtime_checkable


class VoiceProviderConfigurationError(Exception):
    """Raised when the configured voice provider is invalid or incomplete."""


class VoiceProviderRequestError(Exception):
    """Raised when the configured voice provider cannot fulfill a request."""


class AudioValidationError(Exception):
    """Raised when audio fails validation."""


@runtime_checkable
class SpeechToTextProvider(Protocol):
    """Protocol for speech-to-text providers."""
    provider_name: str
    model_name: str

    def transcribe(
        self,
        audio_data: bytes,
    ) -> dict:
        """Transcribe audio data and return a structured transcript as dict."""


@runtime_checkable
class TextToSpeechProvider(Protocol):
    """Protocol for text-to-speech providers."""
    provider_name: str
    model_name: str

    def synthesize(
        self,
        text: str,
    ) -> dict:
        """Synthesize speech from text and return structured audio output as dict."""