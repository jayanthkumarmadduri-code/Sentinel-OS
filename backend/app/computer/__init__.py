"""Computer-use subsystem for controlled desktop interaction.

Phase 9 Foundation: Provides abstractions for screen capture, mouse control,
and keyboard input with explicit permissions and confirmation requirements.

This is a FOUNDATION phase. It does NOT provide unrestricted autonomous
computer control. All actions require explicit permissions and may require
confirmation based on configuration.
"""

from app.computer.base import (
    ComputerActionError,
    ComputerConfigurationError,
    ComputerDeviceError,
    ComputerPermissionError,
    ComputerValidationError,
)
from app.computer.models import (
    ComputerAction,
    ComputerActionType,
    MouseClickType,
)
from app.computer.permissions import (
    ComputerPermission,
    ComputerPermissionLevel,
)
from app.computer.service import ComputerService

__all__ = [
    # Base exceptions
    "ComputerActionError",
    "ComputerConfigurationError",
    "ComputerDeviceError",
    "ComputerPermissionError",
    "ComputerValidationError",
    # Models
    "ComputerAction",
    "ComputerActionType",
    "MouseClickType",
    # Permissions
    "ComputerPermission",
    "ComputerPermissionLevel",
    # Service
    "ComputerService",
]
