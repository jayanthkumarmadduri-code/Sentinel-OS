from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class AudioInput:
    """Clean representation for audio input."""
    audio_data: bytes
    mime_type: str
    size: int | None = None
    filename: str | None = None

    def validate(
        self,
        max_audio_size: int = 10 * 1024 * 1024,  # 10MB default
    ) -> Self:
        """Validate the audio input."""
        if not self.audio_data:
            raise ValueError("Audio data cannot be empty")

        if not self.mime_type:
            raise ValueError("MIME type is required")

        supported_mime_types = {
            "audio/wav",
            "audio/mpeg",
            "audio/mp3",
            "audio/webm",
            "audio/ogg",
        }

        if self.mime_type.lower() not in supported_mime_types:
            raise ValueError(f"Unsupported MIME type: {self.mime_type}")

        # Validate audio size
        if len(self.audio_data) > max_audio_size:
            raise ValueError(
                f"Audio size exceeds maximum allowed size of {max_audio_size} bytes"
            )

        return self


@dataclass(frozen=True)
class Transcript:
    """Structured transcript result."""
    text: str
    confidence: float | None = None
    metadata: dict | None = None

    def to_dict(self) -> dict:
        """Convert transcript to dictionary."""
        return {
            "text": self.text,
            "confidence": self.confidence,
            "metadata": self.metadata or {},
        }


@dataclass(frozen=True)
class AudioOutput:
    """Structured audio output result."""
    audio_data: bytes | None
    mime_type: str
    metadata: dict | None = None

    def to_dict(self) -> dict:
        """Convert audio output to dictionary."""
        return {
            "audio_data": self.audio_data,
            "mime_type": self.mime_type,
            "metadata": self.metadata or {},
        }