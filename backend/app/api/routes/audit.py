"""API routes for the audit trail (Phase 12A)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.audit.service import AuditService
from app.api.deps import get_admin_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database import get_db
from app.models.user import User
from app.schemas.audit import AuditEventResponse, AuditListResponse

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/audit", tags=["Audit"])

# Never expose raw details beyond a bounded, already-sanitized set. The
# service layer sanitizes before persistence; this page size bounds how
# much is returned per request.
DEFAULT_PAGE_LIMIT = 50


@router.get("", response_model=AuditListResponse)
def list_audit_events(
    limit: int = Query(
        default=DEFAULT_PAGE_LIMIT,
        ge=1,
        le=settings.AUDIT_MAX_QUERY_LIMIT,
        description="Maximum number of events to return (bounded).",
    ),
    offset: int = Query(default=0, ge=0, description="Offset for pagination."),
    event_type: str | None = Query(default=None, max_length=50),
    user_id: int | None = Query(default=None),
    success: bool | None = Query(default=None),
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> AuditListResponse:
    """List audit events, newest first (admin-only, bounded)."""
    logger.debug("Admin user %s querying audit trail", current_user.username)

    events = AuditService.query_events(
        db,
        limit=limit,
        offset=offset,
        event_type=event_type,
        user_id=user_id,
        success=success,
    )

    return AuditListResponse(
        events=[AuditEventResponse.model_validate(event) for event in events],
        count=len(events),
        limit=limit,
        offset=offset,
    )
