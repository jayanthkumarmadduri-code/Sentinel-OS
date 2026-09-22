from collections.abc import Sequence
from dataclasses import dataclass

from app.ai.base import (
    AIProvider,
    ConversationMessage,
    ProviderConfigurationError,
    ProviderRequestError,
)
from app.ai.providers import MockAIProvider, OpenAIProvider, OllamaProvider
from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AIServiceError(Exception):
    """Base service-level AI error."""


class AIServiceConfigurationError(AIServiceError):
    """Raised when the AI service cannot be initialized from configuration."""


class AIServiceProviderError(AIServiceError):
    """Raised when the provider fails to generate a response."""


@dataclass(frozen=True)
class AIServiceResponse:
    response: str
    provider: str
    model: str


def _build_provider(settings: Settings) -> AIProvider:
    provider_name = settings.AI_PROVIDER.strip().lower()
    if provider_name == "mock":
        return MockAIProvider(model_name=settings.AI_MODEL)
    if provider_name == "ollama":
        return OllamaProvider(
            api_key=settings.AI_API_KEY or "",
            model_name=settings.AI_MODEL,
            reasoning_effort=settings.AI_REASONING_EFFORT,
        )
    if provider_name == "openai":
        if not settings.AI_API_KEY:
            raise ProviderConfigurationError(
                "OpenAI provider requires AI_API_KEY to be set"
            )
        return OpenAIProvider(
            api_key=settings.AI_API_KEY,
            model_name=settings.AI_MODEL,
            reasoning_effort=settings.AI_REASONING_EFFORT,
        )
    raise ProviderConfigurationError(
        f"Unsupported AI provider configured: {settings.AI_PROVIDER}",
    )


class AIService:
    """Coordinates AI requests through the configured provider adapter."""

    def __init__(self, provider: AIProvider) -> None:
        self.provider = provider

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "AIService":
        app_settings = settings or get_settings()
        try:
            provider = _build_provider(app_settings)
        except ProviderConfigurationError as exc:
            raise AIServiceConfigurationError("AI provider configuration is invalid") from exc
        return cls(provider)

    def generate_response(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> AIServiceResponse:
        try:
            response = self.provider.generate_response(
                message=message,
                conversation_history=conversation_history,
            )
        except ProviderRequestError as exc:
            logger.warning("AI provider request failed: %s", self.provider.provider_name)
            raise AIServiceProviderError("AI provider request failed") from exc
        except Exception as exc:
            logger.exception(
                "Unexpected AI provider failure from %s",
                self.provider.provider_name,
            )
            raise AIServiceProviderError("AI provider request failed") from exc

        return AIServiceResponse(
            response=response,
            provider=self.provider.provider_name,
            model=self.provider.model_name,
        )


class UnavailableAIService:
    """Dependency fallback that preserves controlled API errors."""

    def generate_response(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> AIServiceResponse:
        raise AIServiceConfigurationError("AI provider configuration is invalid")


def get_ai_service() -> AIService | UnavailableAIService:
    try:
        return AIService.from_settings()
    except AIServiceConfigurationError:
        return UnavailableAIService()
