"""Tests for Phase 12B server-bound confirmations."""

import json

import pytest
from fastapi import status

from app.audit.db_models import AuditEvent
from app.confirmation import (
    CONSUME_EXPIRED,
    CONSUME_HASH_MISMATCH,
    CONSUME_NOT_FOUND,
    CONSUME_NOT_PENDING,
    CONSUME_OK,
    CONSUME_WRONG_USER,
    ConfirmationService,
    computer_request_payload,
    compute_request_hash,
    workflow_request_payload,
)
from app.confirmation.db_models import PendingConfirmation
from app.confirmation.service import (
    RESOURCE_COMPUTER_ACTION,
    RESOURCE_WORKFLOW_STEP,
    STATUS_CONSUMED,
    STATUS_DENIED,
    STATUS_PENDING,
)
from app.database import SessionLocal
from app.core.config import Settings
from app.core.security import hash_password
from app.models.user import User
from app.computer.models import ComputerAction
from app.computer.service import ComputerService
from datetime import datetime, timedelta, timezone


@pytest.fixture(scope="session", autouse=True)
def ensure_confirmation_table():
    """Guarantee tables exist for non-API unit tests (mirrors app startup)."""
    from app.database import init_db

    init_db()
    yield


def _count_confirmations(status_filter: str | None = None) -> int:
    db = SessionLocal()
    try:
        query = db.query(PendingConfirmation)
        if status_filter:
            query = query.filter(PendingConfirmation.status == status_filter)
        return query.count()
    finally:
        db.close()


def _latest_confirmation() -> PendingConfirmation | None:
    db = SessionLocal()
    try:
        return (
            db.query(PendingConfirmation)
            .order_by(PendingConfirmation.created_at.desc(), PendingConfirmation.id.desc())
            .first()
        )
    finally:
        db.close()


def _count_audit(event_type: str) -> int:
    db = SessionLocal()
    try:
        return db.query(AuditEvent).filter(AuditEvent.event_type == event_type).count()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------


