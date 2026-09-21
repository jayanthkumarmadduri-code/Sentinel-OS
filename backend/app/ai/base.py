from collections.abc import Sequence
from typing import Protocol, TypedDict, runtime_checkable


class ConversationMessage(TypedDict):
    role: str
    content: str


class ProviderConfigurationError(Exception):
    """Raised when the configured AI provider is invalid or incomplete."""


class ProviderRequestError(Exception):
    """Raised when the configured AI provider cannot fulfill a request."""


@runtime_checkable
class AIProvider(Protocol):
    provider_name: str
    model_name: str
    reasoning_effort: str | None

    def generate_response(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> str:
        """Generate a response for the provided user message."""
