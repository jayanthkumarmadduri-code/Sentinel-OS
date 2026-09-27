"""Pydantic schemas for the audit API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditEventResponse(BaseModel):
    """A single audit event. Contains only non-sensitive metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None = None
    event_type: str
    resource_type: str | None = None
    resource_id: str | None = None
    success: bool
    error: str | None = None
    details: dict | None = None
    created_at: datetime


class AuditListResponse(BaseModel):
    """Bounded list of audit events, newest first."""

    events: list[AuditEventResponse]
    count: int
    limit: int
    offset: int
