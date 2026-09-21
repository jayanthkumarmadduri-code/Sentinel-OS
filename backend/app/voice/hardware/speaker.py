import io

from app.voice.hardware.base import SpeakerError, SpeakerConfigurationError


class MockSpeaker:
    """Mock speaker for testing and hardware-disabled mode."""
    
    provider_name = "mock"
    
    def __init__(self) -> None:
        self._playing = False
    
    def play(self, audio_data: bytes, mime_type: str | None = None) -> None:
        """Play audio data (mock)."""
        if not audio_data:
            raise ValueError("Audio data cannot be empty")
        
        if self._playing:
            raise SpeakerError("Speaker is already playing")
        
        self._playing = True
        # In real implementation, this would play actual audio
        self._playing = False  # Simulate immediate playback completion
    
    def stop(self) -> None:
        """Stop playback (mock)."""
        if not self._playing:
            raise SpeakerError("Speaker is not playing")
        self._playing = False
    
    def is_playing(self) -> bool:
        """Check if speaker is currently playing."""
        return self._playing


class SoundDeviceSpeaker:
    """Default-output speaker backed by optional soundfile and sounddevice."""

    provider_name = "sounddevice"

    def __init__(self) -> None:
        self._playing = False

    def play(self, audio_data: bytes, mime_type: str | None = None) -> None:
        if not audio_data:
            raise ValueError("Audio data cannot be empty")
        if self._playing:
            raise SpeakerError("Speaker is already playing")
        try:
            import sounddevice as sd
            import soundfile as sf
            samples, sample_rate = sf.read(io.BytesIO(audio_data), always_2d=True)
            self._playing = True
            sd.play(samples, sample_rate, blocking=True)
        except ImportError as exc:
            raise SpeakerError("Speaker support requires sounddevice and soundfile packages") from exc
        except Exception as exc:
            raise SpeakerError("Default speaker playback failed") from exc
        finally:
            self._playing = False

    def stop(self) -> None:
        try:
            import sounddevice as sd
            sd.stop()
        except ImportError as exc:
            raise SpeakerError("Speaker support requires the sounddevice package") from exc
        except Exception as exc:
            raise SpeakerError("Default speaker stop failed") from exc
        finally:
            self._playing = False

    def is_playing(self) -> bool:
        return self._playing
