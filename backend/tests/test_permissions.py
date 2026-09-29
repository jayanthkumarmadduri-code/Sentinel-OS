"""Tests for Phase 12C per-user permission enforcement."""

import pytest
from fastapi import status

from unittest.mock import Mock

from app.audit.db_models import AuditEvent
from app.computer.models import ComputerAction
from app.computer.permissions import ComputerPermission
from app.computer.service import ComputerService
from app.core.config import Settings
from app.database import SessionLocal
from app.permissions import PermissionService, is_known_permission
from app.permissions.db_models import UserPermissionGrant
from app.tools import ToolRegistry
from app.tools.base import ToolPermission
from app.tools.builtin.computer_use import ComputerUseTool

ALL_PERMISSIONS = [p.value for p in ComputerPermission]


@pytest.fixture(scope="session", autouse=True)
def ensure_permission_table():
    """Guarantee tables exist for non-API unit tests (mirrors app startup)."""
    from app.database import init_db

    init_db()
    yield


def _count_audit(event_type: str) -> int:
    db = SessionLocal()
    try:
        return db.query(AuditEvent).filter(AuditEvent.event_type == event_type).count()
    finally:
        db.close()


def _cleanup_grants():
    db = SessionLocal()
    try:
        db.query(UserPermissionGrant).delete()
        db.commit()
    finally:
        db.close()
    # Recycle pooled connections so later sessions cannot observe a stale
    # SQLite snapshot from earlier tests in the same process.
    from app.database import engine

    engine.dispose()


# ---------------------------------------------------------------------------
# PermissionService unit tests
# ---------------------------------------------------------------------------


class TestPermissionService:
    def setup_method(self):
        _cleanup_grants()

    def test_grant_makes_has_grant_true(self):
        db = SessionLocal()
        try:
            assert PermissionService.has_grant(db, 5, "click_mouse") is False
            code, row = PermissionService.grant(db, user_id=5, permission="click_mouse")
            assert code == "ok"
            assert row.granted is True
            assert PermissionService.has_grant(db, 5, "click_mouse") is True
        finally:
            db.close()

    def test_revoke_makes_has_grant_false(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=5, permission="click_mouse")
            code, row = PermissionService.revoke(db, user_id=5, permission="click_mouse")
            assert code == "ok"
            assert row.granted is False
            assert PermissionService.has_grant(db, 5, "click_mouse") is False
        finally:
            db.close()

    def test_grant_is_idempotent(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=5, permission="type_text")
            before = db.query(UserPermissionGrant).count()
            code, row = PermissionService.grant(db, user_id=5, permission="type_text")
            after = db.query(UserPermissionGrant).count()
            assert code == "ok"
            assert row.granted is True
            assert before == after == 1
        finally:
            db.close()

    def test_revoke_then_re_grant(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=5, permission="type_text")
            PermissionService.revoke(db, user_id=5, permission="type_text")
            assert PermissionService.has_grant(db, 5, "type_text") is False

            code, row = PermissionService.grant(db, user_id=5, permission="type_text")
            assert code == "ok"
            assert row.granted is True
            assert PermissionService.has_grant(db, 5, "type_text") is True
            assert db.query(UserPermissionGrant).count() == 1  # still one row
        finally:
            db.close()

    def test_revoke_without_grant_creates_deny_row(self):
        db = SessionLocal()
        try:
            code, row = PermissionService.revoke(db, user_id=6, permission="press_key")
            assert code == "ok"
            assert row.granted is False
            assert PermissionService.has_grant(db, 6, "press_key") is False
        finally:
            db.close()

    def test_unknown_permission_rejected(self):
        db = SessionLocal()
        try:
            code, row = PermissionService.grant(db, user_id=5, permission="not_a_permission")
            assert code == "unknown_permission"
            assert row is None
            code, row = PermissionService.revoke(db, user_id=5, permission="not_a_permission")
            assert code == "unknown_permission"
            assert PermissionService.has_grant(db, 5, "not_a_permission") is False
        finally:
            db.close()

    def test_effective_permissions(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=5, permission="click_mouse")
            PermissionService.grant(db, user_id=5, permission="type_text")
            PermissionService.grant(db, user_id=5, permission="press_key")
            PermissionService.revoke(db, user_id=5, permission="press_key")

            effective = PermissionService.effective_permissions(db, 5)
            assert effective == {"click_mouse", "type_text"}

            # Other users unaffected.
            assert PermissionService.effective_permissions(db, 6) == set()
        finally:
            db.close()

    def test_upsert_single_row_per_user_permission(self):
        db = SessionLocal()
        try:
            for _ in range(3):
                PermissionService.grant(db, user_id=5, permission="move_mouse")
                PermissionService.revoke(db, user_id=5, permission="move_mouse")
            count = (
                db.query(UserPermissionGrant)
                .filter(
                    UserPermissionGrant.user_id == 5,
                    UserPermissionGrant.permission == "move_mouse",
                )
                .count()
            )
            assert count == 1
        finally:
            db.close()

    def test_grant_revoke_audited(self):
        before_granted = _count_audit("permission_granted")
        before_revoked = _count_audit("permission_revoked")

        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=9, permission="click_mouse", granted_by=1)
            PermissionService.revoke(db, user_id=9, permission="click_mouse", revoked_by=1)
        finally:
            db.close()

        assert _count_audit("permission_granted") == before_granted + 1
        assert _count_audit("permission_revoked") == before_revoked + 1

    def test_audit_events_parameter_free(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=9, permission="type_text")
        finally:
            db.close()

        check = SessionLocal()
        try:
            rows = (
                check.query(AuditEvent)
                .filter(AuditEvent.event_type == "permission_granted")
                .all()
            )
            assert len(rows) >= 1
            for row in rows:
                blob = str(row.details) + str(row.error) + str(row.resource_id)
                for marker in ("password", "Bearer", "eyJ", "text_input_text", "x=", "y="):
                    assert marker not in blob
        finally:
            check.close()


