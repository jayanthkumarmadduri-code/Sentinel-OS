"""Memory data models and types."""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class MemoryType(str, Enum):
    """Controlled memory types - no arbitrary types allowed."""
    PREFERENCE = "preference"
    FACT = "fact"
    CONTEXT = "context"

    @classmethod
    def is_valid(cls, value: str) -> bool:
        """Check if a string is a valid memory type."""
        try:
            cls(value)
            return True
        except ValueError:
            return False


@dataclass
class MemoryRecord:
    """In-memory representation of a memory record."""
    id: int
    user_id: int
    memory_type: MemoryType
    content: str
    created_at: datetime
    updated_at: datetime
    is_active: bool = True

    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "memory_type": self.memory_type.value,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "is_active": self.is_active,
        }


@dataclass
class ConversationMessage:
    """Short-term conversation message."""
    role: str
    content: str
    timestamp: datetime

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
        }
