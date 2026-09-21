"""Voice hardware abstraction layer for microphone and speaker I/O."""

from app.voice.hardware.base import (
    MicrophoneError,
    MicrophoneConfigurationError,
    SpeakerError,
    SpeakerConfigurationError,
    Microphone,
    Speaker,
)
from app.voice.hardware.microphone import MockMicrophone, SoundDeviceMicrophone
from app.voice.hardware.speaker import MockSpeaker, SoundDeviceSpeaker

__all__ = [
    "MicrophoneError",
    "MicrophoneConfigurationError",
    "SpeakerError",
    "SpeakerConfigurationError",
    "Microphone",
    "Speaker",
    "MockMicrophone",
    "SoundDeviceMicrophone",
    "MockSpeaker",
    "SoundDeviceSpeaker",
]
