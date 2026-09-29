"""Phase 12D enforcement-hardening regression tests.

Scope (minimal, per directive):
- orchestrator identity threading into ComputerService
- capture_and_analyze_screen behind the READ_SCREEN permission boundary
- permissions API 404 for nonexistent target users
- admin exemption under enforcement
- cross-user grant isolation through the API
- revocation beats an already-pending confirmation (execution-time check is
  authoritative; pending records are NOT proactively deleted)
- workflow revocation between step pause and resume

Policy preserved from Phase 12C:
- permission is checked at confirmation creation AND at execution
- final execution-time permission check is authoritative
"""

from unittest.mock import Mock

import pytest
from fastapi import status

from app.audit.db_models import AuditEvent
from app.computer.models import ComputerAction
from app.computer.permissions import get_permission_level, get_required_permission
from app.computer.service import ComputerService
from app.core.config import Settings
from app.database import SessionLocal
from app.permissions import PermissionService
from app.permissions.db_models import UserPermissionGrant
from app.tools import ToolRegistry
from app.tools.builtin.computer_use import ComputerUseTool


@pytest.fixture(scope="session", autouse=True)
def ensure_permission_table():
    """Guarantee tables exist for non-API unit tests (mirrors app startup)."""
    from app.database import init_db

    init_db()
    yield


# ---------------------------------------------------------------------------
# Local helpers (mirroring tests/test_permissions.py conventions)
# ---------------------------------------------------------------------------


def _cleanup_grants():
    db = SessionLocal()
    try:
        db.query(UserPermissionGrant).delete()
        db.commit()
    finally:
        db.close()
    from app.database import engine

    engine.dispose()


def _count_audit(event_type: str) -> int:
    db = SessionLocal()
    try:
        return db.query(AuditEvent).filter(AuditEvent.event_type == event_type).count()
    finally:
        db.close()


def _service(**overrides) -> ComputerService:
    """Build a ComputerService whose settings object is patched in place."""
    service = ComputerService(settings=Settings(COMPUTER_USE_ENABLED=True))
    service.settings.COMPUTER_USE_ENABLED = True
    service.settings.PERMISSIONS_ENFORCED = overrides.get("PERMISSIONS_ENFORCED", False)
    return service


def _action(action_type: str, **params) -> ComputerAction:
    perm = get_required_permission(action_type)
    return ComputerAction(
        action_type=action_type,
        parameters=params,
        permission=perm.value,
        confirmation_required=False,
        safety_level=get_permission_level(perm).value,
    )


def _real_user_id(client, username: str, password: str = "hardpass123") -> int:
    """Create (idempotent) and return the id of a real user."""
    from app.models.user import User

    client.post("/api/v1/users", json={"username": username, "password": password})
    db = SessionLocal()
    try:
        return db.query(User).filter(User.username == username).first().id
    finally:
        db.close()


def _auth_for(client, username: str, password: str) -> dict:
    client.post("/api/v1/users", json={"username": username, "password": password})
    login = client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _enforcement_patches(monkeypatch) -> None:
    """Enable computer-use + enforcement on every settings instance in play."""
    monkeypatch.setattr("app.core.config.settings.PERMISSIONS_ENFORCED", True)
    monkeypatch.setattr("app.api.routes.computer.settings.PERMISSIONS_ENFORCED", True)
    monkeypatch.setattr("app.api.routes.computer.settings.COMPUTER_USE_ENABLED", True)
    monkeypatch.setattr(
        "app.computer.service.get_settings",
        lambda: Settings(
            COMPUTER_USE_ENABLED=True,
            PERMISSIONS_ENFORCED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        ),
    )


# ---------------------------------------------------------------------------
# 1. Orchestrator identity propagation
# ---------------------------------------------------------------------------


