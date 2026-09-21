"""Memory service for business logic and coordination."""

from sqlalchemy.orm import Session

from app.memory.base import MemoryRepository, ShortTermMemory
from app.memory.models import MemoryType
from app.memory.repository import SQLMemoryRepository
from app.memory.security import MemorySecurityError, MemorySecurityValidator
from app.memory.short_term import InMemoryShortTermMemory


class MemoryService:
    """Service for memory operations with security validation and business logic."""

    def __init__(
        self,
        db: Session,
        security_validator: MemorySecurityValidator | None = None,
        short_term_memory: ShortTermMemory | None = None,
    ):
        self.db = db
        self.repository: MemoryRepository = SQLMemoryRepository(db)
        self.security_validator = security_validator or MemorySecurityValidator()
        self.short_term_memory = short_term_memory or InMemoryShortTermMemory()

    def remember(
        self, user_id: int, memory_type: str, content: str
    ) -> dict:
        """Store a new memory with security validation.

        Args:
            user_id: The authenticated user's ID
            memory_type: Type of memory (preference, fact, context)
            content: Memory content

        Returns:
            The created memory record

        Raises:
            MemorySecurityError: If content violates security policies
            ValueError: If memory type is invalid
        """
        # Validate memory type
        if not MemoryType.is_valid(memory_type):
            raise ValueError(f"Invalid memory type: {memory_type}")

        # Validate content
        self.security_validator.validate_content(content)

        # Check user memory count
        current_count = self.repository.count_by_user(user_id)
        self.security_validator.validate_memory_count(current_count)

        # Create memory
        memory_id = self.repository.create(user_id, memory_type, content)
        return self.repository.retrieve(memory_id, user_id)

    def recall(
        self, user_id: int, limit: int = 10, memory_type: str | None = None
    ) -> list[dict]:
        """Retrieve memories for a user with bounded limits.

        Args:
            user_id: The authenticated user's ID
            limit: Maximum number of memories to retrieve
            memory_type: Optional filter by memory type

        Returns:
            List of memory records
        """
        # Clamp limit to maximum allowed
        safe_limit = self.security_validator.validate_recall_limit(limit)
        return self.repository.list_all(user_id, limit=safe_limit, memory_type=memory_type)

    def get_memory(self, user_id: int, memory_id: int) -> dict | None:
        """Retrieve a specific memory by ID.

        Args:
            user_id: The authenticated user's ID
            memory_id: The memory ID to retrieve

        Returns:
            The memory record or None if not found
        """
        return self.repository.retrieve(memory_id, user_id)

    def update_memory(
        self,
        user_id: int,
        memory_id: int,
        content: str | None = None,
        memory_type: str | None = None,
    ) -> bool:
        """Update an existing memory.

        Args:
            user_id: The authenticated user's ID
            memory_id: The memory ID to update
            content: New content (optional)
            memory_type: New memory type (optional)

        Returns:
            True if updated successfully, False if not found

        Raises:
            MemorySecurityError: If new content violates security policies
            ValueError: If new memory type is invalid
        """
        # Validate memory type if provided
        if memory_type is not None and not MemoryType.is_valid(memory_type):
            raise ValueError(f"Invalid memory type: {memory_type}")

        # Validate content if provided
        if content is not None:
            self.security_validator.validate_content(content)

        return self.repository.update(memory_id, user_id, content, memory_type)

    def forget(self, user_id: int, memory_id: int) -> bool:
        """Delete a memory.

        Args:
            user_id: The authenticated user's ID
            memory_id: The memory ID to delete

        Returns:
            True if deleted successfully, False if not found
        """
        return self.repository.delete(memory_id, user_id)

    def list_memories(
        self, user_id: int, limit: int = 10, memory_type: str | None = None
    ) -> list[dict]:
        """List all memories for a user.

        Args:
            user_id: The authenticated user's ID
            limit: Maximum number of memories to return
            memory_type: Optional filter by memory type

        Returns:
            List of memory records
        """
        safe_limit = self.security_validator.validate_recall_limit(limit)
        return self.repository.list_all(user_id, limit=safe_limit, memory_type=memory_type)

    # Short-term memory methods

    def add_conversation_message(self, user_id: int, role: str, content: str) -> None:
        """Add a message to short-term conversation history."""
        self.short_term_memory.add_message(user_id, role, content)

    def get_conversation_history(self, user_id: int, limit: int = 10) -> list[dict]:
        """Get recent conversation history for context."""
        return self.short_term_memory.get_history(user_id, limit)

    def clear_conversation_history(self, user_id: int) -> None:
        """Clear conversation history for a user."""
        self.short_term_memory.clear_history(user_id)