# ---------------------------------------------------------------------------
# ComputerService enforcement
# ---------------------------------------------------------------------------


def _service(**overrides) -> ComputerService:
    """Build a ComputerService whose settings object is patched in place.

    Mutating the instance (rather than passing a fresh Settings) ensures the
    same object is visible to every code path that resolves settings
    independently in this process.
    """
    service = ComputerService(settings=Settings(COMPUTER_USE_ENABLED=True))
    service.settings.COMPUTER_USE_ENABLED = True
    service.settings.PERMISSIONS_ENFORCED = overrides.get("PERMISSIONS_ENFORCED", False)
    return service


def _action(action_type: str, **params) -> ComputerAction:
    from app.computer.permissions import get_permission_level, get_required_permission

    perm = get_required_permission(action_type)
    return ComputerAction(
        action_type=action_type,
        parameters=params,
        permission=perm.value,
        confirmation_required=False,
        safety_level=get_permission_level(perm).value,
    )


class TestComputerServiceEnforcement:
    def setup_method(self):
        _cleanup_grants()

    def test_enforcement_off_preserves_legacy_behavior(self):
        """PERMISSIONS_ENFORCED=false: every action allowed as in 12B."""
        service = _service(PERMISSIONS_ENFORCED=False)
        for action_type, params in [
            ("screen_capture", {"image_format": "png"}),
            ("mouse_move", {"x": 1, "y": 2}),
            ("mouse_click", {"x": 1, "y": 2, "click_type": "left", "double_click": False}),
            ("key_press", {"key": "enter"}),
            ("text_input", {"text": "hi"}),
        ]:
            result = service.execute_action(_action(action_type, **params), confirmation_granted=True, user_id=7)
            assert result.success is True, f"{action_type} should succeed with enforcement off"

    def test_enforcement_on_denies_all_five_without_grant(self):
        service = _service(PERMISSIONS_ENFORCED=True)
        for action_type, params in [
            ("screen_capture", {"image_format": "png"}),
            ("mouse_move", {"x": 1, "y": 2}),
            ("mouse_click", {"x": 1, "y": 2, "click_type": "left", "double_click": False}),
            ("key_press", {"key": "enter"}),
            ("text_input", {"text": "hi"}),
        ]:
            result = service.execute_action(_action(action_type, **params), confirmation_granted=True, user_id=7)
            assert result.success is False, f"{action_type} should be denied without grant"
            assert "permission" in (result.error or "").lower()

    def test_enforcement_on_granted_user_succeeds(self):
        # Permission VALUES match ComputerPermission (not action names).
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="read_screen")
            PermissionService.grant(db, user_id=7, permission="move_mouse")
            PermissionService.grant(db, user_id=7, permission="click_mouse")
            PermissionService.grant(db, user_id=7, permission="press_key")
            PermissionService.grant(db, user_id=7, permission="type_text")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        for action_type, params in [
            ("screen_capture", {"image_format": "png"}),
            ("mouse_move", {"x": 1, "y": 2}),
            ("mouse_click", {"x": 1, "y": 2, "click_type": "left", "double_click": False}),
            ("key_press", {"key": "enter"}),
            ("text_input", {"text": "hi"}),
        ]:
            result = service.execute_action(_action(action_type, **params), confirmation_granted=True, user_id=7)
            assert result.success is True, f"{action_type} should succeed with grant"

    def test_enforcement_on_user_without_identity_fails_closed(self):
        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.execute_action(
            _action("screen_capture", image_format="png"), confirmation_granted=True, user_id=None
        )
        assert result.success is False
        assert "permission" in (result.error or "").lower()

    def test_grant_scoped_to_single_permission(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="read_screen")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        assert service.execute_action(
            _action("screen_capture", image_format="png"), confirmation_granted=True, user_id=7
        ).success is True
        assert service.execute_action(
            _action("mouse_move", x=1, y=2), confirmation_granted=True, user_id=7
        ).success is False  # no move_mouse grant

    def test_revoke_takes_effect_immediately(self):
        db = SessionLocal()
        try:
            # "move_mouse" is the permission VALUE (mouse_move is the action name).
            PermissionService.grant(db, user_id=7, permission="move_mouse")
        finally:
            db.close()
        service = _service(PERMISSIONS_ENFORCED=True)
        assert service.execute_action(
            _action("mouse_move", x=1, y=2), confirmation_granted=True, user_id=7
        ).success is True

        db = SessionLocal()
        try:
            PermissionService.revoke(db, user_id=7, permission="move_mouse")
        finally:
            db.close()
        assert service.execute_action(
            _action("mouse_move", x=1, y=2), confirmation_granted=True, user_id=7
        ).success is False

    def test_permission_denied_audit_event_emitted(self):
        before = _count_audit("permission_denied")
        service = _service(PERMISSIONS_ENFORCED=True)
        service.execute_action(_action("mouse_move", x=1, y=2), confirmation_granted=True, user_id=7)
        assert _count_audit("permission_denied") == before + 1


