"""Screen capture implementations."""

from app.computer.screen.base import ScreenCapture, ScreenCaptureError, ScreenCaptureResult


class FakeScreenCapture:
    """Fake screen capture for testing - returns synthetic image data."""

    def capture(
        self,
        max_width: int | None = None,
        max_height: int | None = None,
        image_format: str = "png",
    ) -> ScreenCaptureResult:
        """Capture a fake screen for testing purposes.

        Returns synthetic image data that simulates a screen capture
        without actually capturing the real screen.
        """
        try:
            # Validate parameters
            if max_width is not None and max_width <= 0:
                return ScreenCaptureResult(
                    success=False,
                    image_data=None,
                    width=None,
                    height=None,
                    format=None,
                    error="max_width must be positive",
                )

            if max_height is not None and max_height <= 0:
                return ScreenCaptureResult(
                    success=False,
                    image_data=None,
                    width=None,
                    height=None,
                    format=None,
                    error="max_height must be positive",
                )

            if image_format not in ["png", "jpeg", "webp"]:
                return ScreenCaptureResult(
                    success=False,
                    image_data=None,
                    width=None,
                    height=None,
                    format=None,
                    error=f"Unsupported image format: {image_format}",
                )

            # Generate synthetic image data (simulated with provided dimensions)
            # In production, this would be actual screen capture
            fake_width = max_width if max_width is not None else 100
            fake_height = max_height if max_height is not None else 100

            # Cap at reasonable limits for fake implementation
            fake_width = min(fake_width, 4096)
            fake_height = min(fake_height, 4096)

            # Create minimal valid image data (placeholder)
            # This is not a real image, just bytes for testing
            fake_image_data = b"FAKE_SCREEN_IMAGE_DATA"

            return ScreenCaptureResult(
                success=True,
                image_data=fake_image_data,
                width=fake_width,
                height=fake_height,
                format=image_format,
                error=None,
            )

        except Exception as exc:
            return ScreenCaptureResult(
                success=False,
                image_data=None,
                width=None,
                height=None,
                format=None,
                error=f"Screen capture failed: {str(exc)}",
            )


class RealScreenCapture:
    """Real screen capture using platform-specific APIs.

    NOTE: This is a placeholder for future implementation with actual
    screen capture libraries (e.g., mss, pyautogui, PIL.ImageGrab).
    For Phase 9, we use FakeScreenCapture by default.
    """

    def capture(
        self,
        max_width: int | None = None,
        max_height: int | None = None,
        image_format: str = "png",
    ) -> ScreenCaptureResult:
        """Capture the real screen.

        This implementation is disabled in Phase 9. Returns an error
        indicating that real screen capture is not yet implemented.
        """
        return ScreenCaptureResult(
            success=False,
            image_data=None,
            width=None,
            height=None,
            format=None,
            error="Real screen capture not implemented in Phase 9. Use FakeScreenCapture for testing.",
        )