class TestOrchestratorIdentity:
    def setup_method(self):
        _cleanup_grants()

    def test_orchestrator_threads_user_id_into_service(self):
        """process_computer_request must forward self.user_id so per-user
        grants are evaluated for the acting user, not left None."""
        service = _service(PERMISSIONS_ENFORCED=True)
        mock = Mock(wraps=service)

        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=mock,
            user_id=7,
        )
        orchestrator.process_computer_request(
            action_type="mouse_move",
            parameters={"x": 1, "y": 2},
            confirmation_granted=True,
        )

        assert mock.execute_action.called
        assert mock.execute_action.call_args.kwargs.get("user_id") == 7

    def test_orchestrator_respects_per_user_permission(self):
        """Enforcement ON, no grants: the orchestrator path is denied."""
        service = _service(PERMISSIONS_ENFORCED=True)

        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=service,
            user_id=7,
        )
        result = orchestrator.process_computer_request(
            action_type="mouse_move",
            parameters={"x": 1, "y": 2},
            confirmation_granted=True,
        )
        assert result.status == "failed"
        assert "permission" in result.response.lower()

    def test_orchestrator_succeeds_with_grant(self):
        """Enforcement ON, move_mouse granted to user 7: the orchestrator
        path completes using the user's grant."""
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="move_mouse")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)

        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=service,
            user_id=7,
        )
        result = orchestrator.process_computer_request(
            action_type="mouse_move",
            parameters={"x": 1, "y": 2},
            confirmation_granted=True,
        )
        assert result.status == "completed"

    def test_orchestrator_without_identity_fails_closed_under_enforcement(self):
        """No identity at all + enforcement ON → denied, never executed."""
        service = _service(PERMISSIONS_ENFORCED=True)

        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=service,
        )
        result = orchestrator.process_computer_request(
            action_type="mouse_move",
            parameters={"x": 1, "y": 2},
            confirmation_granted=True,
        )
        assert result.status == "failed"
        assert "permission" in result.response.lower()


# ---------------------------------------------------------------------------
# 2. Screen-capture permission boundary
# ---------------------------------------------------------------------------


class TestCapturePermissionBoundary:
    def setup_method(self):
        _cleanup_grants()

    def test_capture_denied_without_grant_under_enforcement(self):
        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.capture_and_analyze_screen(user_id=7)
        assert result["success"] is False
        assert "permission" in (result["error"] or "").lower()
        assert result["capture"] is None

    def test_capture_succeeds_with_read_screen_grant(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="read_screen")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.capture_and_analyze_screen(user_id=7)
        assert result["success"] is True
        assert result["capture"] is not None
        assert result["vision"] is None

    def test_capture_allowed_when_enforcement_off(self):
        """PERMISSIONS_ENFORCED=False preserves legacy behavior: capture
        allowed without any grant."""
        service = _service(PERMISSIONS_ENFORCED=False)
        result = service.capture_and_analyze_screen(user_id=7)
        assert result["success"] is True

    def test_capture_fails_closed_without_identity(self):
        """Enforcement ON + no user identity → denied (fail closed)."""
        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.capture_and_analyze_screen()
        assert result["success"] is False
        assert "permission" in (result["error"] or "").lower()

    def test_capture_denial_is_audited(self):
        before = _count_audit("permission_denied")
        service = _service(PERMISSIONS_ENFORCED=True)
        service.capture_and_analyze_screen(user_id=7)
        assert _count_audit("permission_denied") == before + 1


# ---------------------------------------------------------------------------
# 3. Permissions API target-user validation
# ---------------------------------------------------------------------------


