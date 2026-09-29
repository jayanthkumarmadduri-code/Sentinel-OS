"""API routes for computer-use (Phase 9 Foundation; Phase 12B confirmations)."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.computer.base import ComputerConfigurationError
from app.computer.models import ComputerAction
from app.computer.permissions import get_required_permission, get_permission_level
from app.computer.service import ComputerService, ComputerActionResult, get_computer_service
from app.confirmation import (
    CONSUME_EXPIRED,
    CONSUME_NOT_FOUND,
    CONSUME_NOT_PENDING,
    CONSUME_OK,
    CONSUME_WRONG_USER,
    ConfirmationService,
    computer_request_payload,
    compute_request_hash,
)
from app.confirmation.service import RESOURCE_COMPUTER_ACTION
from app.core.config import settings
from app.core.logging import get_logger
from app.database import get_db
from app.models.user import User

logger = get_logger(__name__)

router = APIRouter(prefix="/computer", tags=["computer"])


def get_computer_service_dependency() -> ComputerService:
    """Dependency for computer service."""
    return get_computer_service()


def _parse_snapshot(snapshot_json: str) -> dict:
    """Parse the server-held action snapshot back into an action dict."""
    import json

    try:
        parsed = json.loads(snapshot_json)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored confirmation snapshot is invalid",
        ) from exc
    if not isinstance(parsed, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored confirmation snapshot is invalid",
        )
    return parsed


@router.get("/state", status_code=status.HTTP_200_OK)
async def get_computer_state(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Get the current state of computer-use functionality."""
    return {
        "enabled": settings.COMPUTER_USE_ENABLED,
        "screen_max_width": settings.COMPUTER_SCREEN_MAX_WIDTH,
        "screen_max_height": settings.COMPUTER_SCREEN_MAX_HEIGHT,
        "max_actions_per_request": settings.COMPUTER_MAX_ACTIONS_PER_REQUEST,
        "action_timeout": settings.COMPUTER_ACTION_TIMEOUT,
        "require_confirmation_for_click": settings.COMPUTER_REQUIRE_CONFIRMATION_FOR_CLICK,
        "require_confirmation_for_text": settings.COMPUTER_REQUIRE_CONFIRMATION_FOR_TEXT,
        "require_confirmation_for_keypress": settings.COMPUTER_REQUIRE_CONFIRMATION_FOR_KEYPRESS,
    }


@router.post("/action", status_code=status.HTTP_200_OK)
async def execute_computer_action(
    action: dict,
    confirmation_granted: bool = False,
    current_user: User = Depends(get_current_user),
    computer_service: ComputerService = Depends(get_computer_service_dependency),
    db: Session = Depends(get_db),
) -> dict:
    """Execute a computer action, or create a pending confirmation.

    Phase 12B: the client-supplied ``confirmation_granted`` flag is inert for
    execution. A confirmation-gated action never executes from this endpoint;
    it creates a PendingConfirmation and returns its id. The client then calls
    ``POST /computer/actions/{confirmation_id}/confirm``, and execution uses
    the server-held action snapshot only.
    """
    try:
        # Check if computer-use is enabled
        if not settings.COMPUTER_USE_ENABLED:
            return {
                "success": False,
                "action_type": action.get("action_type", "unknown"),
                "data": None,
                "error": "Computer-use is disabled in configuration",
                "requires_confirmation": False,
                "confirmation_granted": False,
            }

        # Validate action structure
        action_type = action.get("action_type")
        parameters = action.get("parameters", {})

        if not action_type or not isinstance(action_type, str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="action_type is required and must be a string",
            )

        if not isinstance(parameters, dict):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="parameters must be a dictionary",
            )

        # Build the server-side action object
        required_permission = get_required_permission(action_type)
        permission_level = get_permission_level(required_permission)

        computer_action = ComputerAction(
            action_type=action_type,
            parameters=parameters,
            permission=required_permission.value,
            confirmation_required=action_type in ["mouse_click", "key_press", "text_input"],
            safety_level=permission_level.value,
        )

        # Phase 12C: enforce the acting user's permissions BEFORE minting any
        # confirmation. A user without the required permission never receives
        # a pending record; with enforcement on, the check audits the denial.
        if not computer_service.check_permission(required_permission, user_id=current_user.id):
            return {
                "success": False,
                "action_type": action_type,
                "data": None,
                "error": f"Action requires permission: {required_permission.value}",
                "requires_confirmation": False,
                "confirmation_granted": False,
            }

        # Confirmation-gated actions NEVER execute here. Create a pending
        # confirmation bound to this user and this exact request.
        if computer_action["confirmation_required"] or computer_service.action_requires_confirmation(action_type):
            request_hash = compute_request_hash(
                computer_request_payload(action_type, parameters)
            )
            # Unique per pending request so concurrent users never collide.
            record = ConfirmationService.create_pending(
                db,
                user_id=current_user.id,
                resource_type=RESOURCE_COMPUTER_ACTION,
                resource_id=str(uuid4()),
                request_hash=request_hash,
                action_snapshot={
                    "action_type": action_type,
                    "parameters": parameters,
                },
                ttl_seconds=settings.CONFIRMATION_TTL_SECONDS,
            )
            db.commit()
            return {
                "success": False,
                "action_type": action_type,
                "data": None,
                "error": "Action requires confirmation",
                "requires_confirmation": True,
                "confirmation_granted": False,
                "confirmation_id": record.id,
            }

        # Non-gated actions execute as before.
        result = computer_service.execute_action(
            action=computer_action,
            confirmation_granted=True,
            user_id=current_user.id,
        )

        # Return result
        return {
            "success": result.success,
            "action_type": result.action_type,
            "data": result.data,
            "error": result.error,
            "requires_confirmation": result.requires_confirmation,
            "confirmation_granted": result.confirmation_granted,
        }

    except ComputerConfigurationError as exc:
        logger.warning("Computer configuration error: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Computer-use configuration error",
        )
    except ValueError as exc:
        logger.warning("Invalid action parameters: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Computer action execution failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Computer action execution failed",
        )