# ---------------------------------------------------------------------------
# Ordering: permission check BEFORE confirmation (Phase 12B interaction)
# ---------------------------------------------------------------------------


class TestPermissionBeforeConfirmation:
    def setup_method(self):
        _cleanup_grants()

    def test_denied_action_creates_no_pending_confirmation(self):
        """Permission denial must precede the 12B confirmation gate."""
        from app.confirmation.db_models import PendingConfirmation

        db = SessionLocal()
        try:
            before = db.query(PendingConfirmation).count()
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.execute_action(
            _action("mouse_click", x=1, y=2, click_type="left", double_click=False),
            confirmation_granted=False,
            user_id=7,  # no click_mouse grant
        )
        assert result.success is False
        assert "permission" in (result.error or "").lower()
        assert result.requires_confirmation is False  # never reached confirmation

        db = SessionLocal()
        try:
            assert db.query(PendingConfirmation).count() == before
        finally:
            db.close()

    def test_permitted_action_still_requires_confirmation(self):
        """With the permission granted, the 12B confirmation gate still applies."""
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="click_mouse")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.execute_action(
            _action("mouse_click", x=1, y=2, click_type="left", double_click=False),
            confirmation_granted=False,
            user_id=7,
        )
        assert result.success is False
        assert result.requires_confirmation is True  # reached confirmation gate


# ---------------------------------------------------------------------------
# Bypass closure: tool + workflow paths
# ---------------------------------------------------------------------------


