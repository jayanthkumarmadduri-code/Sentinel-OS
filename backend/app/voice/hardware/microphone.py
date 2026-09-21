import io
import wave

from app.voice.hardware.base import MicrophoneError, MicrophoneConfigurationError


class MockMicrophone:
    """Mock microphone for testing and hardware-disabled mode."""
    
    provider_name = "mock"
    
    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        max_duration_seconds: float = 30.0,
    ) -> None:
        if sample_rate <= 0:
            raise MicrophoneConfigurationError("Sample rate must be positive")
        if channels <= 0:
            raise MicrophoneConfigurationError("Channel count must be positive")
        if max_duration_seconds <= 0:
            raise MicrophoneConfigurationError("Maximum duration must be positive")
        self.sample_rate = sample_rate
        self.channels = channels
        self.max_duration_seconds = max_duration_seconds
        self._active = False
    
    def start(self) -> None:
        """Start microphone capture (mock)."""
        if self._active:
            raise MicrophoneError("Microphone is already active")
        self._active = True
    
    def stop(self) -> None:
        """Stop microphone capture (mock)."""
        if not self._active:
            raise MicrophoneError("Microphone is not active")
        self._active = False
    
    def capture_segment(self, duration_seconds: float) -> bytes:
        """Capture a bounded audio segment (mock)."""
        if not self._active:
            raise MicrophoneError("Microphone is not active")
        
        if duration_seconds <= 0:
            raise ValueError("Duration must be positive")
        
        if duration_seconds > self.max_duration_seconds:
            raise ValueError(f"Duration exceeds maximum of {self.max_duration_seconds} seconds")
        
        # Return mock audio data (silence)
        # In real implementation, this would capture actual audio
        samples = int(self.sample_rate * duration_seconds * self.channels * 2)  # 16-bit samples
        return b"\x00" * samples
    
    def is_active(self) -> bool:
        """Check if microphone is currently capturing."""
        return self._active


class SoundDeviceMicrophone:
    """Bounded default-device microphone capture using optional ``sounddevice``.

    Audio is returned as an in-memory 16-bit PCM WAV file so it can be passed
    directly to the existing STT providers. Importing this class never opens a
    device; access starts only after :meth:`start`.
    """

    provider_name = "sounddevice"

    def __init__(self, sample_rate: int = 16000, channels: int = 1,
                 max_duration_seconds: float = 30.0) -> None:
        if sample_rate <= 0:
            raise MicrophoneConfigurationError("Sample rate must be positive")
        if channels <= 0:
            raise MicrophoneConfigurationError("Channel count must be positive")
        if max_duration_seconds <= 0:
            raise MicrophoneConfigurationError("Maximum duration must be positive")
        self.sample_rate = sample_rate
        self.channels = channels
        self.max_duration_seconds = max_duration_seconds
        self._active = False

    def start(self) -> None:
        if self._active:
            raise MicrophoneError("Microphone is already active")
        try:
            import sounddevice as sd
            sd.check_input_settings(samplerate=self.sample_rate, channels=self.channels,
                                    dtype="int16")
        except ImportError as exc:
            raise MicrophoneError("Microphone support requires the sounddevice package") from exc
        except Exception as exc:
            raise MicrophoneError("Default microphone is unavailable") from exc
        self._active = True

    def stop(self) -> None:
        self._active = False

    def capture_segment(self, duration_seconds: float) -> bytes:
        if not self._active:
            raise MicrophoneError("Microphone is not active")
        if duration_seconds <= 0:
            raise ValueError("Duration must be positive")
        if duration_seconds > self.max_duration_seconds:
            raise ValueError(f"Duration exceeds maximum of {self.max_duration_seconds} seconds")
        frame_count = int(self.sample_rate * duration_seconds)
        try:
            import sounddevice as sd
            recording = sd.rec(frame_count, samplerate=self.sample_rate, channels=self.channels,
                               dtype="int16", blocking=True)
        except Exception as exc:
            raise MicrophoneError("Microphone capture failed") from exc
        with io.BytesIO() as buffer:
            with wave.open(buffer, "wb") as wav_file:
                wav_file.setnchannels(self.channels)
                wav_file.setsampwidth(2)
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(recording.tobytes())
            return buffer.getvalue()
