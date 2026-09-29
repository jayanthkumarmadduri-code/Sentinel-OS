"""Workflow executor for step-by-step execution."""

from datetime import datetime
from typing import Any

from app.audit.service import EVENT_WORKFLOW_CONFIRM, EVENT_WORKFLOW_STEP, AuditService
from app.computer.service import ComputerService
from app.core.logging import get_logger
from app.tools import ToolRegistry
from app.workflows.base import WorkflowExecutionError, WorkflowValidationError
from app.workflows.limits import WorkflowLimits
from app.workflows.models import (
    Workflow,
    WorkflowObservation,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
)
from app.workflows.state import WorkflowState
from app.workflows.verifier import WorkflowVerifier

logger = get_logger(__name__)


class WorkflowExecutor:
    """Executes workflow steps one at a time with bounded safety limits."""

    def __init__(
        self,
        tool_registry: ToolRegistry | None = None,
        computer_service: ComputerService | None = None,
        verifier: WorkflowVerifier | None = None,
        limits: WorkflowLimits | None = None,
    ):
        """Initialize workflow executor.

        Args:
            tool_registry: Tool registry for tool execution
            computer_service: Computer service for computer actions
            verifier: Workflow verifier for step verification
            limits: Workflow limits for enforcement
        """
        self.tool_registry = tool_registry
        self.computer_service = computer_service
        self.verifier = verifier or WorkflowVerifier()
        self.limits = limits or WorkflowLimits.from_settings()

    def execute_step(self, workflow: Workflow, step: WorkflowStep) -> None:
        """Execute a single workflow step.

        Args:
            workflow: Workflow containing the step
            step: Step to execute

        Raises:
            WorkflowExecutionError: If step execution fails
            WorkflowValidationError: If step validation fails
        """
        # Validate workflow state
        if not workflow.can_execute():
            raise WorkflowExecutionError(f"Workflow cannot execute in state: {workflow.status}")

        try:
            # Validate workflow limits
            self._check_workflow_limits(workflow)

            # Validate step (registry membership, retry bounds)
            self._validate_step(step)
        except Exception as exc:
            AuditService.record_event_detached(
                EVENT_WORKFLOW_STEP,
                user_id=workflow.user_id,
                resource_type="workflow_step",
                resource_id=step.step_id,
                success=False,
                error=str(exc)[:500],
                details={
                    "workflow_id": workflow.workflow_id,
                    "tool_name": step.tool_name,
                },
            )
            raise

        # Update step status
        step.status = WorkflowStepStatus.VALIDATING
        workflow.updated_at = datetime.utcnow()

        # Check confirmation requirement
        if step.requires_confirmation and not step.confirmation_granted:
            workflow.status = WorkflowStatus.WAITING_CONFIRMATION
            step.status = WorkflowStepStatus.PENDING
            AuditService.record_event_detached(
                EVENT_WORKFLOW_STEP,
                user_id=workflow.user_id,
                resource_type="workflow_step",
                resource_id=step.step_id,
                success=False,
                error="Step requires confirmation",
                details={
                    "workflow_id": workflow.workflow_id,
                    "tool_name": step.tool_name,
                    "requires_confirmation": True,
                    "confirmation_granted": False,
                },
            )
            return

        # Execute step
        step.status = WorkflowStepStatus.EXECUTING
        workflow.status = WorkflowStatus.EXECUTING
        workflow.updated_at = datetime.utcnow()

        try:
            # Execute based on tool type
            if step.tool_name is None:
                # Conversation-only step
                result = {"success": True, "data": "Conversation step completed"}
            elif step.tool_name == "computer_use":
                result = self._execute_computer_step(workflow, step)
            else:
                result = self._execute_tool_step(step)

            # Capture observation
            observation = WorkflowObservation(
                step_id=step.step_id,
                result=result,
                timestamp=datetime.utcnow(),
            )
            workflow.add_observation(observation)
            step.observation = result

            # Observe step
            step.status = WorkflowStepStatus.OBSERVING
            workflow.status = WorkflowStatus.OBSERVING
            workflow.updated_at = datetime.utcnow()

            # Verify step
            step.status = WorkflowStepStatus.VERIFYING
            workflow.status = WorkflowStatus.VERIFYING
            workflow.updated_at = datetime.utcnow()

            is_verified, verification_error = self.verifier.verify_step(step, observation)
            step.verification_result = is_verified

            if not is_verified:
                step.status = WorkflowStepStatus.FAILED
                step.error = verification_error or "Verification failed"
                workflow.status = WorkflowStatus.FAILED
                workflow.failure_reason = f"Step verification failed: {verification_error}"
                raise WorkflowExecutionError(f"Step verification failed: {verification_error}")

            # Step completed successfully
            step.status = WorkflowStepStatus.COMPLETED
            # Only increment tool call count for actual tool calls
            if step.tool_name is not None:
                workflow.tool_call_count += 1
            workflow.updated_at = datetime.utcnow()

            AuditService.record_event_detached(
                EVENT_WORKFLOW_STEP,
                user_id=workflow.user_id,
                resource_type="workflow_step",
                resource_id=step.step_id,
                success=True,
                details={
                    "workflow_id": workflow.workflow_id,
                    "tool_name": step.tool_name,
                },
            )

        except Exception as exc:
            step.status = WorkflowStepStatus.FAILED
            step.error = str(exc)
            workflow.status = WorkflowStatus.FAILED
            workflow.failure_reason = str(exc)
            AuditService.record_event_detached(
                EVENT_WORKFLOW_STEP,
                user_id=workflow.user_id,
                resource_type="workflow_step",
                resource_id=step.step_id,
                success=False,
                error=str(exc)[:500],
                details={
                    "workflow_id": workflow.workflow_id,
                    "tool_name": step.tool_name,
                },
            )
            raise WorkflowExecutionError(f"Step execution failed: {exc}") from exc

    def _check_workflow_limits(self, workflow: Workflow) -> None:
        """Check that workflow is within all limits.

        Args:
            workflow: Workflow to check

        Raises:
            WorkflowValidationError: If any limit is exceeded
        """
        # Check step count
        self.limits.validate_step_count(len(workflow.steps))

        # Check tool call count
        self.limits.validate_tool_call_count(workflow.tool_call_count)

        # Check duration
        if not self.limits.is_within_duration(workflow.created_at, datetime.utcnow()):
            raise WorkflowValidationError("Workflow duration exceeded")

    def _validate_step(self, step: WorkflowStep) -> None:
        """Validate a step before execution.

        Args:
            step: Step to validate

        Raises:
            WorkflowValidationError: If step is invalid
        """
        # Check retry limit
        self.limits.validate_retry_count(step.retry_count)

        # If step has a tool, validate it exists
        if step.tool_name and self.tool_registry:
            if not self.tool_registry.has_tool(step.tool_name):
                raise WorkflowValidationError(f"Tool '{step.tool_name}' is not registered")

    def _execute_tool_step(self, step: WorkflowStep) -> dict:
        """Execute a tool step through ToolRegistry.

        Args:
            step: Step to execute

        Returns:
            Tool execution result

        Raises:
            WorkflowExecutionError: If tool execution fails
        """
        if not self.tool_registry:
            raise WorkflowExecutionError("Tool registry is not available")

        if not step.tool_name:
            raise WorkflowExecutionError("Tool name is required for tool step")

        try:
            # Execute tool through registry
            tool_result = self.tool_registry.execute(step.tool_name, **step.parameters)

            # Convert to dict format
            return {
                "success": tool_result.success,
                "data": tool_result.data,
                "error": tool_result.error,
            }

        except Exception as exc:
            logger.error("Tool execution failed: %s", exc)
            return {
                "success": False,
                "data": None,
                "error": str(exc),
            }

    def _execute_computer_step(self, workflow: Workflow, step: WorkflowStep) -> dict:
        """Execute a computer step through ComputerService.

        Args:
            workflow: Owning workflow (supplies the acting user for Phase 12C
                permission enforcement)
            step: Step to execute

        Returns:
            Computer action result

        Raises:
            WorkflowExecutionError: If computer action fails
        """
        if not self.computer_service:
            raise WorkflowExecutionError("Computer service is not available")

        try:
            from app.computer.models import ComputerAction

            # Build computer action from step parameters
            action_type = step.parameters.get("action_type")
            action_params = step.parameters.get("parameters", {})

            if not action_type:
                raise WorkflowExecutionError("Computer step requires action_type parameter")

            computer_action = ComputerAction(
                action_type=action_type,
                parameters=action_params,
            )

            # Execute through computer service. Phase 12C: the workflow owner's
            # identity is enforced by ComputerService before execution and
            # before any confirmation gate.
            computer_result = self.computer_service.execute_action(
                action=computer_action,
                confirmation_granted=step.confirmation_granted,
                user_id=workflow.user_id,
            )

            # Convert to dict format
            return {
                "success": computer_result.success,
                "data": computer_result.data,
                "error": computer_result.error,
                "requires_confirmation": computer_result.requires_confirmation,
                "confirmation_granted": computer_result.confirmation_granted,
            }

        except Exception as exc:
            logger.error("Computer action execution failed: %s", exc)
            return {
                "success": False,
                "data": None,
                "error": str(exc),
            }

    def advance_workflow(self, workflow: Workflow) -> bool:
        """Advance workflow to the next step.

        Args:
            workflow: Workflow to advance

        Returns:
            True if advanced, False if no more steps
        """
        if workflow.advance_step():
            workflow.status = WorkflowStatus.READY
            workflow.updated_at = datetime.utcnow()
            return True

        # No more steps, workflow is complete
        workflow.status = WorkflowStatus.COMPLETED
        workflow.updated_at = datetime.utcnow()
        return False

    def can_retry_step(self, workflow: Workflow, step: WorkflowStep) -> bool:
        """Check if a step can be retried.

        Args:
            workflow: Workflow containing the step
            step: Step to check

        Returns:
            True if retry is allowed
        """
        return self.limits.can_retry(step.retry_count)

    def retry_step(self, workflow: Workflow, step: WorkflowStep) -> None:
        """Retry a failed step.

        Args:
            workflow: Workflow containing the step
            step: Step to retry

        Raises:
            WorkflowValidationError: If retry limit exceeded
        """
        self.limits.validate_retry_count(step.retry_count)

        step.retry_count += 1
        step.status = WorkflowStepStatus.PENDING
        step.error = None
        step.verification_result = None
        workflow.retry_count += 1
        workflow.updated_at = datetime.utcnow()

    def confirm_step(self, workflow: Workflow, step: WorkflowStep) -> None:
        """Grant confirmation for a step requiring confirmation.

        Args:
            workflow: Workflow containing the step
            step: Step to confirm
        """
        step.confirmation_granted = True
        workflow.status = WorkflowStatus.READY
        workflow.updated_at = datetime.utcnow()

        AuditService.record_event_detached(
            EVENT_WORKFLOW_CONFIRM,
            user_id=workflow.user_id,
            resource_type="workflow_step",
            resource_id=step.step_id,
            success=True,
            details={
                "workflow_id": workflow.workflow_id,
                "tool_name": step.tool_name,
            },
        )
