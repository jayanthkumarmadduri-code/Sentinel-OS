"""Workflow state machine with explicit state transitions."""

from app.workflows.base import WorkflowError
from app.workflows.models import WorkflowStatus


class WorkflowState:
    """Manages workflow state transitions with explicit validation."""

    # Valid state transitions: (from_state, to_state)
    VALID_TRANSITIONS = {
        WorkflowStatus.CREATED: [WorkflowStatus.PLANNING, WorkflowStatus.CANCELLED],
        WorkflowStatus.PLANNING: [WorkflowStatus.VALIDATING, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED],
        WorkflowStatus.VALIDATING: [WorkflowStatus.READY, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED],
        WorkflowStatus.READY: [WorkflowStatus.EXECUTING, WorkflowStatus.CANCELLED],
        WorkflowStatus.EXECUTING: [
            WorkflowStatus.OBSERVING,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
            WorkflowStatus.TIMED_OUT,
        ],
        WorkflowStatus.OBSERVING: [
            WorkflowStatus.VERIFYING,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
        ],
        WorkflowStatus.VERIFYING: [
            WorkflowStatus.EXECUTING,  # Retry
            WorkflowStatus.REPLANNING,  # Replan
            WorkflowStatus.READY,  # Next step
            WorkflowStatus.COMPLETED,  # All steps done
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
        ],
        WorkflowStatus.REPLANNING: [
            WorkflowStatus.PLANNING,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
        ],
        WorkflowStatus.WAITING_CONFIRMATION: [
            WorkflowStatus.EXECUTING,  # Confirmed
            WorkflowStatus.CANCELLED,  # Rejected
        ],
        WorkflowStatus.COMPLETED: [],  # Terminal
        WorkflowStatus.FAILED: [],  # Terminal
        WorkflowStatus.CANCELLED: [],  # Terminal
        WorkflowStatus.TIMED_OUT: [],  # Terminal
    }

    @staticmethod
    def can_transition(from_status: WorkflowStatus, to_status: WorkflowStatus) -> bool:
        """Check if a state transition is valid."""
        if from_status == to_status:
            return False  # No self-transitions
        return to_status in WorkflowState.VALID_TRANSITIONS.get(from_status, [])

    @staticmethod
    def validate_transition(from_status: WorkflowStatus, to_status: WorkflowStatus) -> None:
        """Validate a state transition, raise WorkflowError if invalid."""
        if not WorkflowState.can_transition(from_status, to_status):
            raise WorkflowError(
                f"Invalid state transition: {from_status.value} -> {to_status.value}. "
                f"Valid transitions from {from_status.value}: "
                f"{[s.value for s in WorkflowState.VALID_TRANSITIONS.get(from_status, [])]}"
            )

    @staticmethod
    def is_terminal(status: WorkflowStatus) -> bool:
        """Check if a status is terminal (no further transitions)."""
        return not WorkflowState.VALID_TRANSITIONS.get(status, [])

    @staticmethod
    def can_continue(status: WorkflowStatus) -> bool:
        """Check if workflow can continue from this status."""
        return not WorkflowState.is_terminal(status)

    @staticmethod
    def can_execute(status: WorkflowStatus) -> bool:
        """Check if workflow is in an executable state."""
        return status in [
            WorkflowStatus.READY,
            WorkflowStatus.EXECUTING,
            WorkflowStatus.OBSERVING,
            WorkflowStatus.VERIFYING,
        ]

    @staticmethod
    def requires_confirmation(status: WorkflowStatus) -> bool:
        """Check if workflow is waiting for confirmation."""
        return status == WorkflowStatus.WAITING_CONFIRMATION
