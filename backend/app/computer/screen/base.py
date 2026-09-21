"""Base abstractions for screen capture."""

from typing import Protocol, TypedDict, runtime_checkable


class ScreenCaptureError(Exception):
    """Raised when screen capture fails."""
    pass


class ScreenCaptureResult(TypedDict):
    """Result from screen capture operation."""
    success: bool
    image_data: bytes | None
    width: int | None
    height: int | None
    format: str | None
    error: str | None


@runtime_checkable
class ScreenCapture(Protocol):
    """Protocol for screen capture devices."""

    def capture(
        self,
        max_width: int | None = None,
        max_height: int | None = None,
        image_format: str = "png",
    ) -> ScreenCaptureResult:
        """Capture the current screen.

        Args:
            max_width: Maximum width for the captured image (None = no limit)
            max_height: Maximum height for the captured image (None = no limit)
            image_format: Image format (e.g., "png", "jpeg")

        Returns:
            ScreenCaptureResult with image data and metadata
        """
        ...
