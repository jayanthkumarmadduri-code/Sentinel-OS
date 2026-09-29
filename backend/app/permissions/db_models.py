"""SQLAlchemy database models for per-user permission grants (Phase 12C)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class UserPermissionGrant(Base):
    """A per-user grant (or explicit revoke) for one computer permission.

    Security properties:
    - default-deny under PERMISSIONS_ENFORCED=true: absence of a granted
      row means no permission
    - upsert semantics: grant/revoke rewrite the single row per
      (user_id, permission) so re-granting after revoke is idempotent
    - granted=False rows record explicit revocations for the audit trail
    """

    __tablename__ = "user_permission_grants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    permission: Mapped[str] = mapped_column(String(50), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    granted_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_permission_grants_user_permission", "user_id", "permission", unique=True),
    )
