"""API routes for per-user permission administration (Phase 12C)."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_admin_user
from app.database import get_db
from app.services.auth import AuthService
from app.models.user import User
from app.permissions import SERVICE_OK, SERVICE_UNKNOWN_PERMISSION, PermissionService
from app.permissions.db_models import UserPermissionGrant
from app.permissions.service import is_known_permission

router = APIRouter(prefix="/permissions", tags=["Permissions"])


class PermissionGrantRequest(BaseModel):
    """Request body for granting or revoking a permission."""

    permission: str = Field(..., min_length=1, max_length=50)
    granted: bool = Field(..., description="True to grant, False to revoke")


class PermissionGrantResponse(BaseModel):
    """A single grant/revoke row (identifiers only; no secrets)."""

    model_config = {"from_attributes": True}

    id: int
    user_id: int
    permission: str
    granted: bool
    granted_by: int | None = None
    created_at: datetime
    updated_at: datetime


class PermissionListResponse(BaseModel):
    """A user's effective permissions and full grant history."""

    user_id: int
    effective_permissions: list[str]
    grants: list[PermissionGrantResponse]


def _require_existing_user(db: Session, user_id: int) -> None:
    """Raise 404 unless the target user exists (Phase 12D hardening).

    Prevents admins from minting grant rows for identities that can never
    authenticate (ghost ids) and from misreading listings as real users.
    """
    if AuthService.get_user_by_id(db, user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User not found: {user_id}",
        )


@router.get("/{user_id}", response_model=PermissionListResponse)
def list_user_permissions(
    user_id: int,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> PermissionListResponse:
    """List a user's effective permissions (admin-only)."""
    _require_existing_user(db, user_id)
    rows = PermissionService.list_grants(db, user_id)
    return PermissionListResponse(
        user_id=user_id,
        effective_permissions=sorted(PermissionService.effective_permissions(db, user_id)),
        grants=[PermissionGrantResponse.model_validate(row) for row in rows],
    )


@router.post("/{user_id}", response_model=PermissionGrantResponse, status_code=status.HTTP_200_OK)
def set_user_permission(
    user_id: int,
    payload: PermissionGrantRequest,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> PermissionGrantResponse:
    """Grant or revoke one permission for a user (admin-only, idempotent)."""
    _require_existing_user(db, user_id)
    if not is_known_permission(payload.permission):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown permission: {payload.permission}",
        )

    if payload.granted:
        result_code, row = PermissionService.grant(
            db,
            user_id=user_id,
            permission=payload.permission,
            granted_by=current_user.id,
        )
    else:
        result_code, row = PermissionService.revoke(
            db,
            user_id=user_id,
            permission=payload.permission,
            revoked_by=current_user.id,
        )

    if result_code != SERVICE_OK or row is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown permission: {payload.permission}",
        )
    return PermissionGrantResponse.model_validate(row)


@router.delete("/{user_id}/{permission}", status_code=status.HTTP_200_OK)
def revoke_user_permission(
    user_id: int,
    permission: str,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> dict:
    """Revoke one permission for a user (admin-only, idempotent)."""
    _require_existing_user(db, user_id)
    if not is_known_permission(permission):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown permission: {permission}",
        )

    result_code, _row = PermissionService.revoke(
        db,
        user_id=user_id,
        permission=permission,
        revoked_by=current_user.id,
    )
    if result_code != SERVICE_OK:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown permission: {permission}",
        )
    return {"success": True, "user_id": user_id, "permission": permission, "granted": False}
