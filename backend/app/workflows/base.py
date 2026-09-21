"""Base exceptions and common workflow infrastructure."""


class WorkflowError(Exception):
    """Base exception for workflow-related errors."""

    pass


class WorkflowValidationError(WorkflowError):
    """Exception raised when workflow validation fails."""

    pass


class WorkflowExecutionError(WorkflowError):
    """Exception raised when workflow execution fails."""

    pass


class WorkflowPlanningError(WorkflowError):
    """Exception raised when workflow planning fails."""

    pass


class WorkflowVerificationError(WorkflowError):
    """Exception raised when workflow verification fails."""

    pass


class WorkflowCancellationError(WorkflowError):
    """Exception raised when workflow is cancelled."""

    pass
