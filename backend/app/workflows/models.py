"""Workflow domain models."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4


class WorkflowStatus(str, Enum):
    """Explicit finite states for workflow lifecycle."""

    CREATED = "created"
    PLANNING = "planning"
    VALIDATING = "validating"
    READY = "ready"
    EXECUTING = "executing"
    OBSERVING = "observing"
    VERIFYING = "verifying"
    REPLANNING = "replanning"
    WAITING_CONFIRMATION = "waiting_confirmation"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class WorkflowStepStatus(str, Enum):
    """Explicit finite states for workflow step lifecycle."""

    PENDING = "pending"
    VALIDATING = "validating"
    EXECUTING = "executing"
    OBSERVING = "observing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class WorkflowStep:
    """A single step in a workflow plan."""

    step_id: str = field(default_factory=lambda: str(uuid4()))
    description: str = ""
    tool_name: str | None = None
    parameters: dict = field(default_factory=dict)
    status: WorkflowStepStatus = WorkflowStepStatus.PENDING
    retry_count: int = 0
    observation: dict | None = None
    verification_result: bool | None = None
    error: str | None = None
    requires_confirmation: bool = False
    confirmation_granted: bool = False
    # Server-bound confirmation id (Phase 12B); set when the step pauses in
    # WAITING_CONFIRMATION, consumed at the confirm endpoint.
    confirmation_id: str | None = None


@dataclass
class WorkflowObservation:
    """Observation captured during workflow execution."""

    step_id: str
    result: dict | str | None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict = field(default_factory=dict)


@dataclass
class Workflow:
    """A bounded autonomous workflow for multi-step task execution."""

    workflow_id: str = field(default_factory=lambda: str(uuid4()))
    user_id: int | None = None
    goal: str = ""
    status: WorkflowStatus = WorkflowStatus.CREATED
    steps: list[WorkflowStep] = field(default_factory=list)
    current_step_index: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    retry_count: int = 0
    replan_count: int = 0
    observations: list[WorkflowObservation] = field(default_factory=list)
    final_result: dict | str | None = None
    failure_reason: str | None = None
    tool_call_count: int = 0

    def get_current_step(self) -> WorkflowStep | None:
        """Get the current step being executed."""
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None

    def advance_step(self) -> bool:
        """Advance to the next step. Returns False if no more steps."""
        if self.current_step_index < len(self.steps) - 1:
            self.current_step_index += 1
            self.updated_at = datetime.utcnow()
            return True
        return False

    def is_complete(self) -> bool:
        """Check if workflow is complete."""
        return self.status in [
            WorkflowStatus.COMPLETED,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
            WorkflowStatus.TIMED_OUT,
        ]

    def is_terminal(self) -> bool:
        """Check if workflow is in a terminal state."""
        return self.is_complete()

    def can_execute(self) -> bool:
        """Check if workflow can continue executing."""
        return not self.is_terminal() and self.current_step_index < len(self.steps)

    def add_observation(self, observation: WorkflowObservation) -> None:
        """Add an observation to the workflow."""
        self.observations.append(observation)
        self.updated_at = datetime.utcnow()
