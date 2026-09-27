"""Workflow service with retry/replanning logic."""

from datetime import datetime
from typing import Any

from app.ai.service import AIService
from app.computer.service import ComputerService
from app.confirmation import (
    ConfirmationService,
    compute_request_hash,
    workflow_request_payload,
)
from app.confirmation.service import RESOURCE_WORKFLOW_STEP
from app.core.config import settings
from app.core.logging import get_logger
from app.tools import ToolRegistry
from app.workflows.base import WorkflowCancellationError, WorkflowError, WorkflowExecutionError
from app.workflows.executor import WorkflowExecutor
from app.workflows.limits import WorkflowLimits
from app.workflows.models import (
    Workflow,
    WorkflowObservation,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
)
from app.workflows.planner import WorkflowPlanner
from app.workflows.state import WorkflowState

logger = get_logger(__name__)


class WorkflowService:
    """Service for managing workflow lifecycle with bounded retry/replanning."""

    def __init__(
        self,
        planner: WorkflowPlanner | None = None,
        executor: WorkflowExecutor | None = None,
        ai_service: AIService | None = None,
        tool_registry: ToolRegistry | None = None,
        computer_service: ComputerService | None = None,
        limits: WorkflowLimits | None = None,
    ):
        """Initialize workflow service.

        Args:
            planner: Workflow planner
            executor: Workflow executor
            ai_service: AI service for planning
            tool_registry: Tool registry
            computer_service: Computer service
            limits: Workflow limits
        """
        self.limits = limits or WorkflowLimits.from_settings()
        self.planner = planner or WorkflowPlanner(
            ai_service=ai_service,
            tool_registry=tool_registry,
            limits=self.limits,
        )
        self.executor = executor or WorkflowExecutor(
            tool_registry=tool_registry,
            computer_service=computer_service,
            limits=self.limits,
        )

        # In-memory workflow storage (can be replaced with database in future phases)
        self._workflows: dict[str, Workflow] = {}

    def create_workflow(self, goal: str, user_id: int | None = None) -> Workflow:
        """Create a new workflow from a user goal.

        Args:
            goal: User's objective
            user_id: Optional user ID for access control

        Returns:
            Created workflow

        Raises:
            WorkflowError: If workflow creation fails
        """
        if not settings.WORKFLOW_ENABLED:
            raise WorkflowError("Workflow is disabled in configuration")

        if not goal or not goal.strip():
            raise WorkflowError("Goal cannot be empty")

        try:
            # Create plan
            workflow = self.planner.create_plan(goal, user_id)

            # Validate state transition
            WorkflowState.validate_transition(WorkflowStatus.CREATED, WorkflowStatus.PLANNING)
            WorkflowState.validate_transition(WorkflowStatus.PLANNING, WorkflowStatus.VALIDATING)

            # Mark as ready
            workflow.status = WorkflowStatus.READY
            workflow.updated_at = datetime.utcnow()

            # Store workflow
            self._workflows[workflow.workflow_id] = workflow

            logger.info("Created workflow %s for user %s: %s", workflow.workflow_id, user_id, goal)
            return workflow

        except Exception as exc:
            logger.error("Workflow creation failed: %s", exc)
            raise WorkflowError(f"Workflow creation failed: {exc}") from exc

    def get_workflow(self, workflow_id: str, user_id: int | None = None) -> Workflow | None:
        """Get a workflow by ID.

        Args:
            workflow_id: Workflow ID
            user_id: Optional user ID for access control

        Returns:
            Workflow if found and accessible, None otherwise
        """
        workflow = self._workflows.get(workflow_id)

        # Enforce user isolation
        if workflow and user_id is not None and workflow.user_id != user_id:
            logger.warning("User %s attempted to access workflow %s owned by user %s", user_id, workflow_id, workflow.user_id)
            return None

        return workflow

    def execute_workflow(self, workflow_id: str, user_id: int | None = None) -> Workflow:
        """Execute a workflow step by step.

        Args:
            workflow_id: Workflow ID
            user_id: Optional user ID for access control

        Returns:
            Updated workflow

        Raises:
            WorkflowError: If workflow execution fails
        """
        workflow = self.get_workflow(workflow_id, user_id)
        if not workflow:
            raise WorkflowError(f"Workflow not found: {workflow_id}")

        # Validate state
        if workflow.status != WorkflowStatus.READY:
            raise WorkflowError(f"Workflow is not ready for execution: {workflow.status}")

        try:
            # Execute steps until completion or failure
            while workflow.can_execute():
                step = workflow.get_current_step()
                if not step:
                    break

                # Execute step
                self.executor.execute_step(workflow, step)

                # Check if waiting for confirmation
                if workflow.status == WorkflowStatus.WAITING_CONFIRMATION:
                    self._bind_step_confirmation(workflow, step)
                    logger.info("Workflow %s waiting for confirmation for step %s", workflow.workflow_id, step.step_id)
                    return workflow

                # Check if step failed
                if step.status == WorkflowStepStatus.FAILED:
                    # Try retry
                    if self.executor.can_retry_step(workflow, step):
                        logger.info("Retrying step %s (attempt %s)", step.step_id, step.retry_count + 1)
                        self.executor.retry_step(workflow, step)
                        continue

                    # Try replan
                    if self.limits.can_replan(workflow.replan_count):
                        logger.info("Replanning workflow %s (attempt %s)", workflow.workflow_id, workflow.replan_count + 1)
                        new_workflow = self.planner.replan(workflow, step.error or "Step failed")
                        # Replace workflow with new plan
                        self._workflows[workflow_id] = new_workflow
                        workflow = new_workflow
                        continue

                    # Cannot retry or replan, fail workflow
                    workflow.status = WorkflowStatus.FAILED
                    workflow.failure_reason = f"Step failed after {step.retry_count} retries and {workflow.replan_count} replans"
                    logger.error("Workflow %s failed: %s", workflow.workflow_id, workflow.failure_reason)
                    return workflow

                # Step succeeded, advance to next step
                if not self.executor.advance_workflow(workflow):
                    # Workflow completed
                    workflow.final_result = self._collect_final_result(workflow)
                    logger.info("Workflow %s completed successfully", workflow.workflow_id)
                    return workflow

            return workflow

        except WorkflowCancellationError:
            workflow.status = WorkflowStatus.CANCELLED
            logger.info("Workflow %s cancelled", workflow.workflow_id)
            return workflow

        except Exception as exc:
            workflow.status = WorkflowStatus.FAILED
            workflow.failure_reason = str(exc)
            logger.error("Workflow execution failed: %s", exc)
            raise WorkflowError(f"Workflow execution failed: {exc}") from exc

    def cancel_workflow(self, workflow_id: str, user_id: int | None = None) -> Workflow:
        """Cancel a workflow.

        Args:
            workflow_id: Workflow ID
            user_id: Optional user ID for access control

        Returns:
            Cancelled workflow

        Raises:
            WorkflowError: If workflow cancellation fails
        """
        workflow = self.get_workflow(workflow_id, user_id)
        if not workflow:
            raise WorkflowError(f"Workflow not found: {workflow_id}")

        if workflow.is_terminal():
            raise WorkflowError(f"Workflow is already in terminal state: {workflow.status}")

        # Validate state transition
        WorkflowState.validate_transition(workflow.status, WorkflowStatus.CANCELLED)

        workflow.status = WorkflowStatus.CANCELLED
        workflow.updated_at = datetime.utcnow()

        # Deny any pending confirmation for the paused step.
        step = workflow.get_current_step()
        if step and step.requires_confirmation and step.confirmation_id:
            from app.database import SessionLocal

            ConfirmationService.deny(
                SessionLocal(),
                confirmation_id=step.confirmation_id,
                user_id=user_id if user_id is not None else workflow.user_id,
            )

        logger.info("Cancelled workflow %s", workflow.workflow_id)
        return workflow

    def confirm_step(self, workflow_id: str, step_id: str, user_id: int | None = None) -> Workflow:
        """Grant confirmation for a step requiring confirmation.

        Args:
            workflow_id: Workflow ID
            step_id: Step ID
            user_id: Optional user ID for access control

        Returns:
            Updated workflow

        Raises:
            WorkflowError: If confirmation fails
        """
        workflow = self.get_workflow(workflow_id, user_id)
        if not workflow:
            raise WorkflowError(f"Workflow not found: {workflow_id}")

        if workflow.status != WorkflowStatus.WAITING_CONFIRMATION:
            raise WorkflowError(f"Workflow is not waiting for confirmation: {workflow.status}")

        step = workflow.get_current_step()
        if not step or step.step_id != step_id:
            raise WorkflowError(f"Step not found or not current: {step_id}")

        # Grant confirmation
        self.executor.confirm_step(workflow, step)

        logger.info("Confirmed step %s in workflow %s", step_id, workflow.workflow_id)
        return workflow

    def _bind_step_confirmation(self, workflow, step) -> None:
        """Create (or rebind) the server-bound confirmation for a paused step.

        Best-effort: if confirmation persistence fails the step remains paused
        and the executor's confirmation gate still blocks execution.
        """
        try:
            from app.database import SessionLocal

            db = SessionLocal()
            try:
                request_hash = compute_request_hash(
                    workflow_request_payload(
                        workflow.workflow_id,
                        step.step_id,
                        step.tool_name,
                        step.parameters,
                    )
                )
                record = ConfirmationService.create_pending(
                    db,
                    user_id=workflow.user_id if workflow.user_id is not None else 0,
                    resource_type=RESOURCE_WORKFLOW_STEP,
                    resource_id=f"{workflow.workflow_id}:{step.step_id}",
                    request_hash=request_hash,
                    action_snapshot={
                        "workflow_id": workflow.workflow_id,
                        "step_id": step.step_id,
                    },
                    ttl_seconds=settings.CONFIRMATION_TTL_SECONDS,
                )
                db.commit()
                step.confirmation_id = record.id
            finally:
                db.close()
        except Exception as exc:
            logger.warning(
                "Failed to bind confirmation for workflow %s step %s: %s",
                workflow.workflow_id,
                step.step_id,
                exc,
            )

    def resume_workflow(self, workflow_id: str, user_id: int | None = None) -> Workflow:
        """Resume a workflow after confirmation.

        Args:
            workflow_id: Workflow ID
            user_id: Optional user ID for access control

        Returns:
            Updated workflow

        Raises:
            WorkflowError: If resume fails
        """
        workflow = self.get_workflow(workflow_id, user_id)
        if not workflow:
            raise WorkflowError(f"Workflow not found: {workflow_id}")

        if workflow.status != WorkflowStatus.READY:
            raise WorkflowError(f"Workflow is not ready to resume: {workflow.status}")

        # Continue execution
        return self.execute_workflow(workflow_id, user_id)

    def _collect_final_result(self, workflow: Workflow) -> dict:
        """Collect final result from workflow observations.

        Args:
            workflow: Completed workflow

        Returns:
            Final result dict
        """
        result = {
            "workflow_id": workflow.workflow_id,
            "goal": workflow.goal,
            "steps_completed": len([s for s in workflow.steps if s.status == WorkflowStepStatus.COMPLETED]),
            "total_steps": len(workflow.steps),
            "observations": len(workflow.observations),
            "tool_calls": workflow.tool_call_count,
            "retries": workflow.retry_count,
            "replans": workflow.replan_count,
        }

        # Add last observation data if available
        if workflow.observations:
            last_observation = workflow.observations[-1]
            result["last_result"] = last_observation.result

        return result

    def list_workflows(self, user_id: int | None = None) -> list[Workflow]:
        """List all workflows for a user.

        Args:
            user_id: Optional user ID for access control

        Returns:
            List of workflows
        """
        if user_id is None:
            return list(self._workflows.values())

        return [w for w in self._workflows.values() if w.user_id == user_id]