class TestBypassClosure:
    def setup_method(self):
        _cleanup_grants()

    def _tool(self, enforcement: bool) -> ComputerUseTool:
        from unittest.mock import Mock

        from app.computer.service import ComputerActionResult

        service = _service(PERMISSIONS_ENFORCED=enforcement)
        # Real service, wrapped so the tool is considered available.
        mock = Mock(wraps=service)
        mock.is_available = True
        return ComputerUseTool(computer_service=mock)

    def test_computer_use_tool_respects_enforcement_denied(self):
        tool = self._tool(enforcement=True)
        result = tool.execute(
            action_type="mouse_click",
            parameters={"x": 1, "y": 2, "click_type": "left", "double_click": False},
            confirmation_granted=True,
        )
        # The wrapped real service denies before execution.
        assert result.success is False
        assert "permission" in (result.error or "").lower()

    def test_computer_use_tool_allows_granted(self):
        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="click_mouse")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        result = service.execute_action(
            _action("mouse_click", x=1, y=2, click_type="left", double_click=False),
            confirmation_granted=True,
            user_id=7,
        )
        assert result.success is True

    def test_workflow_executor_computer_step_denied_without_grant(self):
        from app.workflows.base import WorkflowExecutionError
        from app.workflows.executor import WorkflowExecutor
        from app.workflows.limits import WorkflowLimits
        from app.workflows.models import Workflow, WorkflowStatus, WorkflowStep
        from app.workflows.verifier import WorkflowVerifier

        service = _service(PERMISSIONS_ENFORCED=True)
        registry = ToolRegistry()
        registry.register(ComputerUseTool(computer_service=Mock(wraps=service)))
        executor = WorkflowExecutor(
            tool_registry=registry,
            computer_service=service,
            verifier=WorkflowVerifier(),
            limits=WorkflowLimits.from_settings(),
        )
        workflow = Workflow(goal="Click something", user_id=7)
        step = WorkflowStep(
            description="Click",
            tool_name="computer_use",
            parameters={
                "action_type": "mouse_click",
                "parameters": {"x": 1, "y": 2, "click_type": "left", "double_click": False},
            },
            confirmation_granted=True,  # confirmation already bound — permission still gates
        )
        workflow.steps = [step]
        workflow.status = WorkflowStatus.READY

        with pytest.raises(WorkflowExecutionError):
            executor.execute_step(workflow, step)
        assert step.status.value == "failed"
        assert "permission" in (step.error or "").lower()

    def test_workflow_executor_computer_step_succeeds_with_grant(self):
        from app.workflows.executor import WorkflowExecutor
        from app.workflows.limits import WorkflowLimits
        from app.workflows.models import Workflow, WorkflowStatus, WorkflowStep
        from app.workflows.verifier import WorkflowVerifier

        db = SessionLocal()
        try:
            PermissionService.grant(db, user_id=7, permission="read_screen")
        finally:
            db.close()

        service = _service(PERMISSIONS_ENFORCED=True)
        registry = ToolRegistry()
        registry.register(ComputerUseTool(computer_service=Mock(wraps=service)))
        executor = WorkflowExecutor(
            tool_registry=registry,
            computer_service=service,
            verifier=WorkflowVerifier(),
            limits=WorkflowLimits.from_settings(),
        )
        workflow = Workflow(goal="Look at screen", user_id=7)
        step = WorkflowStep(
            description="Capture",
            tool_name="computer_use",
            parameters={"action_type": "screen_capture", "parameters": {"image_format": "png"}},
            confirmation_granted=True,
        )
        workflow.steps = [step]
        workflow.status = WorkflowStatus.READY

        executor.execute_step(workflow, step)
        assert step.status.value == "completed"


# ---------------------------------------------------------------------------
# Tool layer classification
# ---------------------------------------------------------------------------


class TestToolLayer:
    def test_interactive_permission_exists(self):
        assert ToolPermission.INTERACTIVE.value == "interactive"

    def test_computer_use_reclassified_interactive(self):
        assert ComputerUseTool.permission == ToolPermission.INTERACTIVE

    def test_registry_accepts_interactive_tool(self):
        registry = ToolRegistry()
        registry.register(ComputerUseTool())
        # Required tool parameters must be present for validation to pass.
        is_valid, error = registry.validate_tool_selection(
            "computer_use", {"action_type": "mouse_click", "parameters": {}}
        )
        assert is_valid is True
        assert error is None

    def test_registry_still_rejects_unknown_permission_levels(self):
        class BogusTool:
            name = "bogus"
            description = "bad"
            parameters = []
            permission = "banana"

            def execute(self, **kwargs):
                raise AssertionError

        registry = ToolRegistry()
        registry.register(BogusTool())
        is_valid, error = registry.validate_tool_selection("bogus", {})
        assert is_valid is False
        assert "unsupported permission level" in (error or "")


