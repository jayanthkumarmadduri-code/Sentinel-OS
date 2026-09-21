from typing import Protocol, runtime_checkable


class MicrophoneError(Exception):
    """Raised when microphone operation fails."""
    pass


class MicrophoneConfigurationError(Exception):
    """Raised when microphone configuration is invalid."""
    pass


class SpeakerError(Exception):
    """Raised when speaker operation fails."""
    pass


class SpeakerConfigurationError(Exception):
    """Raised when speaker configuration is invalid."""
    pass


@runtime_checkable
class Microphone(Protocol):
    """Protocol for microphone capture devices."""
    
    def start(self) -> None:
        """Start microphone capture."""
    
    def stop(self) -> None:
        """Stop microphone capture and release resources."""
    
    def capture_segment(self, duration_seconds: float) -> bytes:
        """Capture a bounded audio segment."""
    
    def is_active(self) -> bool:
        """Check if microphone is currently capturing."""


@runtime_checkable
class Speaker(Protocol):
    """Protocol for speaker playback devices."""
    
    def play(self, audio_data: bytes, mime_type: str | None = None) -> None:
        """Play audio data."""
    
    def stop(self) -> None:
        """Stop playback and release resources."""
    
    def is_playing(self) -> bool:
        """Check if speaker is currently playing."""
