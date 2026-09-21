"""Base exceptions and abstractions for computer-use subsystem."""


class ComputerActionError(Exception):
    """Raised when a computer action fails execution."""
    pass


class ComputerConfigurationError(Exception):
    """Raised when computer-use configuration is invalid or incomplete."""
    pass


class ComputerDeviceError(Exception):
    """Raised when a computer device (screen, mouse, keyboard) fails."""
    pass


class ComputerPermissionError(Exception):
    """Raised when a computer action is not permitted."""
    pass


class ComputerValidationError(Exception):
    """Raised when computer action parameters fail validation."""
    pass
