"""Memory repository implementation using SQLAlchemy."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.memory.base import MemoryRepository
from app.memory.models import MemoryType


class SQLMemoryRepository(MemoryRepository):
    """SQLAlchemy implementation of memory repository."""

    def __init__(self, db: Session):
        self.db = db
        # Import here to avoid circular imports
        from app.memory.db_models import Memory
        self.Memory = Memory

    def create(self, user_id: int, memory_type: str, content: str) -> int:
        """Create a new memory record and return its ID."""
        memory = self.Memory(
            user_id=user_id,
            memory_type=memory_type,
            content=content,
            is_active=True,
        )
        self.db.add(memory)
        self.db.commit()
        self.db.refresh(memory)
        return memory.id

    def retrieve(self, memory_id: int, user_id: int) -> dict | None:
        """Retrieve a specific memory by ID for a user."""
        memory = (
            self.db.query(self.Memory)
            .filter(
                self.Memory.id == memory_id,
                self.Memory.user_id == user_id,
                self.Memory.is_active == True,
            )
            .first()
        )
        if not memory:
            return None
        return {
            "id": memory.id,
            "user_id": memory.user_id,
            "memory_type": memory.memory_type,
            "content": memory.content,
            "created_at": memory.created_at.isoformat(),
            "updated_at": memory.updated_at.isoformat(),
            "is_active": memory.is_active,
        }

    def list_all(
        self, user_id: int, limit: int = 10, memory_type: str | None = None
    ) -> list[dict]:
        """List all memories for a user with optional type filter."""
        query = self.db.query(self.Memory).filter(
            self.Memory.user_id == user_id,
            self.Memory.is_active == True,
        )

        if memory_type:
            query = query.filter(self.Memory.memory_type == memory_type)

        memories = query.order_by(self.Memory.created_at.desc()).limit(limit).all()

        return [
            {
                "id": m.id,
                "user_id": m.user_id,
                "memory_type": m.memory_type,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
                "updated_at": m.updated_at.isoformat(),
                "is_active": m.is_active,
            }
            for m in memories
        ]

    def update(
        self,
        memory_id: int,
        user_id: int,
        content: str | None = None,
        memory_type: str | None = None,
    ) -> bool:
        """Update a memory record."""
        memory = (
            self.db.query(self.Memory)
            .filter(
                self.Memory.id == memory_id,
                self.Memory.user_id == user_id,
                self.Memory.is_active == True,
            )
            .first()
        )
        if not memory:
            return False

        if content is not None:
            memory.content = content
        if memory_type is not None:
            memory.memory_type = memory_type

        memory.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return True

    def delete(self, memory_id: int, user_id: int) -> bool:
        """Delete a memory record (soft delete)."""
        memory = (
            self.db.query(self.Memory)
            .filter(
                self.Memory.id == memory_id,
                self.Memory.user_id == user_id,
                self.Memory.is_active == True,
            )
            .first()
        )
        if not memory:
            return False

        memory.is_active = False
        memory.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return True

    def count_by_user(self, user_id: int) -> int:
        """Count total memories for a user."""
        return (
            self.db.query(self.Memory)
            .filter(
                self.Memory.user_id == user_id,
                self.Memory.is_active == True,
            )
            .count()
        )
