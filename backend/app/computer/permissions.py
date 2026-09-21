"""Permission system for computer-use actions."""

from enum import Enum


class ComputerPermission(str, Enum):
    """Individual permissions for computer-use actions."""
    READ_SCREEN = "read_screen"
    MOVE_MOUSE = "move_mouse"
    CLICK_MOUSE = "click_mouse"
    TYPE_TEXT = "type_text"
    PRESS_KEY = "press_key"


class ComputerPermissionLevel(str, Enum):
    """Classification of permission levels."""
    READ_ONLY = "read_only"
    INTERACTIVE = "interactive"
    DESTRUCTIVE = "destructive"


# Map action types to required permissions
ACTION_PERMISSIONS = {
    "screen_capture": ComputerPermission.READ_SCREEN,
    "mouse_move": ComputerPermission.MOVE_MOUSE,
    "mouse_click": ComputerPermission.CLICK_MOUSE,
    "key_press": ComputerPermission.PRESS_KEY,
    "text_input": ComputerPermission.TYPE_TEXT,
}

# Map permissions to permission levels
PERMISSION_LEVELS = {
    ComputerPermission.READ_SCREEN: ComputerPermissionLevel.READ_ONLY,
    ComputerPermission.MOVE_MOUSE: ComputerPermissionLevel.INTERACTIVE,
    ComputerPermission.CLICK_MOUSE: ComputerPermissionLevel.INTERACTIVE,
    ComputerPermission.TYPE_TEXT: ComputerPermissionLevel.INTERACTIVE,
    ComputerPermission.PRESS_KEY: ComputerPermissionLevel.INTERACTIVE,
}

# Default confirmation requirements (can be overridden by config)
DEFAULT_CONFIRMATION_REQUIRED = {
    "screen_capture": False,
    "mouse_move": False,
    "mouse_click": True,
    "key_press": True,
    "text_input": True,
}


def get_required_permission(action_type: str) -> ComputerPermission:
    """Get the required permission for an action type."""
    if action_type not in ACTION_PERMISSIONS:
        raise ValueError(f"Unknown action type: {action_type}")
    return ACTION_PERMISSIONS[action_type]


def get_permission_level(permission: ComputerPermission) -> ComputerPermissionLevel:
    """Get the permission level for a permission."""
    return PERMISSION_LEVELS.get(permission, ComputerPermissionLevel.INTERACTIVE)


def requires_confirmation(action_type: str) -> bool:
    """Check if an action type requires confirmation by default."""
    return DEFAULT_CONFIRMATION_REQUIRED.get(action_type, True)
