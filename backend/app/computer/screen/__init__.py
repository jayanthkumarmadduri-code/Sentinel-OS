"""Screen capture abstraction for computer-use subsystem."""

from app.computer.screen.base import ScreenCaptureError, ScreenCaptureResult
from app.computer.screen.capture import ScreenCapture, FakeScreenCapture

__all__ = [
    "ScreenCaptureError",
    "ScreenCaptureResult",
    "ScreenCapture",
    "FakeScreenCapture",
]
