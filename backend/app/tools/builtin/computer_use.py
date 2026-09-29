"""Computer-use tool for controlled desktop interaction.

This tool provides a controlled interface for computer interaction through
the existing tool registry architecture. It wraps the ComputerService
and exposes computer actions as structured tool operations.
"""

from app.computer.base import ComputerConfigurationError
from app.computer.models import ComputerAction, ComputerActionType
from app.computer.permissions import ComputerPermissionLevel, get_permission_level, get_required_permission
from app.computer.service import ComputerService, ComputerActionResult, get_computer_service
from app.tools.base import Tool, ToolParameter, ToolResult, ToolPermission


class ComputerUseTool:
    """Tool for controlled computer-use operations."""

    name = "computer_use"
    description = "Controlled computer interaction: screen capture, mouse movement, clicking, keyboard input. Requires explicit permissions and may require confirmation."
    parameters: list[ToolParameter] = [
        {
            "name": "action_type",
            "type": "string",
            "description": "Action type: screen_capture, mouse_move, mouse_click, key_press, text_input",
            "required": True,
        },
        {
            "name": "parameters",
            "type": "object",
            "description": "Action-specific parameters (dict with keys like x, y, key, text, click_type, etc.)",
            "required": True,
        },
        {
            "name": "confirmation_granted",
            "type": "boolean",
            "description": "Whether confirmation was granted for this action (default: False)",
            "required": False,
        },
    ]
    # Phase 12C: honest classification — computer interaction is not a
    # "safe computation". Enforcement remains in ComputerService.
    permission = ToolPermission.INTERACTIVE

    # Supported action types
    SUPPORTED_ACTIONS = {
        "screen_capture",
        "mouse_move",
        "mouse_click",
        "key_press",
        "text_input",
    }

    def __init__(self, computer_service: ComputerService | None = None):
        """Initialize computer-use tool.

        Args:
            computer_service: Computer service instance (defaults to get_computer_service())
        """
        self.computer_service = computer_service or get_computer_service()

        # Track if computer-use is actually available
        from app.computer.service import UnavailableComputerService
        self.is_available = not isinstance(self.computer_service, UnavailableComputerService)

    def execute(self, **kwargs) -> ToolResult:
        """Execute a computer-use action through the tool interface."""
        try:
            # Extract parameters
            action_type = kwargs.get("action_type")
            parameters = kwargs.get("parameters", {})
            confirmation_granted = kwargs.get("confirmation_granted", False)

            # Validate action_type
            if not action_type or not isinstance(action_type, str):
                return ToolResult(
                    success=False,
                    error="action_type is required and must be a string",
                )

            action_type = action_type.strip().lower()

            if action_type not in self.SUPPORTED_ACTIONS:
                return ToolResult(
                    success=False,
                    error=f"Invalid action_type '{action_type}'. Supported: {', '.join(sorted(self.SUPPORTED_ACTIONS))}",
                )

            # Validate parameters is a dict
            if not isinstance(parameters, dict):
                return ToolResult(
                    success=False,
                    error="parameters must be a dictionary",
                )

            # Validate confirmation_granted is a boolean
            if not isinstance(confirmation_granted, bool):
                return ToolResult(
                    success=False,
                    error="confirmation_granted must be a boolean",
                )

            # Check if computer-use is available
            if not self.is_available:
                return ToolResult(
                    success=False,
                    error="Computer service is not available or computer-use is disabled",
                )

            # Build computer action
            computer_action = self._build_computer_action(action_type, parameters)

            # Execute through computer service
            result = self.computer_service.execute_action(
                action=computer_action,
                confirmation_granted=confirmation_granted,
            )

            # Convert computer action result to tool result
            return self._convert_to_tool_result(result)

        except ComputerConfigurationError as exc:
            return ToolResult(
                success=False,
                error=f"Computer-use configuration error: {str(exc)}",
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Computer-use execution failed: {str(exc)}",
            )

    def _build_computer_action(self, action_type: str, parameters: dict) -> ComputerAction:
        """Build a ComputerAction from tool parameters."""
        # Get required permission
        try:
            required_permission = get_required_permission(action_type)
        except ValueError:
            required_permission = "interactive"

        # Get permission level
        try:
            permission_level = get_permission_level(required_permission)
        except Exception:
            permission_level = ComputerPermissionLevel.INTERACTIVE

        # Check if confirmation is required
        requires_confirmation = action_type in ["mouse_click", "key_press", "text_input"]

        return ComputerAction(
            action_type=action_type,
            parameters=parameters,
            permission=required_permission.value,
            confirmation_required=requires_confirmation,
            safety_level=permission_level.value,
        )

    def _convert_to_tool_result(self, result: ComputerActionResult) -> ToolResult:
        """Convert ComputerActionResult to ToolResult."""
        if result.success:
            return ToolResult(
                success=True,
                data={
                    "action_type": result.action_type,
                    "result": result.data,
                    "requires_confirmation": result.requires_confirmation,
                    "confirmation_granted": result.confirmation_granted,
                },
            )
        else:
            return ToolResult(
                success=False,
                error=result.error or "Computer action failed",
            )
