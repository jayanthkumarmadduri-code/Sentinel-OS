"""Mouse control implementations."""

from app.computer.input.base import MouseControl


class FakeMouseControl:
    """Fake mouse control for testing - does not move real mouse."""

    def __init__(self, screen_width: int = 1920, screen_height: int = 1080):
        """Initialize fake mouse with screen bounds.

        Args:
            screen_width: Maximum screen width for coordinate validation
            screen_height: Maximum screen height for coordinate validation
        """
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.current_x = 0
        self.current_y = 0

    def move(self, x: int, y: int) -> bool:
        """Move fake mouse to coordinates (validation only).

        Validates coordinates but does not actually move the real mouse.
        """
        try:
            # Validate coordinates
            if not isinstance(x, int) or not isinstance(y, int):
                return False

            if x < 0 or x > self.screen_width:
                return False

            if y < 0 or y > self.screen_height:
                return False

            # Update internal state (does not move real mouse)
            self.current_x = x
            self.current_y = y
            return True

        except Exception:
            return False

    def click(self, x: int, y: int, click_type: str = "left", double_click: bool = False) -> bool:
        """Click at coordinates (validation only).

        Validates coordinates and click type but does not actually click.
        """
        try:
            # Validate coordinates
            if not isinstance(x, int) or not isinstance(y, int):
                return False

            if x < 0 or x > self.screen_width:
                return False

            if y < 0 or y > self.screen_height:
                return False

            # Validate click type
            valid_click_types = ["left", "right", "middle"]
            if click_type not in valid_click_types:
                return False

            # Validate double_click parameter
            if not isinstance(double_click, bool):
                return False

            # Update internal state (does not click real mouse)
            self.current_x = x
            self.current_y = y
            return True

        except Exception:
            return False


class RealMouseControl:
    """Real mouse control using platform-specific APIs.

    NOTE: This is a placeholder for future implementation with actual
    mouse control libraries (e.g., pyautogui, pynput).
    For Phase 9, we use FakeMouseControl by default.
    """

    def move(self, x: int, y: int) -> bool:
        """Move the real mouse.

        This implementation is disabled in Phase 9. Returns False
        indicating that real mouse control is not yet implemented.
        """
        return False

    def click(self, x: int, y: int, click_type: str = "left", double_click: bool = False) -> bool:
        """Click with the real mouse.

        This implementation is disabled in Phase 9. Returns False
        indicating that real mouse control is not yet implemented.
        """
        return False
