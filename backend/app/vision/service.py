from dataclasses import dataclass

from app.vision.base import (
    VisionProvider,
    VisionProviderConfigurationError,
    VisionProviderRequestError,
    VisualObservation,
)
from app.vision.models import ImageInput
from app.vision.providers import MockVisionProvider
from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class VisionServiceError(Exception):
    """Base service-level vision error."""


class VisionServiceConfigurationError(VisionServiceError):
    """Raised when the vision service cannot be initialized from configuration."""


class VisionServiceProviderError(VisionServiceError):
    """Raised when the provider fails to analyze an image."""


@dataclass(frozen=True)
class VisionServiceResponse:
    observation: dict
    provider: str
    model: str


def _build_provider(settings: Settings) -> VisionProvider:
    provider_name = settings.VISION_PROVIDER.strip().lower()
    if provider_name == "mock":
        return MockVisionProvider(model_name=settings.VISION_MODEL)
    raise VisionProviderConfigurationError(
        f"Unsupported vision provider configured: {settings.VISION_PROVIDER}",
    )


class VisionService:
    """Coordinates vision requests through the configured provider adapter."""

    def __init__(self, provider: VisionProvider) -> None:
        self.provider = provider

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "VisionService":
        app_settings = settings or get_settings()
        try:
            provider = _build_provider(app_settings)
        except VisionProviderConfigurationError as exc:
            raise VisionServiceConfigurationError("Vision provider configuration is invalid") from exc
        return cls(provider)

    def analyze_image(
        self,
        image_input: ImageInput,
        instruction: str | None = None,
    ) -> VisionServiceResponse:
        """Analyze an image and return a structured observation."""
        try:
            # Validate the image input with configured limits
            settings = get_settings()
            image_input.validate(
                max_image_size=settings.VISION_MAX_IMAGE_SIZE,
                max_dimensions=settings.VISION_MAX_DIMENSIONS,
            )

            # Analyze the image
            observation = self.provider.analyze_image(
                image_data=image_input.image_data,
                instruction=instruction,
            )
        except ValueError as exc:
            logger.warning("Image validation failed: %s", str(exc))
            raise VisionServiceProviderError("Image validation failed") from exc
        except VisionProviderRequestError as exc:
            logger.warning("Vision provider request failed: %s", self.provider.provider_name)
            raise VisionServiceProviderError("Vision provider request failed") from exc
        except Exception as exc:
            logger.exception(
                "Unexpected vision provider failure from %s",
                self.provider.provider_name,
            )
            raise VisionServiceProviderError("Vision provider request failed") from exc

        return VisionServiceResponse(
            observation=observation,
            provider=self.provider.provider_name,
            model=self.provider.model_name,
        )


class UnavailableVisionService:
    """Dependency fallback that preserves controlled API errors."""

    def analyze_image(
        self,
        image_input: ImageInput,
        instruction: str | None = None,
    ) -> VisionServiceResponse:
        raise VisionServiceConfigurationError("Vision provider configuration is invalid")


def get_vision_service() -> VisionService | UnavailableVisionService:
    try:
        return VisionService.from_settings()
    except VisionServiceConfigurationError:
        return UnavailableVisionService()