"""Small, deterministic output processing for generated speech."""

import audioop
import io
import wave


class VoicePresenceProcessor:
    """Apply restrained gain and padding only when the format is safe to edit."""

    def __init__(self, output_gain: float = 1.0, pre_silence_ms: int = 100,
                 post_silence_ms: int = 100, max_output_level: float = 0.9) -> None:
        if output_gain < 0 or output_gain > 2:
            raise ValueError("Output gain must be between 0 and 2")
        if pre_silence_ms < 0 or post_silence_ms < 0:
            raise ValueError("Silence padding cannot be negative")
        if not 0 < max_output_level <= 1:
            raise ValueError("Maximum output level must be between 0 and 1")
        self.output_gain = output_gain
        self.pre_silence_ms = pre_silence_ms
        self.post_silence_ms = post_silence_ms
        self.max_output_level = max_output_level

    def process(self, audio_data: bytes, sample_rate: int = 24000,
                mime_type: str | None = None) -> bytes:
        if not audio_data:
            raise ValueError("Audio data cannot be empty")
        if mime_type and mime_type.lower() not in {"audio/wav", "audio/x-wav"}:
            return audio_data
        try:
            with wave.open(io.BytesIO(audio_data), "rb") as source:
                params = source.getparams()
                if params.sampwidth not in (1, 2, 3, 4):
                    return audio_data
                frames = source.readframes(params.nframes)
        except (wave.Error, EOFError):
            return audio_data
        frames = self.normalize_level(frames, sample_width=params.sampwidth)
        def padding(milliseconds: int) -> bytes:
            return b"\x00" * (int(params.framerate * milliseconds / 1000) * params.nchannels * params.sampwidth)
        with io.BytesIO() as output:
            with wave.open(output, "wb") as target:
                target.setparams(params)
                target.writeframes(padding(self.pre_silence_ms) + frames + padding(self.post_silence_ms))
            return output.getvalue()

    def normalize_level(self, audio_data: bytes, sample_rate: int = 24000,
                        sample_width: int | None = None) -> bytes:
        if not audio_data:
            raise ValueError("Audio data cannot be empty")
        if sample_width is None:
            return audio_data
        peak = audioop.max(audio_data, sample_width)
        if peak == 0 or self.output_gain == 1:
            return audio_data
        maximum = (1 << (sample_width * 8 - 1)) - 1
        return audioop.mul(audio_data, sample_width, min(self.output_gain, (maximum * self.max_output_level) / peak))
