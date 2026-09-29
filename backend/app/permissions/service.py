"""PermissionService for per-user permission grants (Phase 12C).

Grants are the only source of permission truth under enforcement:
default-deny unless an explicit granted=True row exists. Grant/revoke are
idempotent upserts on (user_id, permission). All mutations are audited via
the existing Phase 12A audit system; events carry identifiers only.
"""

from sqlalchemy.orm import Session

from app.audit.service import AuditService
from app.computer.permissions import ComputerPermission
from app.core.logging import get_logger
from app.permissions.db_models import UserPermissionGrant

logger = get_logger(__name__)

EVENT_PERMISSION_GRANTED = "permission_granted"
EVENT_PERMISSION_REVOKED = "permission_revoked"
EVENT_PERMISSION_DENIED = "permission_denied"

SERVICE_OK = "ok"
SERVICE_UNKNOWN_PERMISSION = "unknown_permission"


def is_known_permission(permission: str) -> bool:
    """Whether the value matches a ComputerPermission identifier.

    Enum-based: the canonical ComputerPermission class in
    app.computer.permissions is the single source of truth. Because that enum
    derives from (str, Enum), a raw permission string compares equal to its
    member, so membership testing against the enum itself validates by value
    without maintaining a parallel list of valid identifiers.
    """
    if isinstance(permission, ComputerPermission):
        return True
    return permission in ComputerPermission


class PermissionService:
    """Manages per-user permission grants."""

    @staticmethod
    def has_grant(db: Session, user_id: int, permission: str) -> bool:
        """Whether the user holds an explicit grant for the permission.

        Default-deny: anything other than a granted=True row is False.
        """
        if not is_known_permission(permission):
            return False
        row = (
            db.query(UserPermissionGrant)
            .filter(
                UserPermissionGrant.user_id == user_id,
                UserPermissionGrant.permission == permission,
            )
            .first()
        )
        return bool(row and row.granted)

    @staticmethod
    def effective_permissions(db: Session, user_id: int) -> set[str]:
        """All permission identifiers currently granted to the user."""
        rows = (
            db.query(UserPermissionGrant)
            .filter(
                UserPermissionGrant.user_id == user_id,
                UserPermissionGrant.granted.is_(True),
            )
            .all()
        )
        return {row.permission for row in rows}

    @staticmethod
    def grant(
        db: Session,
        *,
        user_id: int,
        permission: str,
        granted_by: int | None = None,
    ) -> tuple[str, UserPermissionGrant | None]:
        """Grant a permission (idempotent upsert)."""
        if not is_known_permission(permission):
            return SERVICE_UNKNOWN_PERMISSION, None

        row = (
            db.query(UserPermissionGrant)
            .filter(
                UserPermissionGrant.user_id == user_id,
                UserPermissionGrant.permission == permission,
            )
            .first()
        )
        already_granted = bool(row and row.granted)

        if row is None:
            row = UserPermissionGrant(
                user_id=user_id,
                permission=permission,
                granted=True,
                granted_by=granted_by,
            )
            db.add(row)
        else:
            row.granted = True
            row.granted_by = granted_by
        db.commit()
        db.refresh(row)

        if not already_granted:
            AuditService.record_event_detached(
                EVENT_PERMISSION_GRANTED,
                user_id=user_id,
                resource_type="permission",
                resource_id=permission,
                success=True,
                details={"granted_by": granted_by},
            )
        return SERVICE_OK, row

    @staticmethod
    def revoke(
        db: Session,
        *,
        user_id: int,
        permission: str,
        revoked_by: int | None = None,
    ) -> tuple[str, UserPermissionGrant | None]:
        """Revoke a permission (idempotent upsert to granted=False)."""
        if not is_known_permission(permission):
            return SERVICE_UNKNOWN_PERMISSION, None

        row = (
            db.query(UserPermissionGrant)
            .filter(
                UserPermissionGrant.user_id == user_id,
                UserPermissionGrant.permission == permission,
            )
            .first()
        )
        was_granted = bool(row and row.granted)

        if row is None:
            row = UserPermissionGrant(
                user_id=user_id,
                permission=permission,
                granted=False,
                granted_by=revoked_by,
            )
            db.add(row)
        else:
            row.granted = False
            row.granted_by = revoked_by
        db.commit()
        db.refresh(row)

        if was_granted:
            AuditService.record_event_detached(
                EVENT_PERMISSION_REVOKED,
                user_id=user_id,
                resource_type="permission",
                resource_id=permission,
                success=True,
                details={"revoked_by": revoked_by},
            )
        return SERVICE_OK, row

    @staticmethod
    def list_grants(db: Session, user_id: int) -> list[UserPermissionGrant]:
        """All grant/revoke rows for a user (admin-facing listing)."""
        return (
            db.query(UserPermissionGrant)
            .filter(UserPermissionGrant.user_id == user_id)
            .order_by(UserPermissionGrant.permission.asc())
            .all()
        )
