from collections.abc import Sequence

from openai import OpenAI, OpenAIError

from app.ai.base import (
    ConversationMessage,
    ProviderConfigurationError,
    ProviderRequestError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class OpenAIProvider:
    """OpenAI provider using the official OpenAI Python SDK."""

    provider_name = "openai"

    def __init__(self, api_key: str, model_name: str, reasoning_effort: str | None = None) -> None:
        if not api_key or not api_key.strip():
            raise ProviderConfigurationError("OpenAI API key is required")
        if not model_name or not model_name.strip():
            raise ProviderConfigurationError("OpenAI model name is required")
        
        if reasoning_effort:
            valid_efforts = ["low", "medium", "high", "xhigh", "max"]
            if reasoning_effort.lower() not in valid_efforts:
                raise ProviderConfigurationError(
                    f"Invalid reasoning_effort: {reasoning_effort}. "
                    f"Valid values: {', '.join(valid_efforts)}"
                )

        self.model_name = model_name
        self.reasoning_effort = reasoning_effort.lower() if reasoning_effort else None
        self._client = OpenAI(api_key=api_key.strip())

    def generate_response(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> str:
        """Generate a response using OpenAI's Responses API."""
        try:
            messages = self._build_messages(message, conversation_history)
            
            kwargs = {
                "model": self.model_name,
                "messages": messages,
            }
            
            if self.reasoning_effort:
                kwargs["reasoning_effort"] = self.reasoning_effort
            
            response = self._client.chat.completions.create(**kwargs)
            
            if not response.choices or not response.choices[0].message.content:
                raise ProviderRequestError("OpenAI returned empty response")
                
            return response.choices[0].message.content
            
        except ProviderRequestError:
            raise
        except OpenAIError as exc:
            logger.warning("OpenAI API request failed: %s", type(exc).__name__)
            raise ProviderRequestError("OpenAI API request failed") from exc
        except Exception as exc:
            logger.exception("Unexpected OpenAI provider failure")
            raise ProviderRequestError("OpenAI provider request failed") from exc

    def _build_messages(
        self,
        message: str,
        conversation_history: Sequence[ConversationMessage] | None = None,
    ) -> list[dict]:
        """Build OpenAI message format from conversation history."""
        messages = []
        
        if conversation_history:
            for item in conversation_history:
                messages.append({
                    "role": item["role"],
                    "content": item["content"],
                })
        
        messages.append({
            "role": "user",
            "content": message,
        })
        
        return messages
