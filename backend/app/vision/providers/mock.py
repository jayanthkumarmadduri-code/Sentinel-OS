from app.vision.base import VisualObservation, VisionProvider


class MockVisionProvider:
    """Local-safe vision provider used when no external vision API is configured."""

    provider_name = "mock"

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name

    def analyze_image(
        self,
        image_data: bytes,
        instruction: str | None = None,
    ) -> VisualObservation:
        """Analyze an image and return a structured mock observation."""
        # Check that we received actual image data
        if not image_data:
            raise ValueError("Image data cannot be empty")

        # Return a safe, deterministic mock observation
        return VisualObservation(
            description="Mock vision analysis: image received and processed",
            elements=[],
            text=[],
            confidence=1.0,
            metadata={
                "provider": "mock",
                "model": self.model_name,
                "image_size_bytes": len(image_data),
                "instruction": instruction or "None",
            },
        )