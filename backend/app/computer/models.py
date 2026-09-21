"""Data models for computer-use actions and parameters."""

from enum import Enum
from typing import TypedDict, Literal


class ComputerActionType(str, Enum):
    """Types of computer actions supported by the system."""
    SCREEN_CAPTURE = "screen_capture"
    MOUSE_MOVE = "mouse_move"
    MOUSE_CLICK = "mouse_click"
    KEY_PRESS = "key_press"
    TEXT_INPUT = "text_input"


class MouseClickType(str, Enum):
    """Types of mouse clicks."""
    LEFT = "left"
    RIGHT = "right"
    MIDDLE = "middle"


class ScreenCaptureParams(TypedDict):
    """Parameters for screen capture action."""
    max_width: int | None
    max_height: int | None
    image_format: str | None


class MouseMoveParams(TypedDict):
    """Parameters for mouse move action."""
    x: int
    y: int


class MouseClickParams(TypedDict):
    """Parameters for mouse click action."""
    x: int
    y: int
    click_type: str | None
    double_click: bool | None


class KeyPressParams(TypedDict):
    """Parameters for key press action."""
    key: str


class TextInputParams(TypedDict):
    """Parameters for text input action."""
    text: str


class ComputerAction(TypedDict):
    """Structured computer action with validation metadata."""
    action_type: str
    parameters: dict
    permission: str
    confirmation_required: bool
    safety_level: str
