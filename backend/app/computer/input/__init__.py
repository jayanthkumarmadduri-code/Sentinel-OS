"""Input device abstractions for computer-use subsystem."""

from app.computer.input.base import MouseControl, KeyboardControl
from app.computer.input.mouse import FakeMouseControl
from app.computer.input.keyboard import FakeKeyboardControl

__all__ = [
    "MouseControl",
    "KeyboardControl",
    "FakeMouseControl",
    "FakeKeyboardControl",
]
