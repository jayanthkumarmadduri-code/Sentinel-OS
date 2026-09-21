from app.voice.base import SpeechToTextProvider, TextToSpeechProvider


class MockSpeechToTextProvider:
    """Local-safe speech-to-text provider used when no external STT API is configured."""

    provider_name = "mock"

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name

    def transcribe(
        self,
        audio_data: bytes,
    ) -> dict:
        """Transcribe audio and return a structured mock transcript."""
        # Check that we received actual audio data
        if not audio_data:
            raise ValueError("Audio data cannot be empty")

        # Return a safe, deterministic mock transcript
        return {
            "text": "Mock voice transcription received.",
            "confidence": 1.0,
            "metadata": {
                "provider": "mock",
                "model": self.model_name,
                "audio_size_bytes": len(audio_data),
            },
        }


class MockTextToSpeechProvider:
    """Local-safe text-to-speech provider used when no external TTS API is configured."""

    provider_name = "mock"

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name

    def synthesize(
        self,
        text: str,
    ) -> dict:
        """Synthesize speech from text and return a structured mock audio output."""
        # Check that we received actual text
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        # Return a safe, deterministic mock audio output
        # In a real implementation, this would contain actual audio bytes
        return {
            "audio_data": None,  # Mock provider does not generate real audio
            "mime_type": "audio/wav",
            "metadata": {
                "provider": "mock",
                "model": self.model_name,
                "text_length": len(text),
                "text_preview": text[:50] + "..." if len(text) > 50 else text,
            },
        }