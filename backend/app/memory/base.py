"""Memory base protocol and interfaces."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class MemoryRepository(Protocol):
    """Protocol for memory repository operations."""

    def create(self, user_id: int, memory_type: str, content: str) -> int:
        """Create a new memory record and return its ID."""
        ...

    def retrieve(self, memory_id: int, user_id: int) -> dict | None:
        """Retrieve a specific memory by ID for a user."""
        ...

    def list_all(self, user_id: int, limit: int = 10, memory_type: str | None = None) -> list[dict]:
        """List all memories for a user with optional type filter."""
        ...

    def update(self, memory_id: int, user_id: int, content: str | None = None, memory_type: str | None = None) -> bool:
        """Update a memory record."""
        ...

    def delete(self, memory_id: int, user_id: int) -> bool:
        """Delete a memory record."""
        ...

    def count_by_user(self, user_id: int) -> int:
        """Count total memories for a user."""
        ...


@runtime_checkable
class ShortTermMemory(Protocol):
    """Protocol for short-term conversation memory."""

    def add_message(self, user_id: int, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        ...

    def get_history(self, user_id: int, limit: int) -> list[dict]:
        """Get recent conversation history for a user."""
        ...

    def clear_history(self, user_id: int) -> None:
        """Clear conversation history for a user."""
        ...