class TestPermissionTargetValidation:
    def test_grant_nonexistent_user_404(self, client, auth_headers):
        response = client.post(
            "/api/v1/permissions/99999",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_revoke_nonexistent_user_404(self, client, auth_headers):
        response = client.delete(
            "/api/v1/permissions/99999/click_mouse", headers=auth_headers
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_list_nonexistent_user_404(self, client, auth_headers):
        response = client.get("/api/v1/permissions/99999", headers=auth_headers)
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_no_grant_row_created_for_ghost_user(self, client, auth_headers):
        def _ghost_rows():
            db = SessionLocal()
            try:
                return (
                    db.query(UserPermissionGrant)
                    .filter(UserPermissionGrant.user_id == 99999)
                    .count()
                )
            finally:
                db.close()

        before = _ghost_rows()
        client.post(
            "/api/v1/permissions/99999",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        assert _ghost_rows() == before == 0


# ---------------------------------------------------------------------------
# 4. Admin exemption under enforcement
# ---------------------------------------------------------------------------


class TestAdminExemption:
    def setup_method(self):
        _cleanup_grants()

    def test_admin_exempt_without_any_grant(self):
        """The configured default admin acts with no grant rows at all."""
        from app.models.user import User

        db = SessionLocal()
        try:
            admin_id = db.query(User).filter(User.username == "admin").first().id
            assert (
                db.query(UserPermissionGrant)
                .filter(UserPermissionGrant.user_id == admin_id)
                .count()
                == 0
            )
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.execute_action(
            _action("mouse_move", x=1, y=2), confirmation_granted=True, user_id=admin_id
        )
        assert result.success is True

    def test_admin_exempt_via_api_flow(self, client, auth_headers, monkeypatch):
        """End to end: the admin account's action endpoint call passes the
        permission gate with no grants, reaching the confirmation flow."""
        _enforcement_patches(monkeypatch)
        db = SessionLocal()
        try:
            from app.models.user import User

            admin_id = db.query(User).filter(User.username == "admin").first().id
        finally:
            db.close()

        _cleanup_grants()
        response = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 1, "y": 2}},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["requires_confirmation"] is True
        assert data.get("confirmation_id")

        # Sanity: the admin really had no grants for this to hinge on.
        db = SessionLocal()
        try:
            assert (
                db.query(UserPermissionGrant)
                .filter(UserPermissionGrant.user_id == admin_id)
                .count()
                == 0
            )
        finally:
            db.close()

    def test_non_admin_denied_while_admin_exempt_on_same_service(self):
        from app.models.user import User

        db = SessionLocal()
        try:
            admin_id = db.query(User).filter(User.username == "admin").first().id
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        assert (
            service.execute_action(
                _action("mouse_move", x=1, y=2),
                confirmation_granted=True,
                user_id=admin_id,
            ).success
            is True
        )
        assert (
            service.execute_action(
                _action("mouse_move", x=1, y=2),
                confirmation_granted=True,
                user_id=7,
            ).success
            is False
        )


# ---------------------------------------------------------------------------
# 5. Cross-user grant isolation through the API
# ---------------------------------------------------------------------------


class TestCrossUserIsolation:
    def setup_method(self):
        _cleanup_grants()

    def test_other_users_token_cannot_use_grant(self, client, auth_headers, monkeypatch):
        _enforcement_patches(monkeypatch)

        user_b = _auth_for(client, "iso_user_b", "isopass123")
        user_c = _auth_for(client, "iso_user_c", "isopass123")
        b_id = _real_user_id(client, "iso_user_b", "isopass123")

        # Admin grants only user B.
        response = client.post(
            f"/api/v1/permissions/{b_id}",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK

        # B passes the permission gate → reaches the confirmation flow.
        ok = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 1, "y": 2}},
            headers=user_b,
        )
        assert ok.status_code == status.HTTP_200_OK
        assert ok.json()["requires_confirmation"] is True

        # C has no grant → denied, no confirmation offered.
        denied = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 1, "y": 2}},
            headers=user_c,
        )
        assert denied.status_code == status.HTTP_200_OK
        data = denied.json()
        assert data["success"] is False
        assert "permission" in (data.get("error") or "").lower()
        assert "confirmation_id" not in data


# ---------------------------------------------------------------------------
# 6. Revocation vs a pending confirmation
# ---------------------------------------------------------------------------


class TestRevokeWithPendingConfirmation:
    def setup_method(self):
        _cleanup_grants()

    def test_revoke_while_pending_denies_final_execution(
        self, client, auth_headers, monkeypatch
    ):
        """Grant → confirmation minted → revoke → confirm.

        Policy: the pending record is NOT proactively deleted, but the final
        execution-time permission check is authoritative, so the confirmed
        action must still be denied and audited.
        """
        from app.confirmation.db_models import PendingConfirmation

        _enforcement_patches(monkeypatch)
        actor_id = _real_user_id(client, "revoke_actor", "revpmypass123")
        actor = _auth_for(client, "revoke_actor", "revpmypass123")

        client.post(
            f"/api/v1/permissions/{actor_id}",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        minted = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 3, "y": 4}},
            headers=actor,
        )
        confirmation_id = minted.json()["confirmation_id"]
        assert confirmation_id

        # Revoke while the confirmation is still pending.
        revoked = client.post(
            f"/api/v1/permissions/{actor_id}",
            json={"permission": "click_mouse", "granted": False},
            headers=auth_headers,
        )
        assert revoked.status_code == status.HTTP_200_OK

        before_denied = _count_audit("permission_denied")
        confirmed = client.post(
            f"/api/v1/computer/actions/{confirmation_id}/confirm", headers=actor
        )
        assert confirmed.status_code == status.HTTP_200_OK
        data = confirmed.json()
        assert data["success"] is False
        assert "permission" in (data.get("error") or "").lower()
        assert _count_audit("permission_denied") == before_denied + 1

        # The confirmation itself was consumed (single-use semantics held);
        # the permission layer is what stopped the action.
        db = SessionLocal()
        try:
            record = db.get(PendingConfirmation, confirmation_id)
            assert record is not None
            assert record.status == "consumed"
        finally:
            db.close()

    def test_revoke_before_mint_never_offers_confirmation(
        self, client, auth_headers, monkeypatch
    ):
        """With the grant revoked, the action endpoint refuses before the
        confirmation gate: no confirmation_id is ever issued."""
        _enforcement_patches(monkeypatch)
        actor_id = _real_user_id(client, "deny_actor", "denypass123")
        actor = _auth_for(client, "deny_actor", "denypass123")

        client.post(
            f"/api/v1/permissions/{actor_id}",
            json={"permission": "click_mouse", "granted": False},
            headers=auth_headers,
        )
        response = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 5, "y": 6}},
            headers=actor,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is False
        assert "permission" in (data.get("error") or "").lower()
        assert "confirmation_id" not in data
        assert data["requires_confirmation"] is False


