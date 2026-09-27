"""SQLAlchemy database models for the audit trail."""

import json
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

MAX_RESOURCE_LENGTH = 255
MAX_ERROR_LENGTH = 500
MAX_DETAILS_LENGTH = 4000


class AuditEvent(Base):
    """Durable, append-only audit trail for security-sensitive events.

    Events record *what happened* (event type, actor, resource, outcome).
    They never contain credentials, tokens, or raw sensitive payloads.
    """

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(MAX_RESOURCE_LENGTH), nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    error: Mapped[str | None] = mapped_column(String(MAX_ERROR_LENGTH), nullable=True)
    # JSON type: stored as TEXT on SQLite, deserialized to dict on load.
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_audit_events_user_created", "user_id", "created_at"),
        Index("ix_audit_events_type_created", "event_type", "created_at"),
    )


def sanitize_details(details: dict | None) -> dict | None:
    """Return a copy of details safe for persistence.

    - Redacts any key whose name looks credential-like.
    - Truncates long string values.
    - Serializes non-primitive values to short JSON strings.

    This is a defensive second layer; callers should only pass
    non-sensitive metadata (counts, identifiers, action types).
    """
    if details is None:
        return None

    REDACTED_KEYS = {
        "password",
        "token",
        "access_token",
        "authorization",
        "api_key",
        "secret",
        "credential",
        "credentials",
        "jwt",
    }
    TRUNCATE_STRING_LENGTH = 500

    sanitized: dict = {}
    for key, value in details.items():
        if any(marker in key.lower() for marker in ("password", "token", "secret", "credential", "api_key")):
            sanitized[key] = "[REDACTED]"
            continue
        if key.lower() in REDACTED_KEYS:
            sanitized[key] = "[REDACTED]"
            continue

        if isinstance(value, str):
            sanitized[key] = value[:TRUNCATE_STRING_LENGTH]
        elif isinstance(value, bool) or value is None or isinstance(value, (int, float)):
            sanitized[key] = value
        else:
            # JSON-serializable containers (dict/list) pass through; anything
            # exotic is reduced to a bounded serialized string.
            try:
                serialized = json.dumps(value, default=str)
            except (TypeError, ValueError):
                serialized = str(value)
            if len(serialized) > TRUNCATE_STRING_LENGTH:
                sanitized[key] = serialized[:TRUNCATE_STRING_LENGTH]
            elif isinstance(value, (dict, list)):
                sanitized[key] = value
            else:
                sanitized[key] = serialized

    return sanitized


def truncate_error(error: str | None) -> str | None:
    """Bound error text stored in the audit trail."""
    if error is None:
        return None
    return error[:MAX_ERROR_LENGTH]