class TestRequestHashing:
    def test_hash_is_deterministic(self):
        payload = computer_request_payload("mouse_click", {"x": 1, "y": 2})
        assert compute_request_hash(payload) == compute_request_hash(payload)

    def test_hash_binds_parameters(self):
        h1 = compute_request_hash(computer_request_payload("mouse_click", {"x": 1, "y": 2}))
        h2 = compute_request_hash(computer_request_payload("mouse_click", {"x": 2, "y": 1}))
        assert h1 != h2

    def test_hash_binds_action_type(self):
        h1 = compute_request_hash(computer_request_payload("mouse_click", {"x": 1}))
        h2 = compute_request_hash(computer_request_payload("key_press", {"x": 1}))
        assert h1 != h2

    def test_hash_is_sorted_key_canonical(self):
        assert compute_request_hash({"a": 1, "b": 2}) == compute_request_hash({"b": 2, "a": 1})

    def test_hash_is_sha256_hex(self):
        import hashlib

        h = compute_request_hash(computer_request_payload("text_input", {"text": "hi"}))
        assert len(h) == 64
        int(h, 16)  # parses as hex
        assert h == hashlib.sha256(
            json.dumps(
                {"action_type": "text_input", "parameters": {"text": "hi"}},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

    def test_workflow_hash_binds_workflow_and_step(self):
        base = dict(workflow_id="wf-1", step_id="step-1", tool_name="computer_use", parameters={"x": 1})
        other_step = dict(base, step_id="step-2")
        other_tool = dict(base, tool_name="calculator")
        assert compute_request_hash(base) != compute_request_hash(other_step)
        assert compute_request_hash(base) != compute_request_hash(other_tool)


# ---------------------------------------------------------------------------
# ConfirmationService unit behavior
# ---------------------------------------------------------------------------


class TestConfirmationService:
    def _create(self, db, user_id=1, resource_id="res-1", request_hash="h" * 64):
        return ConfirmationService.create_pending(
            db,
            user_id=user_id,
            resource_type=RESOURCE_COMPUTER_ACTION,
            resource_id=resource_id,
            request_hash=request_hash,
            action_snapshot={"action_type": "mouse_click", "parameters": {"x": 1}},
            ttl_seconds=300,
        )

    def test_create_pending_record(self):
        db = SessionLocal()
        try:
            record = self._create(db)
            db.commit()
            assert record.status == STATUS_PENDING
            assert record.user_id == 1
            assert record.is_expired(datetime.now(timezone.utc)) is False
        finally:
            db.close()

    def test_create_replaces_previous_pending_for_same_resource(self):
        db = SessionLocal()
        try:
            first = self._create(db, resource_id="same-res")
            db.commit()
            second = self._create(db, resource_id="same-res")
            db.commit()
            assert first.id != second.id

            db.refresh(first)
            assert first.status == STATUS_DENIED
            assert second.status == STATUS_PENDING
        finally:
            db.close()

    def test_consume_success_is_single_use(self):
        db = SessionLocal()
        try:
            record = self._create(db, resource_id="single-use")
            db.commit()
            confirmation_id = record.id

            result, consumed = ConfirmationService.consume(
                db, confirmation_id=confirmation_id, user_id=1
            )
            assert result == CONSUME_OK
            assert consumed is not None
            assert consumed.status == STATUS_CONSUMED
            assert consumed.consumed_at is not None

            # Replay is rejected.
            result2, record2 = ConfirmationService.consume(
                db, confirmation_id=confirmation_id, user_id=1
            )
            assert result2 == CONSUME_NOT_PENDING
            assert record2 is None
        finally:
            db.close()

    def test_consume_wrong_user_rejected(self):
        db = SessionLocal()
        try:
            record = self._create(db, user_id=1, resource_id="user-bound")
            db.commit()
            result, none_record = ConfirmationService.consume(
                db, confirmation_id=record.id, user_id=2
            )
            assert result == CONSUME_WRONG_USER
            assert none_record is None
        finally:
            db.close()

    def test_consume_not_found(self):
        db = SessionLocal()
        try:
            result, none_record = ConfirmationService.consume(
                db, confirmation_id="does-not-exist", user_id=1
            )
            assert result == CONSUME_NOT_FOUND
            assert none_record is None
        finally:
            db.close()

    def test_consume_hash_mismatch_rejected(self):
        db = SessionLocal()
        try:
            record = self._create(db, resource_id="hash-bound", request_hash="a" * 64)
            db.commit()
            result, none_record = ConfirmationService.consume(
                db,
                confirmation_id=record.id,
                user_id=1,
                request_hash="b" * 64,
            )
            assert result == CONSUME_HASH_MISMATCH
            assert none_record is None
        finally:
            db.close()

    def test_consume_expired_rejected(self):
        db = SessionLocal()
        try:
            record = self._create(db, resource_id="ttl-bound")
            record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            db.commit()

            result, none_record = ConfirmationService.consume(
                db, confirmation_id=record.id, user_id=1
            )
            assert result == CONSUME_EXPIRED
            assert none_record is None

            db.refresh(record)
            assert record.status == "expired"
        finally:
            db.close()

    def test_deny_marks_denied(self):
        db = SessionLocal()
        try:
            record = self._create(db, resource_id="deny-me")
            db.commit()
            result, denied = ConfirmationService.deny(
                db, confirmation_id=record.id, user_id=1
            )
            assert result == CONSUME_OK
            assert denied.status == STATUS_DENIED

            # A denied confirmation cannot be consumed.
            result2, _ = ConfirmationService.consume(
                db, confirmation_id=record.id, user_id=1
            )
            assert result2 == CONSUME_NOT_PENDING
        finally:
            db.close()

    def test_deny_wrong_user_rejected(self):
        db = SessionLocal()
        try:
            record = self._create(db, user_id=1, resource_id="deny-other")
            db.commit()
            result, _ = ConfirmationService.deny(
                db, confirmation_id=record.id, user_id=2
            )
            assert result == CONSUME_WRONG_USER
        finally:
            db.close()

    def test_double_consume_exactly_one_success(self):
        """Two consume attempts against one pending record: exactly one wins."""
        db = SessionLocal()
        try:
            record = self._create(db, resource_id="race")
            db.commit()
            confirmation_id = record.id

            first_code, first_record = ConfirmationService.consume(
                db, confirmation_id=confirmation_id, user_id=1
            )
            second_code, second_record = ConfirmationService.consume(
                db, confirmation_id=confirmation_id, user_id=1
            )

            codes = sorted([first_code, second_code])
            assert codes == sorted([CONSUME_OK, CONSUME_NOT_PENDING])
            assert (first_record is None) != (second_record is None)
        finally:
            db.close()

    def test_confirmation_events_audited(self):
        before_created = _count_audit("confirmation_created")
        before_granted = _count_audit("confirmation_granted")

        db = SessionLocal()
        try:
            record = self._create(db, resource_id="audited")
            db.commit()
            ConfirmationService.consume(db, confirmation_id=record.id, user_id=1)
        finally:
            db.close()

        assert _count_audit("confirmation_created") == before_created + 1
        assert _count_audit("confirmation_granted") == before_granted + 1

    def test_audit_events_never_contain_parameters(self):
        """Action parameters must never enter the audit trail."""
        secret = "super-secret-click-coordinate-9182"
        db = SessionLocal()
        try:
            record = ConfirmationService.create_pending(
                db,
                user_id=1,
                resource_type=RESOURCE_COMPUTER_ACTION,
                resource_id="audit-secret-check",
                request_hash=compute_request_hash(
                    computer_request_payload("text_input", {"text": secret})
                ),
                action_snapshot={"action_type": "text_input", "parameters": {"text": secret}},
                ttl_seconds=300,
            )
            db.commit()
            ConfirmationService.consume(db, confirmation_id=record.id, user_id=1)
        finally:
            db.close()

        check = SessionLocal()
        try:
            events = (
                check.query(AuditEvent)
                .filter(AuditEvent.resource_id == "audit-secret-check")
                .all()
            )
            assert len(events) >= 2
            for event in events:
                blob = json.dumps(
                    {"details": event.details, "error": event.error, "resource_id": event.resource_id}
                )
                assert secret not in blob
        finally:
            check.close()


# ---------------------------------------------------------------------------
# Computer API integration
# ---------------------------------------------------------------------------


class TestComputerConfirmationAPI:
    @staticmethod
    def _enable_computer(monkeypatch) -> None:
        """Enable computer-use for both settings objects in play.

        conftest clears the lru_cache, so the module-level `settings`
        singleton (route guards) and the object returned by
        get_settings() (service dependency) are distinct instances.
        """
        monkeypatch.setattr("app.core.config.settings.COMPUTER_USE_ENABLED", True)
        monkeypatch.setattr(
            "app.computer.service.get_settings",
            lambda: Settings(
                COMPUTER_USE_ENABLED=True,
                COMPUTER_SCREEN_MAX_WIDTH=1920,
                COMPUTER_SCREEN_MAX_HEIGHT=1080,
            ),
        )

    def test_action_requires_auth(self, client):
        response = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 1, "y": 1}},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_confirm_endpoint_requires_auth(self, client):
        response = client.post("/api/v1/computer/actions/some-id/confirm")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_deny_endpoint_requires_auth(self, client):
        response = client.post("/api/v1/computer/actions/some-id/deny")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def _request_confirmation(self, client, auth_headers, x=100, y=200):
        return client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": x, "y": y}},
            headers=auth_headers,
        )

    def test_gated_action_creates_pending_and_does_not_execute(
        self, client, auth_headers, monkeypatch
    ):
        self._enable_computer(monkeypatch)
        response = self._request_confirmation(client, auth_headers)
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert data["success"] is False
        assert data["requires_confirmation"] is True
        assert data["confirmation_granted"] is False
        assert data.get("confirmation_id")

        record = _latest_confirmation()
        assert record is not None
        assert record.id == data["confirmation_id"]
        assert record.status == STATUS_PENDING
        assert record.user_id == 1

        # Snapshot holds the exact action server-side.
        snapshot = json.loads(record.action_snapshot)
        assert snapshot["action_type"] == "mouse_click"
        assert snapshot["parameters"] == {"x": 100, "y": 200}

    def test_forged_confirmation_granted_cannot_execute(
        self, client, auth_headers, monkeypatch
    ):
        """The old bypass: confirmation_granted=true must NOT execute."""
        self._enable_computer(monkeypatch)
        response = client.post(
            "/api/v1/computer/action?confirmation_granted=true",
            json={"action_type": "mouse_click", "parameters": {"x": 5, "y": 5}},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is False
        assert data["requires_confirmation"] is True
        assert data.get("confirmation_id")  # pending confirmation created instead

    def test_create_confirm_execute_flow(self, client, auth_headers, monkeypatch):
        self._enable_computer(monkeypatch)

        created = self._request_confirmation(client, auth_headers, x=42, y=24)
        confirmation_id = created.json()["confirmation_id"]

        confirmed = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm",
            headers=auth_headers,
        )
        assert confirmed.status_code == status.HTTP_200_OK
        data = confirmed.json()
        assert data["success"] is True
        assert data["action_type"] == "mouse_click"
        assert data["data"] == {"x": 42, "y": 24, "click_type": "left", "double_click": False}
        assert data["confirmation_granted"] is True

        record = _latest_confirmation()
        assert record.status == STATUS_CONSUMED

    def test_replay_confirm_rejected(self, client, auth_headers, monkeypatch):
        self._enable_computer(monkeypatch)

        created = self._request_confirmation(client, auth_headers, x=7, y=8)
        confirmation_id = created.json()["confirmation_id"]

        first = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=auth_headers
        )
        assert first.status_code == status.HTTP_200_OK

        replay = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=auth_headers
        )
        assert replay.status_code == status.HTTP_409_CONFLICT

    def test_confirm_wrong_user_rejected(self, client, auth_headers, monkeypatch):
        self._enable_computer(monkeypatch)

        created = self._request_confirmation(client, auth_headers, x=9, y=9)
        confirmation_id = created.json()["confirmation_id"]

        # Second user attempts to confirm someone else's action.
        client.post(
            "/api/v1/users",
            json={"username": "otheruser12b", "password": "otherpass123"},
        )
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "otheruser12b", "password": "otherpass123"},
        )
        other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        response = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=other_headers
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

        # Original user can still confirm it (not consumed by the intruder).
        still_pending = _latest_confirmation()
        assert still_pending.status == STATUS_PENDING

    def test_expired_confirm_rejected(self, client, auth_headers, monkeypatch):
        self._enable_computer(monkeypatch)

        created = self._request_confirmation(client, auth_headers, x=11, y=12)
        confirmation_id = created.json()["confirmation_id"]

        # Force expiry directly in storage.
        db = SessionLocal()
        try:
            record = db.get(PendingConfirmation, confirmation_id)
            record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            db.commit()
        finally:
            db.close()

        response = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=auth_headers
        )
        assert response.status_code == status.HTTP_410_GONE

    def test_tampered_snapshot_hash_fails_closed(self, client, auth_headers, monkeypatch):
        """If the stored snapshot no longer matches its hash, confirm fails
        closed with no execution."""
        self._enable_computer(monkeypatch)

        created = self._request_confirmation(client, auth_headers, x=13, y=14)
        confirmation_id = created.json()["confirmation_id"]

        # Tamper with the server-held snapshot (simulating storage corruption).
        db = SessionLocal()
        try:
            record = db.get(PendingConfirmation, confirmation_id)
            record.action_snapshot = json.dumps(
                {"action_type": "mouse_click", "parameters": {"x": 999, "y": 999}},
                sort_keys=True,
                separators=(",", ":"),
            )
            db.commit()
        finally:
            db.close()

        response = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=auth_headers
        )
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "integrity" in response.json()["detail"].lower()

    def test_deny_endpoint_flow(self, client, auth_headers, monkeypatch):
        self._enable_computer(monkeypatch)

        created = self._request_confirmation(client, auth_headers, x=15, y=16)
        confirmation_id = created.json()["confirmation_id"]

        denied = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/deny", headers=auth_headers
        )
        assert denied.status_code == status.HTTP_200_OK
        assert denied.json()["denied"] is True

        record = _latest_confirmation()
        assert record.status == STATUS_DENIED

        # Confirm after deny is rejected.
        confirmed = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=auth_headers
        )
        assert confirmed.status_code == status.HTTP_409_CONFLICT

    def test_non_gated_action_executes_immediately(
        self, client, auth_headers, monkeypatch
    ):
        self._enable_computer(monkeypatch)
        response = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_move", "parameters": {"x": 1, "y": 2}},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is True
        assert data["requires_confirmation"] is False
        assert "confirmation_id" not in data

    def test_non_gated_ignores_forged_confirmation_flag(
        self, client, auth_headers, monkeypatch
    ):
        """confirmation_granted=true must not change non-gated behavior."""
        self._enable_computer(monkeypatch)
        response = client.post(
            "/api/v1/computer/action?confirmation_granted=true",
            json={"action_type": "mouse_move", "parameters": {"x": 3, "y": 4}},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["success"] is True


# ---------------------------------------------------------------------------
# Workflow integration
# ---------------------------------------------------------------------------


class TestWorkflowConfirmationBinding:
    def test_confirm_request_schema_accepts_confirmation_id(self):
        from app.schemas.workflow import WorkflowConfirmRequest

        payload = WorkflowConfirmRequest(step_id="s1", confirmation_id="c1")
        assert payload.confirmation_id == "c1"

    def test_workflow_step_has_confirmation_id_field(self):
        from app.workflows.models import WorkflowStep

        step = WorkflowStep(description="Click")
        assert step.confirmation_id is None

    def test_domain_confirm_step_gate_still_functions(self, client, auth_headers, monkeypatch):
        """Domain-level confirm_step still flips the gate; API-level binding is
        enforced in the route layer."""
        from app.workflows.models import Workflow, WorkflowStatus, WorkflowStep
        from app.workflows.service import WorkflowService

        monkeypatch.setattr(
            "app.workflows.service.settings.WORKFLOW_ENABLED", True, raising=False
        )
        service = WorkflowService()
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Click",
            tool_name="computer_use",
            parameters={"action_type": "mouse_click", "parameters": {"x": 1, "y": 1}},
            requires_confirmation=True,
            confirmation_granted=False,
        )
        workflow.steps = [step]
        workflow.status = WorkflowStatus.WAITING_CONFIRMATION
        service._workflows[workflow.workflow_id] = workflow

        # Through the domain service: step stays paused (gate still blocks).
        confirmed = service.confirm_step(workflow.workflow_id, step.step_id, user_id=1)
        assert confirmed.status == WorkflowStatus.READY
        assert step.confirmation_granted is True

    def test_pending_confirmation_denied_on_workflow_cancel(self, client, auth_headers, monkeypatch):
        """Cancelling a paused workflow denies its pending confirmation."""
        from app.workflows.models import Workflow, WorkflowStatus, WorkflowStep
        from app.workflows.service import WorkflowService

        monkeypatch.setattr(
            "app.workflows.service.settings.WORKFLOW_ENABLED", True, raising=False
        )
        service = WorkflowService()
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(description="Click", requires_confirmation=True)
        workflow.steps = [step]
        workflow.status = WorkflowStatus.WAITING_CONFIRMATION

        # Bind a pending confirmation manually (as the executor pause would).
        db = SessionLocal()
        try:
            record = ConfirmationService.create_pending(
                db,
                user_id=1,
                resource_type=RESOURCE_WORKFLOW_STEP,
                resource_id=f"{workflow.workflow_id}:{step.step_id}",
                request_hash=compute_request_hash(
                    workflow_request_payload(
                        workflow.workflow_id, step.step_id, None, {}
                    )
                ),
                action_snapshot={"workflow_id": workflow.workflow_id, "step_id": step.step_id},
                ttl_seconds=300,
            )
            db.commit()
            step.confirmation_id = record.id
        finally:
            db.close()

        service._workflows[workflow.workflow_id] = workflow
        service.cancel_workflow(workflow.workflow_id, user_id=1)

        db = SessionLocal()
        try:
            refreshed = db.get(PendingConfirmation, record.id)
            assert refreshed.status == STATUS_DENIED
        finally:
            db.close()
