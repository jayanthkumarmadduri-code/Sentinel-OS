from typing import Protocol, TypedDict, runtime_checkable


class VisionProviderConfigurationError(Exception):
    """Raised when the configured vision provider is invalid or incomplete."""


class VisionProviderRequestError(Exception):
    """Raised when the configured vision provider cannot fulfill a request."""


class ImageValidationError(Exception):
    """Raised when an image fails validation."""


@runtime_checkable
class VisionProvider(Protocol):
    provider_name: str
    model_name: str

    def analyze_image(
        self,
        image_data: bytes,
        instruction: str | None = None,
    ) -> "VisualObservation":
        """Analyze an image and return a structured visual observation."""


class VisualObservation(TypedDict):
    """Structured visual observation from vision provider."""
    description: str
    elements: list[dict]
    text: list[str]
    confidence: float | None
    metadata: dict