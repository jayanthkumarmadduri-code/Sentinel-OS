"""API schemas for workflow endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class WorkflowCreateRequest(BaseModel):
    """Request schema for creating a workflow."""

    goal: str = Field(..., min_length=1, description="User's objective for the workflow")


class WorkflowStepResponse(BaseModel):
    """Response schema for a workflow step."""

    step_id: str = Field(..., description="Unique step identifier")
    description: str = Field(..., description="Step description")
    tool_name: str | None = Field(None, description="Tool to execute")
    parameters: dict = Field(default_factory=dict, description="Tool parameters")
    status: str = Field(..., description="Step status")
    retry_count: int = Field(default=0, description="Number of retries")
    observation: dict | None = Field(None, description="Observation from execution")
    verification_result: bool | None = Field(None, description="Verification result")
    error: str | None = Field(None, description="Error message if failed")
    requires_confirmation: bool = Field(default=False, description="Whether step requires confirmation")
    confirmation_granted: bool = Field(default=False, description="Whether confirmation was granted")
    confirmation_id: str | None = Field(None, description="Server-bound confirmation id for confirmation-gated steps")


class WorkflowObservationResponse(BaseModel):
    """Response schema for a workflow observation."""

    step_id: str = Field(..., description="Associated step ID")
    result: dict | str | None = Field(None, description="Observation result")
    timestamp: datetime = Field(..., description="Observation timestamp")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")


class WorkflowResponse(BaseModel):
    """Response schema for a workflow."""

    workflow_id: str = Field(..., description="Unique workflow identifier")
    user_id: int | None = Field(None, description="User ID")
    goal: str = Field(..., description="Workflow goal")
    status: str = Field(..., description="Workflow status")
    steps: list[WorkflowStepResponse] = Field(default_factory=list, description="Workflow steps")
    current_step_index: int = Field(default=0, description="Current step index")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    retry_count: int = Field(default=0, description="Total retry count")
    replan_count: int = Field(default=0, description="Total replan count")
    observations: list[WorkflowObservationResponse] = Field(default_factory=list, description="Workflow observations")
    final_result: dict | str | None = Field(None, description="Final result")
    failure_reason: str | None = Field(None, description="Failure reason if failed")
    tool_call_count: int = Field(default=0, description="Total tool calls")


class WorkflowErrorResponse(BaseModel):
    """Response schema for workflow error."""

    error: str = Field(..., description="Error message")
    workflow_id: str | None = Field(None, description="Workflow ID if applicable")


class WorkflowConfirmRequest(BaseModel):
    """Request schema for confirming a workflow step.

    Phase 12B: confirmation-gated steps must present the server-issued
    confirmation_id issued when the workflow paused in WAITING_CONFIRMATION.
    """

    step_id: str = Field(..., description="Step ID to confirm")
    confirmation_id: str | None = Field(
        None,
        description="Server-bound confirmation id (required for confirmation-gated steps)",
    )