# ---------------------------------------------------------------------------
# 7. Workflow: revoke between step pause and resume
# ---------------------------------------------------------------------------


class TestWorkflowRevokeBeforeResume:
    def setup_method(self):
        _cleanup_grants()

    @staticmethod
    def _executor_with(service: ComputerService):
        from app.workflows.executor import WorkflowExecutor
        from app.workflows.limits import WorkflowLimits
        from app.workflows.verifier import WorkflowVerifier

        registry = ToolRegistry()
        registry.register(ComputerUseTool(computer_service=Mock(wraps=service)))
        return WorkflowExecutor(
            tool_registry=registry,
            computer_service=service,
            verifier=WorkflowVerifier(),
            limits=WorkflowLimits.from_settings(),
        )

    @staticmethod
    def _click_workflow():
        from app.workflows.models import Workflow, WorkflowStep

        workflow = Workflow(goal="Click something", user_id=7)
        step = WorkflowStep(
            description="Click",
            tool_name="computer_use",
            parameters={
                "action_type": "mouse_click",
                "parameters": {
                    "x": 1,
                    "y": 2,
                    "click_type": "left",
                    "double_click": False,
                },
            },
            requires_confirmation=True,
            confirmation_granted=False,
        )
        workflow.steps = [step]
        return workflow, step

    def test_revoke_between_pause_and_resume_denies_execution(self):
        """Pause → grant → revoke → resume: the resumed execution must be
        denied by the authoritative execution-time permission check."""
        from app.workflows.base import WorkflowExecutionError
        from app.workflows.models import WorkflowStatus, WorkflowStepStatus

        service = _service(PERMISSIONS_ENFORCED=True)
        executor = self._executor_with(service)
        workflow, step = self._click_workflow()
        workflow.status = WorkflowStatus.READY

        # Pause at the confirmation gate; nothing executes.
        executor.execute_step(workflow, step)
        assert workflow.status == WorkflowStatus.WAITING_CONFIRMATION
        assert step.confirmation_granted is False

        # Owner confirms; the grant is issued and then revoked before resume.
        step.confirmation_granted = True
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="click_mouse")
            PermissionService.revoke(db, user_id=7, permission="click_mouse")
        finally:
            db.close()

        with pytest.raises(WorkflowExecutionError):
            executor.execute_step(workflow, step)
        assert step.status == WorkflowStepStatus.FAILED
        assert "permission" in (step.error or "").lower()

    def test_grant_between_pause_and_resume_allows_execution(self):
        """Control: pause → grant → resume completes the step."""
        from app.workflows.models import WorkflowStatus, WorkflowStepStatus

        service = _service(PERMISSIONS_ENFORCED=True)
        executor = self._executor_with(service)
        workflow, step = self._click_workflow()
        workflow.status = WorkflowStatus.READY

        executor.execute_step(workflow, step)
        assert workflow.status == WorkflowStatus.WAITING_CONFIRMATION

        step.confirmation_granted = True
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="click_mouse")
        finally:
            db.close()

        executor.execute_step(workflow, step)
        assert step.status == WorkflowStepStatus.COMPLETED
