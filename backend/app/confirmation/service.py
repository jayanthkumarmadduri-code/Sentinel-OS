"""ConfirmationService for server-bound, single-use confirmations (Phase 12B).

A confirmation is created when a protected action is blocked pending human
approval. Consumption is atomic (conditional UPDATE on status='pending'),
user-bound, hash-bound, and TTL-bound. Confirmation failures NEVER execute
the protected action: callers must treat a failed consume as a denial.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.audit.service import AuditService
from app.confirmation.db_models import PendingConfirmation
from app.core.logging import get_logger

logger = get_logger(__name__)

STATUS_PENDING = "pending"
STATUS_CONSUMED = "consumed"
STATUS_EXPIRED = "expired"
STATUS_DENIED = "denied"

RESOURCE_COMPUTER_ACTION = "computer_action"
RESOURCE_WORKFLOW_STEP = "workflow_step"

EVENT_CONFIRMATION_CREATED = "confirmation_created"
EVENT_CONFIRMATION_GRANTED = "confirmation_granted"
EVENT_CONFIRMATION_DENIED = "confirmation_denied"
EVENT_CONFIRMATION_EXPIRED = "confirmation_expired"
EVENT_CONFIRMATION_REPLAY = "confirmation_replay"
EVENT_CONFIRMATION_MISMATCH = "confirmation_mismatch"

CONSUME_OK = "ok"
CONSUME_NOT_FOUND = "not_found"
CONSUME_WRONG_USER = "wrong_user"
CONSUME_HASH_MISMATCH = "hash_mismatch"
CONSUME_EXPIRED = "expired"
CONSUME_NOT_PENDING = "not_pending"


class ConfirmationError(Exception):
    """Raised when a confirmation record cannot be created or consumed."""


def canonical_json(payload: dict) -> str:
    """Deterministic JSON: sorted keys, compact separators, UTF-8 safe."""
    import json

    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_request_hash(payload: dict) -> str:
    """SHA-256 of the canonical-JSON request binding."""
    import hashlib

    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def computer_request_payload(action_type: str, parameters: dict) -> dict:
    """Canonical payload binding for a computer action."""
    return {"action_type": action_type, "parameters": parameters}


def workflow_request_payload(
    workflow_id: str, step_id: str, tool_name: str | None, parameters: dict
) -> dict:
    """Canonical payload binding for a workflow step."""
    return {
        "kind": "workflow_step",
        "workflow_id": workflow_id,
        "step_id": step_id,
        "tool_name": tool_name,
        "parameters": parameters,
    }


class ConfirmationService:
    """Creates, consumes, and denies server-bound confirmations."""

    @staticmethod
    def create_pending(
        db: Session,
        *,
        user_id: int,
        resource_type: str,
        resource_id: str,
        request_hash: str,
        action_snapshot: dict,
        ttl_seconds: int,
    ) -> PendingConfirmation:
        """Create (or replace) the pending confirmation for a resource.

        One pending confirmation per (resource_type, resource_id): a previous
        pending record for the same resource is marked denied before the new
        one is inserted, so old grants can never authorize changed actions.
        """
        now = datetime.now(timezone.utc)

        from sqlalchemy import and_

        db.query(PendingConfirmation).filter(
            PendingConfirmation.resource_type == resource_type,
            PendingConfirmation.resource_id == resource_id,
            PendingConfirmation.status == STATUS_PENDING,
        ).update({PendingConfirmation.status: STATUS_DENIED}, synchronize_session=False)

        import json

        record = PendingConfirmation(
            id=str(uuid4()),
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            request_hash=request_hash,
            action_snapshot=json.dumps(action_snapshot, sort_keys=True, separators=(",", ":"))[:4096],
            status=STATUS_PENDING,
            created_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
            consumed_at=None,
        )
        db.add(record)
        db.flush()

        AuditService.record_event(
            db,
            EVENT_CONFIRMATION_CREATED,
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            success=True,
            details={"confirmation_id": record.id},
        )
        return record

    @staticmethod
    def get_pending(db: Session, confirmation_id: str) -> PendingConfirmation | None:
        """Fetch a confirmation record by id."""
        return db.get(PendingConfirmation, confirmation_id)

    @staticmethod
    def consume(
        db: Session,
        *,
        confirmation_id: str,
        user_id: int,
        request_hash: str | None = None,
    ) -> tuple[str, PendingConfirmation | None]:
        """Atomically consume a confirmation.

        Returns (result, record). result is one of CONSUME_*; the record is
        returned only for a successful consume. On failure the protected
        action must NOT be executed.
        """
        record = db.get(PendingConfirmation, confirmation_id)

        if record is None:
            return CONSUME_NOT_FOUND, None

        now = datetime.now(timezone.utc)

        if record.user_id != user_id:
            AuditService.record_event(
                db,
                EVENT_CONFIRMATION_MISMATCH,
                user_id=user_id,
                resource_type=record.resource_type,
                resource_id=record.resource_id,
                success=False,
                error="Confirmation belongs to another user",
                details={"confirmation_id": confirmation_id},
            )
            db.commit()
            return CONSUME_WRONG_USER, None

        if request_hash is not None and request_hash != record.request_hash:
            AuditService.record_event(
                db,
                EVENT_CONFIRMATION_MISMATCH,
                user_id=user_id,
                resource_type=record.resource_type,
                resource_id=record.resource_id,
                success=False,
                error="Request hash mismatch",
                details={"confirmation_id": confirmation_id},
            )
            db.commit()
            return CONSUME_HASH_MISMATCH, None

        if record.status == STATUS_CONSUMED:
            AuditService.record_event(
                db,
                EVENT_CONFIRMATION_REPLAY,
                user_id=user_id,
                resource_type=record.resource_type,
                resource_id=record.resource_id,
                success=False,
                error="Confirmation already consumed",
                details={"confirmation_id": confirmation_id},
            )
            db.commit()
            return CONSUME_NOT_PENDING, None

        if record.status != STATUS_PENDING:
            AuditService.record_event(
                db,
                EVENT_CONFIRMATION_REPLAY,
                user_id=user_id,
                resource_type=record.resource_type,
                resource_id=record.resource_id,
                success=False,
                error=f"Confirmation is not pending (status={record.status})",
                details={"confirmation_id": confirmation_id},
            )
            db.commit()
            return CONSUME_NOT_PENDING, None

        if record.is_expired(now):
            db.execute(
                update(PendingConfirmation)
                .where(
                    PendingConfirmation.id == confirmation_id,
                    PendingConfirmation.status == STATUS_PENDING,
                )
                .values(status=STATUS_EXPIRED)
            )
            db.commit()
            AuditService.record_event_detached(
                EVENT_CONFIRMATION_EXPIRED,
                user_id=user_id,
                resource_type=record.resource_type,
                resource_id=record.resource_id,
                success=False,
                error="Confirmation expired before use",
                details={"confirmation_id": confirmation_id},
            )
            return CONSUME_EXPIRED, None

        # Atomic single-use flip: conditional UPDATE guards against a second
        # concurrent consume winning the same row.
        result = db.execute(
            update(PendingConfirmation)
            .where(
                PendingConfirmation.id == confirmation_id,
                PendingConfirmation.status == STATUS_PENDING,
            )
            .values(status=STATUS_CONSUMED, consumed_at=now)
        )
        if result.rowcount != 1:
            db.rollback()
            AuditService.record_event_detached(
                EVENT_CONFIRMATION_REPLAY,
                user_id=user_id,
                resource_type=record.resource_type,
                resource_id=record.resource_id,
                success=False,
                error="Confirmation consumed concurrently",
                details={"confirmation_id": confirmation_id},
            )
            return CONSUME_NOT_PENDING, None

        db.commit()
        db.refresh(record)

        AuditService.record_event_detached(
            EVENT_CONFIRMATION_GRANTED,
            user_id=user_id,
            resource_type=record.resource_type,
            resource_id=record.resource_id,
            success=True,
            details={"confirmation_id": confirmation_id},
        )
        return CONSUME_OK, record

    @staticmethod
    def deny(
        db: Session,
        *,
        confirmation_id: str,
        user_id: int,
    ) -> tuple[str, PendingConfirmation | None]:
        """Deny a pending confirmation. Only the owning user may deny."""
        record = db.get(PendingConfirmation, confirmation_id)

        if record is None:
            return CONSUME_NOT_FOUND, None

        if record.user_id != user_id:
            return CONSUME_WRONG_USER, None

        if record.status != STATUS_PENDING:
            return CONSUME_NOT_PENDING, None

        record.status = STATUS_DENIED
        db.commit()

        AuditService.record_event_detached(
            EVENT_CONFIRMATION_DENIED,
            user_id=user_id,
            resource_type=record.resource_type,
            resource_id=record.resource_id,
            success=True,
            details={"confirmation_id": confirmation_id},
        )
        return CONSUME_OK, record
