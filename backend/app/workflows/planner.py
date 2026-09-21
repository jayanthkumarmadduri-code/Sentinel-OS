"""Workflow planner with bounded plan generation and validation."""

from typing import Any

from app.ai.service import AIService
from app.computer.permissions import get_required_permission
from app.core.config import settings
from app.core.logging import get_logger
from app.tools import ToolRegistry
from app.workflows.base import WorkflowPlanningError, WorkflowValidationError
from app.workflows.limits import WorkflowLimits
from app.workflows.models import Workflow, WorkflowStep, WorkflowStepStatus, WorkflowStatus

logger = get_logger(__name__)


class WorkflowPlanner:
    """Generates and validates bounded workflow plans from user goals."""

    def __init__(
        self,
        ai_service: AIService | None = None,
        tool_registry: ToolRegistry | None = None,
        limits: WorkflowLimits | None = None,
    ):
        """Initialize workflow planner.

        Args:
            ai_service: Optional AI service for model-assisted planning
            tool_registry: Tool registry for validation
            limits: Workflow limits for enforcement
        """
        self.ai_service = ai_service
        self.tool_registry = tool_registry
        self.limits = limits or WorkflowLimits.from_settings()

    def create_plan(self, goal: str, user_id: int | None = None) -> Workflow:
        """Create a workflow plan from a user goal.

        Args:
            goal: User's objective
            user_id: Optional user ID for access control

        Returns:
            Workflow with planned steps

        Raises:
            WorkflowPlanningError: If planning fails
            WorkflowValidationError: If plan validation fails
        """
        workflow = Workflow(goal=goal, user_id=user_id)
        workflow.status = WorkflowStatus.PLANNING

        try:
            # Generate plan using deterministic or AI-assisted planning
            steps = self._generate_steps(goal)

            # Validate plan against limits
            self.limits.validate_step_count(len(steps))

            # Validate each step
            for step in steps:
                self._validate_step(step)

            # Add validated steps to workflow
            workflow.steps = steps
            workflow.status = WorkflowStatus.VALIDATING

            return workflow

        except Exception as exc:
            workflow.status = WorkflowStatus.FAILED
            workflow.failure_reason = str(exc)
            raise WorkflowPlanningError(f"Plan creation failed: {exc}") from exc

    def _generate_steps(self, goal: str) -> list[WorkflowStep]:
        """Generate workflow steps from a goal.

        This uses deterministic planning for known patterns.
        AI-assisted planning can be added in future phases with strict validation.

        Args:
            goal: User's objective

        Returns:
            List of workflow steps
        """
        # For Phase 10, use deterministic planning based on goal patterns
        # This is safe and predictable, avoiding untrusted AI output

        goal_lower = goal.lower()

        # Pattern: Calculator operations
        if any(keyword in goal_lower for keyword in ["calculate", "compute", "add", "subtract", "multiply", "divide"]):
            return self._generate_calculator_steps(goal)

        # Pattern: System information
        if any(keyword in goal_lower for keyword in ["system", "info", "cpu", "memory", "disk"]):
            return self._generate_system_info_steps(goal)

        # Pattern: Date/time operations
        if any(keyword in goal_lower for keyword in ["time", "date", "current", "now"]):
            return self._generate_datetime_steps(goal)

        # Pattern: Unit conversion
        if any(keyword in goal_lower for keyword in ["convert", "celsius", "fahrenheit", "meter", "foot", "kilogram", "pound"]):
            return self._generate_unit_conversion_steps(goal)

        # Default: Single conversation step (no tool execution)
        return [WorkflowStep(description=f"Process: {goal}", tool_name=None, parameters={})]

    def _generate_calculator_steps(self, goal: str) -> list[WorkflowStep]:
        """Generate steps for calculator operations."""
        # For Phase 10, use a simple default calculation
        # In future phases, could parse the goal to extract operation and operands
        return [
            WorkflowStep(
                description="Perform calculation",
                tool_name="calculator",
                parameters={"operation": "add", "a": 2, "b": 2},
                status=WorkflowStepStatus.PENDING,
            )
        ]

    def _generate_system_info_steps(self, goal: str) -> list[WorkflowStep]:
        """Generate steps for system information."""
        return [
            WorkflowStep(
                description="Get system information",
                tool_name="system_info",
                parameters={},
                status=WorkflowStepStatus.PENDING,
            )
        ]

    def _generate_datetime_steps(self, goal: str) -> list[WorkflowStep]:
        """Generate steps for date/time operations."""
        return [
            WorkflowStep(
                description="Get current date/time",
                tool_name="datetime",
                parameters={},
                status=WorkflowStepStatus.PENDING,
            )
        ]

    def _generate_unit_conversion_steps(self, goal: str) -> list[WorkflowStep]:
        """Generate steps for unit conversion."""
        # For Phase 10, use a simple default conversion
        # In future phases, could parse the goal to extract conversion parameters
        return [
            WorkflowStep(
                description="Perform unit conversion",
                tool_name="unit_conversion",
                parameters={"category": "temperature", "value": 100, "from_unit": "C", "to_unit": "F"},
                status=WorkflowStepStatus.PENDING,
            )
        ]

    def _validate_step(self, step: WorkflowStep) -> None:
        """Validate a workflow step against safety constraints.

        Args:
            step: Workflow step to validate

        Raises:
            WorkflowValidationError: If step is invalid
        """
        # If no tool is specified, step is valid (conversation-only)
        if step.tool_name is None:
            return

        # Validate tool exists in registry
        if self.tool_registry and not self.tool_registry.has_tool(step.tool_name):
            raise WorkflowValidationError(f"Tool '{step.tool_name}' is not registered")

        # Validate tool selection and parameters
        if self.tool_registry:
            is_valid, error = self.tool_registry.validate_tool_selection(step.tool_name, step.parameters)
            if not is_valid:
                raise WorkflowValidationError(f"Tool validation failed: {error}")

        # Check if step requires confirmation (computer actions)
        if step.tool_name == "computer_use":
            if self.limits.require_confirmation_for_computer_actions:
                step.requires_confirmation = True

        # Security check: Prevent dangerous operations
        self._security_check_step(step)

    def _security_check_step(self, step: WorkflowStep) -> None:
        """Security check to prevent dangerous operations.

        Args:
            step: Workflow step to check

        Raises:
            WorkflowValidationError: If step violates security constraints
        """
        # Check for dangerous keywords in parameters
        dangerous_keywords = [
            "eval",
            "exec",
            "subprocess",
            "os.system",
            "shell",
            "powershell",
            "cmd",
            "import",
            "__import__",
            "compile",
            "open(",
            "write(",
            "delete",
            "remove",
            "rmdir",
            "rm -rf",
        ]

        for param_value in step.parameters.values():
            if isinstance(param_value, str):
                for keyword in dangerous_keywords:
                    if keyword in param_value.lower():
                        raise WorkflowValidationError(
                            f"Step contains potentially dangerous keyword: {keyword}"
                        )

        # Ensure tool_name is safe
        if step.tool_name:
            allowed_tools = [
                "calculator",
                "system_info",
                "datetime",
                "unit_conversion",
                "computer_use",
            ]
            if step.tool_name not in allowed_tools:
                raise WorkflowValidationError(f"Tool '{step.tool_name}' is not in allowed list")

    def replan(self, workflow: Workflow, failure_reason: str) -> Workflow:
        """Generate a new plan after a failure.

        Args:
            workflow: Existing workflow that failed
            failure_reason: Reason for the failure

        Returns:
            New workflow with replanned steps

        Raises:
            WorkflowPlanningError: If replanning fails
            WorkflowValidationError: If replan count exceeded
        """
        # Check replan limit
        self.limits.validate_replan_count(workflow.replan_count)

        # Create new workflow
        new_workflow = Workflow(goal=workflow.goal, user_id=workflow.user_id)
        new_workflow.replan_count = workflow.replan_count + 1
        new_workflow.status = WorkflowStatus.REPLANNING

        try:
            # Generate new plan (for Phase 10, use same planning logic)
            # In future phases, could use failure context to improve planning
            steps = self._generate_steps(workflow.goal)

            # Validate plan
            self.limits.validate_step_count(len(steps))
            for step in steps:
                self._validate_step(step)

            new_workflow.steps = steps
            new_workflow.status = WorkflowStatus.VALIDATING

            return new_workflow

        except Exception as exc:
            new_workflow.status = WorkflowStatus.FAILED
            new_workflow.failure_reason = str(exc)
            raise WorkflowPlanningError(f"Replanning failed: {exc}") from exc
