"""Base abstractions for input devices."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class MouseControl(Protocol):
    """Protocol for mouse control devices."""

    def move(self, x: int, y: int) -> bool:
        """Move mouse to coordinates.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            True if successful, False otherwise
        """
        ...

    def click(self, x: int, y: int, click_type: str = "left", double_click: bool = False) -> bool:
        """Click at coordinates.

        Args:
            x: X coordinate
            y: Y coordinate
            click_type: Type of click ("left", "right", "middle")
            double_click: Whether to double-click

        Returns:
            True if successful, False otherwise
        """
        ...


@runtime_checkable
class KeyboardControl(Protocol):
    """Protocol for keyboard control devices."""

    def press_key(self, key: str) -> bool:
        """Press a single key.

        Args:
            key: Key to press (e.g., "enter", "escape", "a", "1")

        Returns:
            True if successful, False otherwise
        """
        ...

    def type_text(self, text: str) -> bool:
        """Type text input.

        Args:
            text: Text to type

        Returns:
            True if successful, False otherwise
        """
        ...
