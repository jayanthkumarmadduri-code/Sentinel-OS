from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class ExecutionStatus(str, Enum):
    """Status of the execution lifecycle."""
    PLANNED = "planned"
    VALIDATING = "validating"
    EXECUTING = "executing"
    OBSERVING = "observing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    AWAITING_REPLAN = "awaiting_replan"


@dataclass
class ExecutionObservation:
    """Structured observation from tool execution."""
    tool_name: str
    success: bool
    data: dict | str | None = None
    error: str | None = None
    timestamp: str = field(default_factory=lambda: "")  # Placeholder for timestamp


@dataclass
class ExecutionState:
    """Structured state tracking for the execution lifecycle."""
    status: ExecutionStatus = ExecutionStatus.PLANNED
    intent: str = "unknown"
    selected_tool: str | None = None
    tool_parameters: dict = field(default_factory=dict)
    execution_count: int = 0
    tool_results: list[ExecutionObservation] = field(default_factory=list)
    verification_status: Literal["pending", "passed", "failed"] = "pending"
    final_response: str | None = None
    failure_reason: str | None = None
    
    # Execution limits
    MAX_EXECUTIONS: int = 3
    MAX_REPLANS: int = 1
    
    def can_execute(self) -> bool:
        """Check if another execution is allowed."""
        return self.execution_count < self.MAX_EXECUTIONS
    
    def can_replan(self) -> bool:
        """Check if replanning is allowed."""
        return self.execution_count < self.MAX_REPLANS
    
    def increment_execution(self) -> None:
        """Increment execution count."""
        self.execution_count += 1
    
    def add_observation(self, observation: ExecutionObservation) -> None:
        """Add an observation to the state."""
        self.tool_results.append(observation)
