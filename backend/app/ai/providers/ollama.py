from collections.abc import Sequence
import requests

from app.ai.base import (
    ConversationMessage,
    ProviderConfigurationError,
    ProviderRequestError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class OllamaProvider:
    """Local LLM provider using the Ollama API."""

    provider_name = "ollama"

    def __init__(self, api_key: str, model_name: str, reasoning_effort: str | None = None) -> None:
        # Ollama typically doesn't require an API key, but we keep the parameter for compatibility
        self.model_name = model_name
        self.reasoning_effort = reasoning_effort.lower() if reasoning_effort else None
        self.base_url = "http://localhost:11434/api/generate"

    def generate_response(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> str:
        """Generate a response using Ollama's local API."""
        try:
            # Build the prompt including history
            full_prompt = ""
            if conversation_history:
                for item in conversation_history:
                    full_prompt += f"{item['role']}: {item['content']}\n"
            full_prompt += f"user: {message}\nassistant: "

            payload = {
                "model": self.model_name,
                "prompt": full_prompt,
                "stream": False,
            }

            response = requests.post(self.base_url, json=payload, timeout=120)
            response.raise_for_status()

            result = response.json()
            content = result.get("response", "")

            if not content:
                raise ProviderRequestError("Ollama returned empty response")

            return content

        except requests.exceptions.RequestException as exc:
            logger.warning("Ollama API request failed: %s", str(exc))
            raise ProviderRequestError("Ollama API request failed") from exc
        except Exception as exc:
            logger.exception("Unexpected Ollama provider failure")
            raise ProviderRequestError("Ollama provider request failed") from exc
