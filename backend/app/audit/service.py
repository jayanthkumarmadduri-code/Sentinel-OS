"""AuditService for recording and querying security-sensitive audit events.

Follows the existing static-service convention (AuthService, UsersService):
methods operate on an explicitly passed SQLAlchemy Session. Call sites that
have no request-scoped session available (ComputerService, ToolRegistry,
WorkflowExecutor) use the detached ``record_event_detached`` helper, which
opens its own short-lived SessionLocal.
"""

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.audit.db_models import AuditEvent, sanitize_details, truncate_error
from app.core.logging import get_logger
from app.database import SessionLocal

logger = get_logger(__name__)

# Event types (extensible; keep values stable — they are queryable API data).
EVENT_LOGIN_SUCCESS = "login_success"
EVENT_LOGIN_FAILURE = "login_failure"
EVENT_COMPUTER_ACTION = "computer_action"
EVENT_TOOL_EXECUTION = "tool_execution"
EVENT_WORKFLOW_STEP = "workflow_step"
EVENT_WORKFLOW_CONFIRM = "workflow_confirm"
EVENT_CONFIRMATION_CREATED = "confirmation_created"
EVENT_CONFIRMATION_GRANTED = "confirmation_granted"
EVENT_CONFIRMATION_DENIED = "confirmation_denied"
EVENT_CONFIRMATION_EXPIRED = "confirmation_expired"
EVENT_CONFIRMATION_REPLAY = "confirmation_replay"
EVENT_CONFIRMATION_MISMATCH = "confirmation_mismatch"
EVENT_PERMISSION_GRANTED = "permission_granted"
EVENT_PERMISSION_REVOKED = "permission_revoked"
EVENT_PERMISSION_DENIED = "permission_denied"

# Well-known event types for caller convenience.
KNOWN_EVENT_TYPES = {
    EVENT_LOGIN_SUCCESS,
    EVENT_LOGIN_FAILURE,
    EVENT_COMPUTER_ACTION,
    EVENT_TOOL_EXECUTION,
    EVENT_WORKFLOW_STEP,
    EVENT_WORKFLOW_CONFIRM,
    EVENT_CONFIRMATION_CREATED,
    EVENT_CONFIRMATION_GRANTED,
    EVENT_CONFIRMATION_DENIED,
    EVENT_CONFIRMATION_EXPIRED,
    EVENT_CONFIRMATION_REPLAY,
    EVENT_CONFIRMATION_MISMATCH,
    EVENT_PERMISSION_GRANTED,
    EVENT_PERMISSION_REVOKED,
    EVENT_PERMISSION_DENIED,
}


class AuditService:
    """Records and queries durable audit events."""

    @staticmethod
    def record_event(
        db: Session,
        event_type: str,
        *,
        user_id: int | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        success: bool = True,
        error: str | None = None,
        details: dict | None = None,
    ) -> AuditEvent:
        """Record one audit event within the caller's session.

        Does NOT commit: the caller owns transaction boundaries, matching
        how AuthService/UsersService treat their session argument. On any
        database failure the event is dropped and the failure is logged —
        auditing must never break the operation it observes.
        """
        try:
            event = AuditEvent(
                user_id=user_id,
                event_type=str(event_type)[:50],
                resource_type=resource_type[:50] if resource_type else None,
                resource_id=resource_id[:255] if resource_id else None,
                success=bool(success),
                error=truncate_error(error),
                details=sanitize_details(details),
            )
            db.add(event)
            db.flush()
            return event
        except Exception:
            logger.exception("Failed to record audit event (type=%s)", event_type)
            try:
                db.rollback()
            except Exception:
                pass
            return None

    @staticmethod
    def record_event_detached(
        event_type: str,
        *,
        user_id: int | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        success: bool = True,
        error: str | None = None,
        details: dict | None = None,
    ) -> None:
        """Record an audit event in its own short-lived session and commit.

        For call sites without a request-scoped session. Best-effort: any
        failure is swallowed so the observed operation is never disturbed.
        """
        try:
            db = SessionLocal()
        except Exception:
            logger.exception("Failed to open audit session (type=%s)", event_type)
            return

        try:
            AuditService.record_event(
                db,
                event_type,
                user_id=user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                success=success,
                error=error,
                details=details,
            )
            db.commit()
        except Exception:
            logger.exception("Failed to persist audit event (type=%s)", event_type)
            try:
                db.rollback()
            except Exception:
                pass
        finally:
            try:
                db.close()
            except Exception:
                pass

    @staticmethod
    def query_events(
        db: Session,
        *,
        limit: int = 50,
        offset: int = 0,
        event_type: str | None = None,
        user_id: int | None = None,
        success: bool | None = None,
    ) -> list[AuditEvent]:
        """Query audit events, newest first, with bounded result size."""
        bounded_limit = max(1, min(limit, 200))
        bounded_offset = max(0, offset)

        query = db.query(AuditEvent)
        if event_type:
            query = query.filter(AuditEvent.event_type == event_type)
        if user_id is not None:
            query = query.filter(AuditEvent.user_id == user_id)
        if success is not None:
            query = query.filter(AuditEvent.success == success)

        return (
            query
            .order_by(desc(AuditEvent.created_at), desc(AuditEvent.id))
            .offset(bounded_offset)
            .limit(bounded_limit)
            .all()
        )
