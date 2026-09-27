"""SQLAlchemy database models for server-bound confirmations (Phase 12B)."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

MAX_SNAPSHOT_LENGTH = 4096


class PendingConfirmation(Base):
    """A server-side record that an action is awaiting explicit approval.

    Security properties:
    - user-bound: only the creating user may consume or deny it
    - hash-bound: consumption must present the request hash of the exact
      action the user is approving
    - TTL-bound: expired confirmations are rejected
    - single-use: consumption atomically flips status pending -> consumed
    """

    __tablename__ = "pending_confirmations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # Server-held snapshot of the exact action to execute after confirmation
    # (canonical JSON). The confirm request itself never carries parameters.
    action_snapshot: Mapped[str] = mapped_column(String(MAX_SNAPSHOT_LENGTH), nullable=False)
    # pending | consumed | expired | denied
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def is_expired(self, now: datetime) -> bool:
        """Whether this confirmation is past its TTL at the given time."""
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return now >= expires
