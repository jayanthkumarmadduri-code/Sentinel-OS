"""Memory security validation and policies."""

from typing import Literal


class MemorySecurityError(Exception):
    """Raised when memory content violates security policies."""


class MemorySecurityValidator:
    """Validates memory content for sensitive information and policy compliance."""

    # Sensitive patterns to detect (case-insensitive)
    SENSITIVE_PATTERNS = [
        "password",
        "api_key",
        "api key",
        "secret",
        "access token",
        "token",
        "credential",
        "authorization header",
        "bearer token",
        "private key",
        "passwd",
        "apikey",
    ]

    def __init__(
        self,
        max_content_length: int = 1000,
        max_memories_per_user: int = 100,
        max_recall_limit: int = 10,
    ):
        self.max_content_length = max_content_length
        self.max_memories_per_user = max_memories_per_user
        self.max_recall_limit = max_recall_limit

    def validate_content(self, content: str) -> Literal[True]:
        """Validate memory content for sensitive information and length.

        Args:
            content: The memory content to validate

        Returns:
            True if content is valid

        Raises:
            MemorySecurityError: If content contains sensitive information or violates policies
        """
        if not content or not content.strip():
            raise MemorySecurityError("Memory content cannot be empty")

        content_stripped = content.strip()

        if len(content_stripped) > self.max_content_length:
            raise MemorySecurityError(
                f"Memory content exceeds maximum length of {self.max_content_length} characters"
            )

        # Check for sensitive patterns (case-insensitive)
        content_lower = content_stripped.lower()
        for pattern in self.SENSITIVE_PATTERNS:
            if pattern in content_lower:
                raise MemorySecurityError(
                    f"Memory content contains sensitive information: '{pattern}'"
                )

        return True

    def validate_memory_count(self, current_count: int) -> Literal[True]:
        """Validate that user has not exceeded maximum memory count.

        Args:
            current_count: Current number of memories for the user

        Returns:
            True if within limits

        Raises:
            MemorySecurityError: If user has exceeded maximum memories
        """
        if current_count >= self.max_memories_per_user:
            raise MemorySecurityError(
                f"User has reached maximum memory limit of {self.max_memories_per_user}"
            )
        return True

    def validate_recall_limit(self, requested_limit: int) -> int:
        """Validate and clamp recall limit to maximum allowed.

        Args:
            requested_limit: The requested recall limit

        Returns:
            The clamped limit (never exceeds max_recall_limit)
        """
        return min(requested_limit, self.max_recall_limit)

    def is_safe_content(self, content: str) -> bool:
        """Check if content is safe without raising an exception.

        Args:
            content: The memory content to check

        Returns:
            True if content is safe, False otherwise
        """
        try:
            self.validate_content(content)
            return True
        except MemorySecurityError:
            return False
