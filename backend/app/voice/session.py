"""Explicit, one-shot microphone-to-speaker session orchestration."""

from enum import Enum
import audioop
import io
import wave

from app.orchestrator.models import OrchestrationRequest
from app.voice.hardware.base import Microphone, Speaker
from app.voice.models import AudioInput
from app.voice.presence.processor import VoicePresenceProcessor
from app.voice.service import VoiceService


class SessionState(Enum):
    IDLE = "idle"
    LISTENING = "listening"
    CAPTURING = "capturing"
    TRANSCRIBING = "transcribing"
    THINKING = "thinking"
    SYNTHESIZING = "synthesizing"
    PLAYING = "playing"


class VoiceSessionError(Exception):
    """Raised when an explicit voice-session operation cannot complete."""


class VoiceSession:
    """A finite, caller-triggered voice turn; it never listens in a loop."""

    def __init__(self, microphone: Microphone, speaker: Speaker, voice_service: VoiceService,
                 orchestrator, presence_processor: VoicePresenceProcessor | None = None,
                 max_record_seconds: float = 30.0, silence_threshold: float = 0.01,
                 silence_duration: float = 0.5) -> None:
        if max_record_seconds <= 0:
            raise ValueError("Maximum recording duration must be positive")
        if not 0 <= silence_threshold <= 1:
            raise ValueError("Silence threshold must be between 0 and 1")
        if silence_duration < 0:
            raise ValueError("Silence duration cannot be negative")
        self.microphone, self.speaker, self.voice_service = microphone, speaker, voice_service
        self.orchestrator = orchestrator
        self.presence_processor = presence_processor or VoicePresenceProcessor()
        self.max_record_seconds = max_record_seconds
        self.silence_threshold, self.silence_duration = silence_threshold, silence_duration
        self._state = SessionState.IDLE
        self.state_history = [self._state]

    @property
    def state(self) -> SessionState:
        return self._state

    def _set_state(self, state: SessionState) -> None:
        self._state = state
        self.state_history.append(state)

    def start(self) -> None:
        if self._state != SessionState.IDLE:
            raise VoiceSessionError(f"Cannot start session from state: {self._state.value}")
        self._set_state(SessionState.LISTENING)
        try:
            self.microphone.start()
        except Exception:
            self._set_state(SessionState.IDLE)
            raise

    def stop(self) -> None:
        """Best-effort cleanup that is safe to call repeatedly."""
        try:
            if self.microphone.is_active():
                self.microphone.stop()
        finally:
            try:
                if self.speaker.is_playing():
                    self.speaker.stop()
            finally:
                if self._state != SessionState.IDLE:
                    self._set_state(SessionState.IDLE)

    def _is_silent(self, audio_data: bytes) -> bool:
        try:
            with wave.open(io.BytesIO(audio_data), "rb") as wav_file:
                sample_width, channels, rate = wav_file.getsampwidth(), wav_file.getnchannels(), wav_file.getframerate()
                frames = wav_file.readframes(wav_file.getnframes())
        except (wave.Error, EOFError):
            sample_width, channels, rate, frames = 2, getattr(self.microphone, "channels", 1), getattr(self.microphone, "sample_rate", 16000), audio_data
        if not frames:
            return True
        level = audioop.rms(frames, sample_width) / float((1 << (sample_width * 8 - 1)) - 1)
        seconds = len(frames) / max(1, rate * channels * sample_width)
        return level < self.silence_threshold and seconds >= self.silence_duration

    def capture_and_process(self, duration_seconds: float) -> dict:
        if self._state != SessionState.LISTENING:
            raise VoiceSessionError(f"Cannot capture from state: {self._state.value}")
        if duration_seconds <= 0 or duration_seconds > self.max_record_seconds:
            raise ValueError(f"Recording duration must be between 0 and {self.max_record_seconds} seconds")
        try:
            self._set_state(SessionState.CAPTURING)
            audio_data = self.microphone.capture_segment(duration_seconds)
            if self._is_silent(audio_data):
                return {"state": SessionState.IDLE.value, "silence_detected": True}
            self._set_state(SessionState.TRANSCRIBING)
            stt = self.voice_service.transcribe(AudioInput(audio_data=audio_data, mime_type="audio/wav"))
            transcript = stt.data.get("text", "")
            if not transcript:
                raise VoiceSessionError("Transcription produced empty transcript")
            self._set_state(SessionState.THINKING)
            orchestration = self.orchestrator.process_request(OrchestrationRequest(message=transcript))
            self._set_state(SessionState.SYNTHESIZING)
            tts = self.voice_service.synthesize(orchestration.response)
            output, audio_output = tts.data, tts.data.get("audio_data")
            mime_type = output.get("mime_type", "audio/wav")
            if audio_output:
                self._set_state(SessionState.PLAYING)
                self.speaker.play(self.presence_processor.process(audio_output, mime_type=mime_type), mime_type=mime_type)
            return {"transcript": transcript, "response": orchestration.response, "state": SessionState.IDLE.value,
                    "silence_detected": False, "stt_provider": stt.provider, "stt_model": stt.model,
                    "tts_provider": tts.provider, "tts_model": tts.model, "orchestrator_status": orchestration.status}
        finally:
            self.stop()
