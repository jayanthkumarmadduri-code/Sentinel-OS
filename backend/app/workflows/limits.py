"""Workflow limits enforcement."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.config import Settings, get_settings
from app.workflows.base import WorkflowError, WorkflowValidationError


@dataclass
class WorkflowLimits:
    """Runtime enforcement of workflow safety limits."""

    max_steps: int
    max_retries_per_step: int
    max_replans: int
    max_duration_seconds: int
    max_tool_calls: int
    require_confirmation_for_computer_actions: bool

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "WorkflowLimits":
        """Create limits from application settings."""
        app_settings = settings or get_settings()
        return cls(
            max_steps=app_settings.WORKFLOW_MAX_STEPS,
            max_retries_per_step=app_settings.WORKFLOW_MAX_RETRIES_PER_STEP,
            max_replans=app_settings.WORKFLOW_MAX_REPLANS,
            max_duration_seconds=app_settings.WORKFLOW_MAX_DURATION,
            max_tool_calls=app_settings.WORKFLOW_MAX_TOOL_CALLS,
            require_confirmation_for_computer_actions=app_settings.WORKFLOW_REQUIRE_CONFIRMATION_FOR_COMPUTER_ACTIONS,
        )

    def validate_step_count(self, step_count: int) -> None:
        """Validate that step count is within limits."""
        if step_count > self.max_steps:
            raise WorkflowValidationError(
                f"Step count {step_count} exceeds maximum allowed {self.max_steps}"
            )

    def validate_retry_count(self, retry_count: int) -> None:
        """Validate that retry count is within limits."""
        if retry_count > self.max_retries_per_step:
            raise WorkflowValidationError(
                f"Retry count {retry_count} exceeds maximum allowed {self.max_retries_per_step}"
            )

    def validate_replan_count(self, replan_count: int) -> None:
        """Validate that replan count is within limits."""
        if replan_count > self.max_replans:
            raise WorkflowValidationError(
                f"Replan count {replan_count} exceeds maximum allowed {self.max_replans}"
            )

    def validate_tool_call_count(self, tool_call_count: int) -> None:
        """Validate that tool call count is within limits."""
        if tool_call_count > self.max_tool_calls:
            raise WorkflowValidationError(
                f"Tool call count {tool_call_count} exceeds maximum allowed {self.max_tool_calls}"
            )

    def validate_duration(self, start_time: datetime, current_time: datetime) -> None:
        """Validate that workflow duration is within limits."""
        duration = current_time - start_time
        if duration.total_seconds() > self.max_duration_seconds:
            raise WorkflowError(f"Workflow duration exceeded maximum allowed {self.max_duration_seconds} seconds")

    def can_retry(self, retry_count: int) -> bool:
        """Check if another retry is allowed."""
        return retry_count < self.max_retries_per_step

    def can_replan(self, replan_count: int) -> bool:
        """Check if another replan is allowed."""
        return replan_count < self.max_replans

    def can_add_step(self, current_step_count: int) -> bool:
        """Check if another step can be added."""
        return current_step_count < self.max_steps

    def can_call_tool(self, current_tool_call_count: int) -> bool:
        """Check if another tool call is allowed."""
        return current_tool_call_count < self.max_tool_calls

    def is_within_duration(self, start_time: datetime, current_time: datetime) -> bool:
        """Check if workflow is within duration limits."""
        duration = current_time - start_time
        return duration.total_seconds() <= self.max_duration_seconds

    def get_remaining_time(self, start_time: datetime, current_time: datetime) -> timedelta:
        """Get remaining time before timeout."""
        duration = current_time - start_time
        elapsed_seconds = duration.total_seconds()
        remaining_seconds = max(0, self.max_duration_seconds - elapsed_seconds)
        return timedelta(seconds=remaining_seconds)
