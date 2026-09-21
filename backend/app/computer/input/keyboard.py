"""Keyboard control implementations."""

from app.computer.input.base import KeyboardControl


class FakeKeyboardControl:
    """Fake keyboard control for testing - does not type on real keyboard."""

    # Supported keys (whitelist for safety)
    SUPPORTED_KEYS = {
        # Letters
        "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
        "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
        # Numbers
        "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
        # Special keys
        "enter", "escape", "space", "tab", "backspace", "delete",
        "shift", "ctrl", "alt", "cmd", "win",
        "up", "down", "left", "right",
        "home", "end", "page_up", "page_down",
    }

    def press_key(self, key: str) -> bool:
        """Press a single key (validation only).

        Validates the key but does not actually press the real key.
        """
        try:
            # Validate key is a string
            if not isinstance(key, str):
                return False

            # Normalize key to lowercase
            key_normalized = key.lower().strip()

            # Check against whitelist
            if key_normalized not in self.SUPPORTED_KEYS:
                return False

            # Do not actually press the key (fake implementation)
            return True

        except Exception:
            return False

    def type_text(self, text: str) -> bool:
        """Type text input (validation only).

        Validates the text but does not actually type on the real keyboard.
        """
        try:
            # Validate text is a string
            if not isinstance(text, str):
                return False

            # Validate text is not empty
            if not text or not text.strip():
                return False

            # Validate text length (prevent unbounded input)
            if len(text) > 10000:
                return False

            # Validate text contains only printable characters
            # This prevents injection of control sequences
            for char in text:
                if ord(char) < 32 or ord(char) > 126:
                    # Allow newline and tab
                    if char not in ["\n", "\t"]:
                        return False

            # Do not actually type the text (fake implementation)
            return True

        except Exception:
            return False


class RealKeyboardControl:
    """Real keyboard control using platform-specific APIs.

    NOTE: This is a placeholder for future implementation with actual
    keyboard control libraries (e.g., pyautogui, pynput).
    For Phase 9, we use FakeKeyboardControl by default.
    """

    def press_key(self, key: str) -> bool:
        """Press a real key.

        This implementation is disabled in Phase 9. Returns False
        indicating that real keyboard control is not yet implemented.
        """
        return False

    def type_text(self, text: str) -> bool:
        """Type text on the real keyboard.

        This implementation is disabled in Phase 9. Returns False
        indicating that real keyboard control is not yet implemented.
        """
        return False
