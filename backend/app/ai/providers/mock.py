from collections.abc import Sequence

from app.ai.base import ConversationMessage


class MockAIProvider:
    """Local-safe provider used when no external LLM is configured."""

    provider_name = "mock"

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self.reasoning_effort = None

    def generate_response(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> str:
        history_count = len(conversation_history or [])
        return (
            "SentinelOS mock provider is active. "
            f"Received message: {message} "
            f"(history entries: {history_count})."
        )
