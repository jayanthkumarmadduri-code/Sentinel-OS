"""Computer-use service layer for controlled desktop interaction."""

from dataclasses import dataclass
from typing import Any

from app.audit.service import EVENT_COMPUTER_ACTION, AuditService
from app.computer.base import (
    ComputerActionError,
    ComputerConfigurationError,
    ComputerDeviceError,
    ComputerPermissionError,
    ComputerValidationError,
)
from app.computer.input.base import KeyboardControl, MouseControl
from app.computer.input.keyboard import FakeKeyboardControl
from app.computer.input.mouse import FakeMouseControl
from app.computer.models import (
    ComputerAction,
    ComputerActionType,
    MouseClickType,
)
from app.computer.permissions import (
    ComputerPermission,
    ComputerPermissionLevel,
    get_permission_level,
    get_required_permission,
    requires_confirmation,
)
from app.computer.screen.base import ScreenCapture, ScreenCaptureResult
from app.computer.screen.capture import FakeScreenCapture
from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class ComputerActionResult:
    """Result from computer action execution."""
    success: bool
    action_type: str
    data: dict | None = None
    error: str | None = None
    requires_confirmation: bool = False
    confirmation_granted: bool = False


class ComputerService:
    """Service for controlled computer-use operations.

    This service provides a controlled interface for computer interaction
    with explicit permissions, confirmation requirements, and safety limits.
    """

    def __init__(
        self,
        screen_capture: ScreenCapture | None = None,
        mouse_control: MouseControl | None = None,
        keyboard_control: KeyboardControl | None = None,
        settings: Settings | None = None,
    ):
        """Initialize computer service with device abstractions.

        Args:
            screen_capture: Screen capture device (defaults to fake)
            mouse_control: Mouse control device (defaults to fake)
            keyboard_control: Keyboard control device (defaults to fake)
            settings: Application settings (defaults to get_settings())
        """
        self.settings = settings or get_settings()

        # Use fake devices by default for safety
        self.screen_capture = screen_capture or FakeScreenCapture()
        self.mouse_control = mouse_control or FakeMouseControl(
            screen_width=self.settings.COMPUTER_SCREEN_MAX_WIDTH,
            screen_height=self.settings.COMPUTER_SCREEN_MAX_HEIGHT,
        )
        self.keyboard_control = keyboard_control or FakeKeyboardControl()

        # Track action count for limit enforcement
        self._action_count = 0

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "ComputerService":
        """Create computer service from settings.

        Args:
            settings: Application settings (defaults to get_settings())

        Returns:
            Configured ComputerService instance
        """
        app_settings = settings or get_settings()

        # Check if computer-use is enabled
        if not app_settings.COMPUTER_USE_ENABLED:
            raise ComputerConfigurationError("Computer-use is disabled in configuration")

        # Always use fake devices in Phase 9
        return cls(
            screen_capture=FakeScreenCapture(),
            mouse_control=FakeMouseControl(
                screen_width=app_settings.COMPUTER_SCREEN_MAX_WIDTH,
                screen_height=app_settings.COMPUTER_SCREEN_MAX_HEIGHT,
            ),
            keyboard_control=FakeKeyboardControl(),
            settings=app_settings,
        )

    def execute_action(
        self,
        action: ComputerAction,
        confirmation_granted: bool = False,
        user_id: int | None = None,
    ) -> ComputerActionResult:
        """Execute a computer action with permission and confirmation checks.

        Args:
            action: Computer action to execute
            confirmation_granted: Whether confirmation was granted for this action
            user_id: Optional acting user id, recorded in the audit trail

        Returns:
            ComputerActionResult with execution result
        """
        audit_user_id = user_id
        try:
            # Check if computer-use is enabled
            if not self.settings.COMPUTER_USE_ENABLED:
                self._audit(
                    action["action_type"],
                    success=False,
                    user_id=audit_user_id,
                    error="Computer-use is disabled in configuration",
                    confirmation_granted=confirmation_granted,
                )
                return ComputerActionResult(
                    success=False,
                    action_type=action["action_type"],
                    error="Computer-use is disabled in configuration",
                )

            # Check action count limit
            if self._action_count >= self.settings.COMPUTER_MAX_ACTIONS_PER_REQUEST:
                self._audit(
                    action["action_type"],
                    success=False,
                    user_id=audit_user_id,
                    error="Maximum action count limit reached",
                    confirmation_granted=confirmation_granted,
                )
                return ComputerActionResult(
                    success=False,
                    action_type=action["action_type"],
                    error="Maximum action count limit reached",
                )

            # Validate action type
            action_type_str = action["action_type"]
            try:
                action_type = ComputerActionType(action_type_str)
            except ValueError:
                self._audit(
                    action_type_str,
                    success=False,
                    user_id=audit_user_id,
                    error=f"Invalid action type: {action_type_str}",
                    confirmation_granted=confirmation_granted,
                )
                return ComputerActionResult(
                    success=False,
                    action_type=action_type_str,
                    error=f"Invalid action type: {action_type_str}",
                )

            # Check permission (Phase 12C: user-aware; runs BEFORE the
            # confirmation gate so denied actions never create confirmations)
            required_permission = get_required_permission(action_type_str)
            if not self.check_permission(required_permission, user_id=audit_user_id):
                self._audit(
                    action_type_str,
                    success=False,
                    user_id=audit_user_id,
                    error=f"Action requires permission: {required_permission.value}",
                    confirmation_granted=confirmation_granted,
                )
                return ComputerActionResult(
                    success=False,
                    action_type=action_type_str,
                    error=f"Action requires permission: {required_permission.value}",
                )

            # Check confirmation requirement
            confirmation_required = self._requires_confirmation(action_type_str)
            if confirmation_required and not confirmation_granted:
                self._audit(
                    action_type_str,
                    success=False,
                    user_id=audit_user_id,
                    error="Action requires confirmation",
                    confirmation_granted=False,
                    requires_confirmation=True,
                )
                return ComputerActionResult(
                    success=False,
                    action_type=action_type_str,
                    error="Action requires confirmation",
                    requires_confirmation=True,
                    confirmation_granted=False,
                )

            # Execute the action
            result = self._execute_action_impl(action_type, action["parameters"])

            # Increment action count on success
            if result.success:
                self._action_count += 1

            self._audit(
                result.action_type,
                success=result.success,
                user_id=audit_user_id,
                error=result.error,
                confirmation_granted=result.confirmation_granted or confirmation_granted,
                requires_confirmation=result.requires_confirmation,
            )

            return result

        except Exception as exc:
            logger.exception("Computer action execution failed: %s", action_type_str)
            self._audit(
                action.get("action_type", "unknown"),
                success=False,
                user_id=audit_user_id,
                error=f"Action execution failed: {str(exc)}",
                confirmation_granted=confirmation_granted,
            )
            return ComputerActionResult(
                success=False,
                action_type=action.get("action_type", "unknown"),
                error=f"Action execution failed: {str(exc)}",
            )

    def _audit(
        self,
        action_type: str,
        *,
        success: bool,
        user_id: int | None,
        error: str | None = None,
        confirmation_granted: bool = False,
        requires_confirmation: bool = False,
    ) -> None:
        """Record one best-effort audit event for this action outcome."""
        AuditService.record_event_detached(
            EVENT_COMPUTER_ACTION,
            user_id=user_id,
            resource_type="computer_action",
            resource_id=action_type,
            success=success,
            error=error,
            details={
                "confirmation_granted": confirmation_granted,
                "requires_confirmation": requires_confirmation,
            },
        )

    def check_permission(self, permission: ComputerPermission, user_id: int | None = None) -> bool:
        """Check if a permission is granted (public; used by API precheck too).

        Phase 12C behavior:
        - PERMISSIONS_ENFORCED=false (default): preserve the Phase 9-12B
          behavior — all permissions granted while computer-use is enabled.
        - PERMISSIONS_ENFORCED=true: default-deny unless the acting user has
          an explicit grant. The configured default admin account is exempt
          (DEFAULT_ADMIN_USERNAME convention from Phase 12A).

        With enforcement on, a denial is audited here so a single decision
        produces exactly one permission_denied event, whichever caller
        (execute_action or the API route precheck) invokes it.
        """
        if not self.settings.COMPUTER_USE_ENABLED:
            return False

        if not self.settings.PERMISSIONS_ENFORCED:
            return True

        if user_id is None:
            # Enforcement on but no identity: fail closed.
            self._audit_permission_denied(permission, None)
            return False

        # Admin exemption (username-based convention; no role tables).
        from app.database import SessionLocal
        from app.services.auth import AuthService

        db = SessionLocal()
        try:
            user = AuthService.get_user_by_id(db, user_id)
            if user is not None and user.username == self.settings.DEFAULT_ADMIN_USERNAME:
                return True
            from app.permissions.service import PermissionService

            if PermissionService.has_grant(db, user_id, permission.value):
                return True
        finally:
            db.close()

        self._audit_permission_denied(permission, user_id)
        return False

    def _audit_permission_denied(self, permission: ComputerPermission, user_id: int | None) -> None:
        """Record a permission_denied audit event (identifiers only)."""
        from app.audit.service import EVENT_PERMISSION_DENIED

        AuditService.record_event_detached(
            EVENT_PERMISSION_DENIED,
            user_id=user_id,
            resource_type="permission",
            resource_id=permission.value,
            success=False,
            error="Permission not granted to user",
        )

    def _requires_confirmation(self, action_type: str) -> bool:
        """Check if an action requires confirmation based on configuration."""
        # Check configuration-specific confirmation requirements
        if action_type == "mouse_click" and self.settings.COMPUTER_REQUIRE_CONFIRMATION_FOR_CLICK:
            return True
        if action_type == "text_input" and self.settings.COMPUTER_REQUIRE_CONFIRMATION_FOR_TEXT:
            return True
        if action_type == "key_press" and self.settings.COMPUTER_REQUIRE_CONFIRMATION_FOR_KEYPRESS:
            return True

        # Fall back to default confirmation requirements
        return requires_confirmation(action_type)

    def action_requires_confirmation(self, action_type: str) -> bool:
        """Public check used by the API layer to plan confirmations.

        Pure predicate: does not execute anything and does not enforce the
        action-count limit.
        """
        try:
            ComputerActionType(action_type)
        except ValueError:
            return False
        return self._requires_confirmation(action_type)

    def _execute_action_impl(self, action_type: ComputerActionType, parameters: dict) -> ComputerActionResult:
        """Execute the actual action implementation."""
        try:
            if action_type == ComputerActionType.SCREEN_CAPTURE:
                return self._execute_screen_capture(parameters)
            elif action_type == ComputerActionType.MOUSE_MOVE:
                return self._execute_mouse_move(parameters)
            elif action_type == ComputerActionType.MOUSE_CLICK:
                return self._execute_mouse_click(parameters)
            elif action_type == ComputerActionType.KEY_PRESS:
                return self._execute_key_press(parameters)
            elif action_type == ComputerActionType.TEXT_INPUT:
                return self._execute_text_input(parameters)
            else:
                return ComputerActionResult(
                    success=False,
                    action_type=action_type.value,
                    error=f"Unsupported action type: {action_type.value}",
                )

        except ComputerValidationError as exc:
            return ComputerActionResult(
                success=False,
                action_type=action_type.value,
                error=f"Validation failed: {str(exc)}",
            )
        except ComputerDeviceError as exc:
            return ComputerActionResult(
                success=False,
                action_type=action_type.value,
                error=f"Device error: {str(exc)}",
            )
        except Exception as exc:
            return ComputerActionResult(
                success=False,
                action_type=action_type.value,
                error=f"Execution failed: {str(exc)}",
            )

    def _execute_screen_capture(self, parameters: dict) -> ComputerActionResult:
        """Execute screen capture action."""
        max_width = parameters.get("max_width")
        max_height = parameters.get("max_height")
        image_format = parameters.get("image_format", "png")

        # Validate parameters
        if max_width is not None and (not isinstance(max_width, int) or max_width <= 0):
            raise ComputerValidationError("max_width must be a positive integer")

        if max_height is not None and (not isinstance(max_height, int) or max_height <= 0):
            raise ComputerValidationError("max_height must be a positive integer")

        if not isinstance(image_format, str) or not image_format:
            raise ComputerValidationError("image_format must be a non-empty string")

        # Enforce configured limits
        if max_width is not None and max_width > self.settings.COMPUTER_SCREEN_MAX_WIDTH:
            max_width = self.settings.COMPUTER_SCREEN_MAX_WIDTH

        if max_height is not None and max_height > self.settings.COMPUTER_SCREEN_MAX_HEIGHT:
            max_height = self.settings.COMPUTER_SCREEN_MAX_HEIGHT

        # Capture screen
        result = self.screen_capture.capture(
            max_width=max_width,
            max_height=max_height,
            image_format=image_format,
        )

        if not result["success"]:
            raise ComputerDeviceError(result["error"] or "Screen capture failed")

        return ComputerActionResult(
            success=True,
            action_type="screen_capture",
            data={
                "image_data": result["image_data"],
                "width": result["width"],
                "height": result["height"],
                "format": result["format"],
            },
        )

    def _execute_mouse_move(self, parameters: dict) -> ComputerActionResult:
        """Execute mouse move action."""
        x = parameters.get("x")
        y = parameters.get("y")

        # Validate parameters
        if not isinstance(x, int) or not isinstance(y, int):
            raise ComputerValidationError("x and y must be integers")

        if x < 0 or y < 0:
            raise ComputerValidationError("x and y must be non-negative")

        # Move mouse
        success = self.mouse_control.move(x, y)

        if not success:
            raise ComputerDeviceError("Mouse move failed")

        return ComputerActionResult(
            success=True,
            action_type="mouse_move",
            data={"x": x, "y": y},
        )

    def _execute_mouse_click(self, parameters: dict) -> ComputerActionResult:
        """Execute mouse click action."""
        x = parameters.get("x")
        y = parameters.get("y")
        click_type = parameters.get("click_type", "left")
        double_click = parameters.get("double_click", False)

        # Validate parameters
        if not isinstance(x, int) or not isinstance(y, int):
            raise ComputerValidationError("x and y must be integers")

        if x < 0 or y < 0:
            raise ComputerValidationError("x and y must be non-negative")

        if not isinstance(click_type, str) or click_type not in ["left", "right", "middle"]:
            raise ComputerValidationError("click_type must be 'left', 'right', or 'middle'")

        if not isinstance(double_click, bool):
            raise ComputerValidationError("double_click must be a boolean")

        # Click mouse
        success = self.mouse_control.click(x, y, click_type, double_click)

        if not success:
            raise ComputerDeviceError("Mouse click failed")

        return ComputerActionResult(
            success=True,
            action_type="mouse_click",
            data={"x": x, "y": y, "click_type": click_type, "double_click": double_click},
        )

    def _execute_key_press(self, parameters: dict) -> ComputerActionResult:
        """Execute key press action."""
        key = parameters.get("key")

        # Validate parameters
        if not isinstance(key, str) or not key:
            raise ComputerValidationError("key must be a non-empty string")

        # Press key
        success = self.keyboard_control.press_key(key)

        if not success:
            raise ComputerDeviceError("Key press failed")

        return ComputerActionResult(
            success=True,
            action_type="key_press",
            data={"key": key},
        )

    def _execute_text_input(self, parameters: dict) -> ComputerActionResult:
        """Execute text input action."""
        text = parameters.get("text")

        # Validate parameters
        if not isinstance(text, str) or not text:
            raise ComputerValidationError("text must be a non-empty string")

        # Type text
        success = self.keyboard_control.type_text(text)

        if not success:
            raise ComputerDeviceError("Text input failed")

        return ComputerActionResult(
            success=True,
            action_type="text_input",
            data={"text": text},
        )

    def reset_action_count(self) -> None:
        """Reset the action count counter."""
        self._action_count = 0

    def get_action_count(self) -> int:
        """Get the current action count."""
        return self._action_count

    def capture_and_analyze_screen(
        self,
        instruction: str | None = None,
        max_width: int | None = None,
        max_height: int | None = None,
        image_format: str = "png",
        vision_service: Any = None,
        user_id: int | None = None,
    ) -> dict:
        """Capture screen and analyze through VisionService.

        This method integrates screen capture with vision analysis, providing
        the foundation for the future loop: SCREEN CAPTURE → VISION → UNDERSTAND UI.

        Phase 12D: the capture is gated behind the same per-user permission
        check as every other computer action (READ_SCREEN). With enforcement
        on, a missing user identity fails closed; with enforcement off the
        legacy behavior (capture allowed) is preserved.

        Args:
            instruction: Optional instruction for vision analysis
            max_width: Maximum width for captured image
            max_height: Maximum height for captured image
            image_format: Image format for capture
            vision_service: Optional VisionService instance for analysis
            user_id: Optional acting user id for permission enforcement

        Returns:
            Dict with screen capture result and optional vision analysis
        """
        # Phase 12D: permission boundary — no device primitive access without
        # passing the same check_permission path used by execute_action.
        if not self.check_permission(ComputerPermission.READ_SCREEN, user_id=user_id):
            return {
                "success": False,
                "capture": None,
                "vision": None,
                "error": f"Action requires permission: {ComputerPermission.READ_SCREEN.value}",
            }

        # Capture screen
        capture_result = self._execute_screen_capture({
            "max_width": max_width,
            "max_height": max_height,
            "image_format": image_format,
        })

        if not capture_result.success:
            return {
                "success": False,
                "capture": None,
                "vision": None,
                "error": capture_result.error,
            }

        # Prepare result with capture data
        result = {
            "success": True,
            "capture": capture_result.data,
            "vision": None,
            "error": None,
        }

        # Analyze through VisionService if available
        if vision_service and capture_result.data and capture_result.data.get("image_data"):
            try:
                from app.vision.models import ImageInput

                # Convert image format to MIME type
                mime_type_map = {
                    "png": "image/png",
                    "jpeg": "image/jpeg",
                    "jpg": "image/jpeg",
                    "webp": "image/webp",
                }
                mime_type = mime_type_map.get(image_format.lower(), "image/png")

                # Create image input from captured data
                image_input = ImageInput(
                    image_data=capture_result.data["image_data"],
                    mime_type=mime_type,
                    width=capture_result.data.get("width"),
                    height=capture_result.data.get("height"),
                    source="screen_capture",
                )

                # Analyze through vision service
                vision_response = vision_service.analyze_image(
                    image_input=image_input,
                    instruction=instruction,
                )

                result["vision"] = {
                    "observation": vision_response.observation,
                    "provider": vision_response.provider,
                    "model": vision_response.model,
                }

            except Exception as exc:
                # Vision analysis failure should not block screen capture
                logger.warning("Vision analysis failed: %s", exc)
                result["vision_error"] = str(exc)

        return result


class UnavailableComputerService:
    """Dependency fallback that preserves controlled API errors."""

    def execute_action(
        self,
        action: ComputerAction,
        confirmation_granted: bool = False,
        user_id: int | None = None,
    ) -> ComputerActionResult:
        raise ComputerConfigurationError("Computer-use is disabled or not configured")


def get_computer_service() -> ComputerService | UnavailableComputerService:
    """Get computer service instance based on configuration."""
    try:
        return ComputerService.from_settings()
    except ComputerConfigurationError:
        return UnavailableComputerService()