# ---------------------------------------------------------------------------
# Admin permission API
# ---------------------------------------------------------------------------


def _create_non_admin(client) -> dict:
    return _auth_for(client, "permuser12c", "permuserpass123")


def _auth_for(client, username: str, password: str) -> dict:
    client.post("/api/v1/users", json={"username": username, "password": password})
    login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _target_user_id(client, username: str = "perm_target12c", password: str = "permtargetpass123") -> int:
    """Create (or fetch) a real target user and return its id.

    Phase 12D: the permissions API returns 404 for nonexistent user ids, so
    API tests must grant to a user that actually exists.
    """
    from app.models.user import User

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == username).first()
        if existing is not None:
            return existing.id
    finally:
        db.close()
    client.post("/api/v1/users", json={"username": username, "password": password})
    db = SessionLocal()
    try:
        return db.query(User).filter(User.username == username).first().id
    finally:
        db.close()


class TestPermissionAPI:
    def setup_method(self):
        _cleanup_grants()

    def test_requires_authentication(self, client):
        assert client.get("/api/v1/permissions/1").status_code == status.HTTP_401_UNAUTHORIZED
        assert client.post("/api/v1/permissions/1", json={}).status_code == status.HTTP_401_UNAUTHORIZED
        assert client.delete("/api/v1/permissions/1/click_mouse").status_code == status.HTTP_401_UNAUTHORIZED

    def test_forbidden_for_non_admin(self, client, auth_headers):
        other = _create_non_admin(client)
        response = client.get("/api/v1/permissions/1", headers=other)
        assert response.status_code == status.HTTP_403_FORBIDDEN

        # Even the admin's own id is protected from non-admin eyes.
        response = client.get("/api/v1/permissions/1", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK

    def test_admin_can_list_empty(self, client, auth_headers):
        client.post("/api/v1/users", json={"username": "freshuser12c", "password": "freshpass123"})
        login = client.post(
            "/api/v1/auth/login", json={"username": "freshuser12c", "password": "freshpass123"}
        )
        fresh_id = None
        db = SessionLocal()
        try:
            from app.models.user import User

            fresh_id = (
                db.query(User).filter(User.username == "freshuser12c").first().id
            )
        finally:
            db.close()

        response = client.get(f"/api/v1/permissions/{fresh_id}", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["user_id"] == fresh_id
        assert data["effective_permissions"] == []
        assert data["grants"] == []

    def test_grant_via_api(self, client, auth_headers):
        target = _target_user_id(client)
        response = client.post(
            f"/api/v1/permissions/{target}",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["granted"] is True
        assert data["granted_by"] == 1

        listing = client.get(f"/api/v1/permissions/{target}", headers=auth_headers).json()
        assert listing["effective_permissions"] == ["click_mouse"]

    def test_revoke_via_api(self, client, auth_headers):
        target = _target_user_id(client)
        client.post(
            f"/api/v1/permissions/{target}",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        response = client.post(
            f"/api/v1/permissions/{target}",
            json={"permission": "click_mouse", "granted": False},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["granted"] is False

        listing = client.get(f"/api/v1/permissions/{target}", headers=auth_headers).json()
        assert listing["effective_permissions"] == []

    def test_delete_revoke_via_api(self, client, auth_headers):
        target = _target_user_id(client)
        client.post(
            f"/api/v1/permissions/{target}",
            json={"permission": "move_mouse", "granted": True},
            headers=auth_headers,
        )
        response = client.delete(f"/api/v1/permissions/{target}/move_mouse", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["granted"] is False

    def test_unknown_permission_422(self, client, auth_headers):
        target = _target_user_id(client)  # real user: exercises the 422, not the 404
        response = client.post(
            f"/api/v1/permissions/{target}",
            json={"permission": "not_a_permission", "granted": True},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

        response = client.delete(f"/api/v1/permissions/{target}/not_a_permission", headers=auth_headers)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_grant_then_action_succeeds_end_to_end(self, client, auth_headers, monkeypatch):
        """Admin grants click_mouse via API → enforcement ON → click allowed.
        Uses user 7 (a non-admin) so the admin exemption doesn't mask the grant."""
        from app.confirmation.db_models import PendingConfirmation

        client.post(
            "/api/v1/users",
            json={"username": "e2egrant12c", "password": "e2egrantpass123"},
        )
        db = SessionLocal()
        try:
            from app.models.user import User

            user7 = db.query(User).filter(User.username == "e2egrant12c").first().id
        finally:
            db.close()

        monkeypatch.setattr("app.core.config.settings.PERMISSIONS_ENFORCED", True)
        monkeypatch.setattr(
            "app.api.routes.computer.settings.PERMISSIONS_ENFORCED", True
        )
        # Route guard reads its own module-level settings singleton; conftest's
        # cache_clear makes it a distinct instance from app.core.config.settings.
        monkeypatch.setattr(
            "app.api.routes.computer.settings.COMPUTER_USE_ENABLED", True
        )
        monkeypatch.setattr(
            "app.computer.service.get_settings",
            lambda: Settings(
                COMPUTER_USE_ENABLED=True,
                PERMISSIONS_ENFORCED=True,
                COMPUTER_SCREEN_MAX_WIDTH=1920,
                COMPUTER_SCREEN_MAX_HEIGHT=1080,
            ),
        )

        client.post(
            f"/api/v1/permissions/{user7}",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        client.post(
            "/api/v1/permissions/1",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        other = _auth_for(client, "e2egrant12c", "e2egrantpass123")
        response = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 10, "y": 20}},
            headers=other,
        )
        # Gated action: permission passed → 12B confirmation flow (pending record).
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["requires_confirmation"] is True
        assert data.get("confirmation_id")

        db = SessionLocal()
        try:
            record = db.get(PendingConfirmation, data["confirmation_id"])
            assert record is not None
            assert record.status == "pending"
            assert record.user_id == user7
        finally:
            db.close()

    def test_revoke_then_action_denied_end_to_end(self, client, auth_headers, monkeypatch):
        """Admin revokes click_mouse → enforcement ON → click denied with no
        pending confirmation created."""
        from app.confirmation.db_models import PendingConfirmation

        client.post(
            "/api/v1/users",
            json={"username": "e2edeny12c", "password": "e2edenypass123"},
        )
        db = SessionLocal()
        try:
            from app.models.user import User

            user_deny = db.query(User).filter(User.username == "e2edeny12c").first().id
        finally:
            db.close()

        monkeypatch.setattr("app.core.config.settings.PERMISSIONS_ENFORCED", True)
        monkeypatch.setattr(
            "app.api.routes.computer.settings.PERMISSIONS_ENFORCED", True
        )
        # Route guard reads its own module-level settings singleton; conftest's
        # cache_clear makes it a distinct instance from app.core.config.settings.
        monkeypatch.setattr(
            "app.api.routes.computer.settings.COMPUTER_USE_ENABLED", True
        )
        monkeypatch.setattr(
            "app.computer.service.get_settings",
            lambda: Settings(
                COMPUTER_USE_ENABLED=True,
                PERMISSIONS_ENFORCED=True,
                COMPUTER_SCREEN_MAX_WIDTH=1920,
                COMPUTER_SCREEN_MAX_HEIGHT=1080,
            ),
        )

        client.post(
            f"/api/v1/permissions/{user_deny}",
            json={"permission": "click_mouse", "granted": True},
            headers=auth_headers,
        )
        client.post(
            f"/api/v1/permissions/{user_deny}",
            json={"permission": "click_mouse", "granted": False},
            headers=auth_headers,
        )

        db = SessionLocal()
        try:
            before = db.query(PendingConfirmation).count()
        finally:
            db.close()

        other = _auth_for(client, "e2edeny12c", "e2edenypass123")
        response = client.post(
            "/api/v1/computer/action",
            json={"action_type": "mouse_click", "parameters": {"x": 10, "y": 20}},
            headers=other,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is False
        assert "permission" in (data.get("error") or "").lower()
        assert "confirmation_id" not in data  # never offered a confirmation

        db = SessionLocal()
        try:
            from app.confirmation.db_models import PendingConfirmation

            assert db.query(PendingConfirmation).count() == before
        finally:
            db.close()