@router.post("/actions/{confirmation_id}/confirm", status_code=status.HTTP_200_OK)
async def confirm_computer_action(
    confirmation_id: str,
    current_user: User = Depends(get_current_user),
    computer_service: ComputerService = Depends(get_computer_service_dependency),
    db: Session = Depends(get_db),
) -> dict:
    """Confirm and execute a pending computer action.

    The request carries ONLY the confirmation id: the exact action executed is
    the server-held snapshot, bound to this user, hash-checked at creation,
    TTL-limited, and single-use.
    """
    if not settings.COMPUTER_USE_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Computer-use is disabled in configuration",
        )

    result_code, record = ConfirmationService.consume(
        db,
        confirmation_id=confirmation_id,
        user_id=current_user.id,
    )

    if result_code == CONSUME_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Confirmation not found",
        )
    if result_code == CONSUME_WRONG_USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Confirmation belongs to another user",
        )
    if result_code == CONSUME_EXPIRED:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Confirmation expired",
        )
    if result_code == CONSUME_NOT_PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation is not pending",
        )
    if result_code != CONSUME_OK or record is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Confirmation could not be consumed",
        )

    snapshot = _parse_snapshot(record.action_snapshot)
    action_type = snapshot.get("action_type")
    parameters = snapshot.get("parameters", {})

    # Hash was bound at creation; re-verify against the snapshot for defense
    # in depth before executing anything.
    request_hash = compute_request_hash(computer_request_payload(action_type, parameters))
    if request_hash != record.request_hash:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Confirmation snapshot integrity check failed",
        )

    required_permission = get_required_permission(action_type)
    permission_level = get_permission_level(required_permission)
    computer_action = ComputerAction(
        action_type=action_type,
        parameters=parameters,
        permission=required_permission.value,
        confirmation_required=True,
        safety_level=permission_level.value,
    )

    result = computer_service.execute_action(
        action=computer_action,
        confirmation_granted=True,
        user_id=current_user.id,
    )

    return {
        "success": result.success,
        "action_type": result.action_type,
        "data": result.data,
        "error": result.error,
        "requires_confirmation": False,
        "confirmation_granted": True,
        "confirmation_id": confirmation_id,
    }


@router.post("/actions/{confirmation_id}/deny", status_code=status.HTTP_200_OK)
async def deny_computer_action(
    confirmation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Deny a pending computer action. Only the owning user may deny."""
    result_code, _record = ConfirmationService.deny(
        db,
        confirmation_id=confirmation_id,
        user_id=current_user.id,
    )

    if result_code == CONSUME_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Confirmation not found",
        )
    if result_code == CONSUME_WRONG_USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Confirmation belongs to another user",
        )
    if result_code == CONSUME_NOT_PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation is not pending",
        )

    return {
        "success": True,
        "denied": True,
        "confirmation_id": confirmation_id,
    }


@router.post("/screen", status_code=status.HTTP_200_OK)
async def capture_screen(
    max_width: int | None = None,
    max_height: int | None = None,
    image_format: str = "png",
    current_user: User = Depends(get_current_user),
    computer_service: ComputerService = Depends(get_computer_service_dependency),
) -> dict:
    """Capture the current screen (read-only; not confirmation-gated)."""
    try:
        # Check if computer-use is enabled
        if not settings.COMPUTER_USE_ENABLED:
            return {
                "success": False,
                "action_type": "screen_capture",
                "data": None,
                "error": "Computer-use is disabled in configuration",
            }

        # Build screen capture action
        from app.computer.models import ComputerActionType

        computer_action = ComputerAction(
            action_type=ComputerActionType.SCREEN_CAPTURE.value,
            parameters={
                "max_width": max_width,
                "max_height": max_height,
                "image_format": image_format,
            },
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        # Execute action (screen capture doesn't require confirmation)
        result = computer_service.execute_action(
            action=computer_action,
            confirmation_granted=True,  # Auto-grant for screen capture
            user_id=current_user.id,
        )

        # Return result
        return {
            "success": result.success,
            "action_type": result.action_type,
            "data": result.data,
            "error": result.error,
        }

    except ComputerConfigurationError as exc:
        logger.warning("Computer configuration error: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Computer-use configuration error",
        )
    except Exception as exc:
        logger.exception("Screen capture failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Screen capture failed",
        )
