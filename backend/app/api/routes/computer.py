"""API routes for computer-use (Phase 9 Foundation)."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.computer.base import ComputerConfigurationError
from app.computer.models import ComputerAction
from app.computer.permissions import get_required_permission, get_permission_level
from app.computer.service import ComputerService, ComputerActionResult, get_computer_service
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/computer", tags=["computer"])


def get_computer_service_dependency() -> ComputerService:
    """Dependency for computer service."""
    return get_computer_service()


@router.get("/state", status_code=status.HTTP_200_OK)
async def get_computer_state(
    current_user = Depends(get_current_user),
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
    current_user = Depends(get_current_user),
    computer_service: ComputerService = Depends(get_computer_service_dependency),
) -> dict:
    """Execute a computer action with permission and confirmation checks.

    Args:
        action: Computer action dict with action_type and parameters
        confirmation_granted: Whether confirmation was granted for this action
        current_user: Authenticated user (required)
        computer_service: Computer service instance

    Returns:
        Result of computer action execution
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

        # Validate confirmation_granted
        if not isinstance(confirmation_granted, bool):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="confirmation_granted must be a boolean",
            )

        # Build computer action
        required_permission = get_required_permission(action_type)
        permission_level = get_permission_level(required_permission)

        computer_action = ComputerAction(
            action_type=action_type,
            parameters=parameters,
            permission=required_permission.value,
            confirmation_required=action_type in ["mouse_click", "key_press", "text_input"],
            safety_level=permission_level.value,
        )

        # Execute action
        result = computer_service.execute_action(
            action=computer_action,
            confirmation_granted=confirmation_granted,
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


@router.post("/screen", status_code=status.HTTP_200_OK)
async def capture_screen(
    max_width: int | None = None,
    max_height: int | None = None,
    image_format: str = "png",
    current_user = Depends(get_current_user),
    computer_service: ComputerService = Depends(get_computer_service_dependency),
) -> dict:
    """Capture the current screen.

    Args:
        max_width: Maximum width for captured image (optional)
        max_height: Maximum height for captured image (optional)
        image_format: Image format (default: png)
        current_user: Authenticated user (required)
        computer_service: Computer service instance

    Returns:
        Screen capture result with image data and metadata
    """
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
