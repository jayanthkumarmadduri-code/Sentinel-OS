import io
from types import SimpleNamespace
import wave

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.orchestrator.models import OrchestrationResult, TaskIntent
from app.voice.hardware.base import MicrophoneError, SpeakerError
from app.voice.hardware.microphone import MockMicrophone
from app.voice.hardware.speaker import MockSpeaker
from app.voice.presence.processor import VoicePresenceProcessor
from app.voice.session import SessionState, VoiceSession


def wav_bytes(samples=b"\x00\x40" * 16000, rate=16000):
    output = io.BytesIO()
    with wave.open(output, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(rate)
        stream.writeframes(samples)
    return output.getvalue()


class AudioMicrophone(MockMicrophone):
    def __init__(self, audio_data=None, **kwargs):
        super().__init__(**kwargs)
        self.audio_data = audio_data or wav_bytes()

    def capture_segment(self, duration_seconds):
        super().capture_segment(duration_seconds)
        return self.audio_data


class RecordingSpeaker(MockSpeaker):
    def __init__(self, fail=False):
        super().__init__()
        self.played = []
        self.fail = fail

    def play(self, audio_data, mime_type=None):
        if self.fail:
            raise SpeakerError("playback failed")
        self.played.append((audio_data, mime_type))
        super().play(audio_data, mime_type)


def services(stt_error=None, tts_error=None, orchestration_error=None):
    class Voice:
        def transcribe(self, audio):
            if stt_error:
                raise stt_error
            return SimpleNamespace(data={"text": "hello Sentinel"}, provider="fake", model="stt")
        def synthesize(self, text):
            if tts_error:
                raise tts_error
            return SimpleNamespace(data={"audio_data": wav_bytes(), "mime_type": "audio/wav"}, provider="fake", model="tts")
    class Orchestrator:
        def process_request(self, request):
            if orchestration_error:
                raise orchestration_error
            return OrchestrationResult("Acknowledged.", TaskIntent.CONVERSATION, False)
    return Voice(), Orchestrator()


class TestHardwareAbstractions:
    def test_mock_microphone_has_bounded_capture(self):
        microphone = MockMicrophone(max_duration_seconds=1)
        microphone.start()
        assert len(microphone.capture_segment(1)) == 32000
        with pytest.raises(ValueError, match="exceeds maximum"):
            microphone.capture_segment(1.01)
        microphone.stop()

    def test_microphone_errors_are_explicit(self):
        microphone = MockMicrophone()
        with pytest.raises(MicrophoneError, match="not active"):
            microphone.capture_segment(1)
        microphone.start()
        with pytest.raises(MicrophoneError, match="already active"):
            microphone.start()

    def test_mock_speaker_and_errors(self):
        speaker = MockSpeaker()
        speaker.play(b"audio", "audio/wav")
        with pytest.raises(ValueError, match="cannot be empty"):
            speaker.play(b"")
        with pytest.raises(SpeakerError, match="not playing"):
            speaker.stop()


class TestVoiceSession:
    def session(self, microphone=None, speaker=None, **errors):
        voice, orchestrator = services(**errors)
        return VoiceSession(microphone or AudioMicrophone(), speaker or RecordingSpeaker(), voice, orchestrator,
                            max_record_seconds=2, silence_threshold=.01, silence_duration=.1)

    def test_start_stop_lifecycle(self):
        session = self.session()
        session.start()
        assert session.state is SessionState.LISTENING
        session.stop()
        assert session.state is SessionState.IDLE
        assert not session.microphone.is_active()

    def test_complete_one_shot_pipeline_and_states(self):
        speaker = RecordingSpeaker()
        session = self.session(speaker=speaker)
        session.start()
        result = session.capture_and_process(1)
        assert result["response"] == "Acknowledged."
        assert session.state is SessionState.IDLE
        assert speaker.played
        assert session.state_history == [SessionState.IDLE, SessionState.LISTENING, SessionState.CAPTURING,
                                         SessionState.TRANSCRIBING, SessionState.THINKING, SessionState.SYNTHESIZING,
                                         SessionState.PLAYING, SessionState.IDLE]

    def test_silence_is_not_sent_to_stt(self):
        microphone = AudioMicrophone(audio_data=wav_bytes(b"\x00\x00" * 16000))
        session = self.session(microphone=microphone)
        session.start()
        assert session.capture_and_process(1) == {"state": "idle", "silence_detected": True}
        assert session.state is SessionState.IDLE

    @pytest.mark.parametrize("failure", ["stt", "orchestrator", "tts", "speaker"])
    def test_failures_clean_up(self, failure):
        error_name = "orchestration_error" if failure == "orchestrator" else f"{failure}_error"
        kwargs = {error_name: RuntimeError(failure)} if failure != "speaker" else {}
        speaker = RecordingSpeaker(fail=failure == "speaker")
        session = self.session(speaker=speaker, **kwargs)
        session.start()
        with pytest.raises(Exception):
            session.capture_and_process(1)
        assert session.state is SessionState.IDLE
        assert not session.microphone.is_active()

    def test_prevents_infinite_listening_and_unbounded_recording(self):
        session = self.session()
        session.start()
        with pytest.raises(ValueError, match="between"):
            session.capture_and_process(3)
        assert session.state is SessionState.LISTENING
        session.stop()


class TestPresence:
    def test_wav_processing_adds_configured_padding(self):
        original = wav_bytes(b"\x20\x00" * 100)
        processed = VoicePresenceProcessor(output_gain=1, pre_silence_ms=100, post_silence_ms=100).process(original, mime_type="audio/wav")
        with wave.open(io.BytesIO(processed), "rb") as stream:
            assert stream.getnframes() == 100 + 3200

    def test_compressed_or_unknown_bytes_are_passed_through(self):
        assert VoicePresenceProcessor().process(b"mp3", mime_type="audio/mpeg") == b"mp3"

    def test_invalid_presence_settings_fail(self):
        with pytest.raises(ValueError):
            VoicePresenceProcessor(output_gain=3)


class TestConfigurationAndApi:
    @pytest.mark.parametrize("field,value", [("VOICE_INPUT_SAMPLE_RATE", 0), ("VOICE_INPUT_CHANNELS", 0),
                                                ("VOICE_MAX_RECORD_SECONDS", 0), ("VOICE_OUTPUT_GAIN", 3)])
    def test_invalid_hardware_config_is_rejected(self, field, value):
        with pytest.raises(ValidationError):
            Settings(**{field: value})

    def test_hardware_disabled_uses_fakes(self, monkeypatch):
        from app.api.routes import voice_session
        monkeypatch.setattr(voice_session, "get_settings", lambda: Settings(VOICE_HARDWARE_ENABLED=False))
        assert isinstance(voice_session.get_microphone(), MockMicrophone)
        assert isinstance(voice_session.get_speaker(), MockSpeaker)

    def test_session_api_requires_auth(self, client):
        assert client.post("/api/v1/voice/session/start").status_code == 401
        assert client.post("/api/v1/voice/session/stop").status_code == 401
        assert client.get("/api/v1/voice/session/state").status_code == 401

    def test_session_api_has_explicit_persistent_lifecycle(self, client, auth_token):
        headers = {"Authorization": f"Bearer {auth_token}"}
        assert client.post("/api/v1/voice/session/start", headers=headers).json()["state"] == "listening"
        assert client.get("/api/v1/voice/session/state", headers=headers).json()["state"] == "listening"
        assert client.post("/api/v1/voice/session/stop", headers=headers).json()["state"] == "idle"
