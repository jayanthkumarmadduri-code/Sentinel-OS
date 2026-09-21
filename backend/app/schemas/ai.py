from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AIConversationMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Conversation history content cannot be empty")
        return cleaned


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1)
    conversation_history: list[AIConversationMessage] | None = None

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")
        return cleaned


class AIChatResponse(BaseModel):
    response: str
    provider: str
    model: str
