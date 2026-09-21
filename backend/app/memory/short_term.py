"""Short-term conversation memory implementation."""

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from app.memory.base import ShortTermMemory


class InMemoryShortTermMemory(ShortTermMemory):
    """In-memory implementation of short-term conversation history with bounded storage."""

    def __init__(self, max_history: int = 20):
        self.max_history = max_history
        # Store history per user: {user_id: [messages]}
        self._history: dict[int, list[dict]] = defaultdict(list)

    def add_message(self, user_id: int, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        self._history[user_id].append(message)

        # Enforce bounded history - remove oldest if exceeded
        if len(self._history[user_id]) > self.max_history:
            self._history[user_id] = self._history[user_id][-self.max_history :]

    def get_history(self, user_id: int, limit: int) -> list[dict]:
        """Get recent conversation history for a user."""
        user_history = self._history.get(user_id, [])
        # Return the most recent messages up to the limit
        return user_history[-limit:] if user_history else []

    def clear_history(self, user_id: int) -> None:
        """Clear conversation history for a user."""
        self._history[user_id] = []

    def get_current_size(self, user_id: int) -> int:
        """Get current size of history for a user."""
        return len(self._history.get(user_id, []))
