from io import BytesIO

from openai import OpenAI

from app.voice.base import VoiceProviderRequestError


class OpenAISpeechToTextProvider:
    """OpenAI Whisper-based speech-to-text provider."""

    provider_name = "openai"

    def __init__(self, model_name: str, api_key: str) -> None:
        self.model_name = model_name
        self.client = OpenAI(api_key=api_key)

    def transcribe(
        self,
        audio_data: bytes,
    ) -> dict:
        """Transcribe audio using OpenAI Whisper API."""
        if not audio_data:
            raise ValueError("Audio data cannot be empty")

        try:
            # Create file-like object from bytes
            audio_file = BytesIO(audio_data)
            audio_file.name = "audio.wav"

            # Call OpenAI Whisper API
            response = self.client.audio.transcriptions.create(
                model=self.model_name,
                file=audio_file,
            )

            return {
                "text": response.text,
                "confidence": None,  # OpenAI doesn't provide confidence scores
                "metadata": {
                    "provider": "openai",
                    "model": self.model_name,
                    "audio_size_bytes": len(audio_data),
                },
            }

        except Exception as exc:
            raise VoiceProviderRequestError(f"OpenAI Whisper request failed: {str(exc)}") from exc


class OpenAITextToSpeechProvider:
    """OpenAI TTS-based text-to-speech provider."""

    provider_name = "openai"

    def __init__(self, model_name: str, voice: str, api_key: str) -> None:
        self.model_name = model_name
        self.voice = voice
        self.client = OpenAI(api_key=api_key)

    def synthesize(
        self,
        text: str,
    ) -> dict:
        """Synthesize speech using OpenAI TTS API."""
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        try:
            # Call OpenAI TTS API
            response = self.client.audio.speech.create(
                model=self.model_name,
                voice=self.voice,
                input=text,
            )

            # Read audio bytes
            audio_bytes = response.content

            return {
                "audio_data": audio_bytes,
                "mime_type": "audio/mp3",  # OpenAI TTS returns MP3
                "metadata": {
                    "provider": "openai",
                    "model": self.model_name,
                    "voice": self.voice,
                    "text_length": len(text),
                },
            }

        except Exception as exc:
            raise VoiceProviderRequestError(f"OpenAI TTS request failed: {str(exc)}") from exc