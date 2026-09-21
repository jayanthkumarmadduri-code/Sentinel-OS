"""Comprehensive tests for Phase 10 Bounded Autonomous Workflow Engine."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch

from app.computer.service import ComputerService
from app.core.config import Settings
from app.tools import ToolRegistry, get_default_tool_registry
from app.tools.builtin.computer_use import ComputerUseTool
from app.workflows import (
    Workflow,
    WorkflowError,
    WorkflowLimits,
    WorkflowObservation,
    WorkflowPlanner,
    WorkflowService,
    WorkflowState,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
    WorkflowVerifier,
)
from app.workflows.base import (
    WorkflowCancellationError,
    WorkflowExecutionError,
    WorkflowPlanningError,
    WorkflowValidationError,
    WorkflowVerificationError,
)
from app.workflows.executor import WorkflowExecutor
from app.workflows.executor import WorkflowExecutor


@pytest.fixture
def tool_registry():
    """Fixture for tool registry with computer_use tool."""
    registry = get_default_tool_registry()
    # Register computer_use tool for testing
    computer_tool = ComputerUseTool()
    registry.register(computer_tool)
    return registry


@pytest.fixture
def computer_service():
    """Fixture for computer service with fake devices."""
    settings = Settings(
        COMPUTER_USE_ENABLED=True,
        COMPUTER_SCREEN_MAX_WIDTH=1920,
        COMPUTER_SCREEN_MAX_HEIGHT=1080,
    )
    return ComputerService.from_settings(settings)


@pytest.fixture
def workflow_limits():
    """Fixture for workflow limits."""
    return WorkflowLimits(
        max_steps=10,
        max_retries_per_step=2,
        max_replans=1,
        max_duration_seconds=300,
        max_tool_calls=20,
        require_confirmation_for_computer_actions=True,
    )


@pytest.fixture
def workflow_planner(tool_registry, workflow_limits):
    """Fixture for workflow planner."""
    return WorkflowPlanner(
        ai_service=None,
        tool_registry=tool_registry,
        limits=workflow_limits,
    )


@pytest.fixture
def workflow_verifier():
    """Fixture for workflow verifier."""
    return WorkflowVerifier()


@pytest.fixture
def workflow_executor(tool_registry, computer_service, workflow_verifier, workflow_limits):
    """Fixture for workflow executor."""
    return WorkflowExecutor(
        tool_registry=tool_registry,
        computer_service=computer_service,
        verifier=workflow_verifier,
        limits=workflow_limits,
    )


@pytest.fixture
def workflow_service(workflow_planner, workflow_executor, tool_registry, computer_service, workflow_limits):
    """Fixture for workflow service."""
    return WorkflowService(
        planner=workflow_planner,
        executor=workflow_executor,
        ai_service=None,
        tool_registry=tool_registry,
        computer_service=computer_service,
        limits=workflow_limits,
    )


class TestWorkflowModels:
    """Tests for workflow domain models."""

    def test_workflow_creation(self):
        """Test workflow creation."""
        workflow = Workflow(goal="Test goal", user_id=1)
        assert workflow.workflow_id
        assert workflow.goal == "Test goal"
        assert workflow.user_id == 1
        assert workflow.status == WorkflowStatus.CREATED
        assert workflow.current_step_index == 0
        assert workflow.retry_count == 0
        assert workflow.replan_count == 0

    def test_workflow_step_creation(self):
        """Test workflow step creation."""
        step = WorkflowStep(
            description="Test step",
            tool_name="calculator",
            parameters={"expression": "2+2"},
        )
        assert step.step_id
        assert step.description == "Test step"
        assert step.tool_name == "calculator"
        assert step.status == WorkflowStepStatus.PENDING
        assert step.retry_count == 0

    def test_workflow_observation_creation(self):
        """Test workflow observation creation."""
        observation = WorkflowObservation(
            step_id="step-123",
            result={"success": True, "data": 4},
        )
        assert observation.step_id == "step-123"
        assert observation.result == {"success": True, "data": 4}
        assert isinstance(observation.timestamp, datetime)

    def test_workflow_get_current_step(self):
        """Test getting current step from workflow."""
        workflow = Workflow(goal="Test")
        step1 = WorkflowStep(description="Step 1")
        step2 = WorkflowStep(description="Step 2")
        workflow.steps = [step1, step2]

        assert workflow.get_current_step() == step1
        workflow.current_step_index = 1
        assert workflow.get_current_step() == step2
        workflow.current_step_index = 2
        assert workflow.get_current_step() is None

    def test_workflow_advance_step(self):
        """Test advancing workflow to next step."""
        workflow = Workflow(goal="Test")
        workflow.steps = [
            WorkflowStep(description="Step 1"),
            WorkflowStep(description="Step 2"),
        ]

        assert workflow.current_step_index == 0
        assert workflow.advance_step() is True
        assert workflow.current_step_index == 1
        assert workflow.advance_step() is False
        assert workflow.current_step_index == 1

    def test_workflow_is_complete(self):
        """Test workflow completion check."""
        workflow = Workflow(goal="Test")
        assert not workflow.is_complete()

        workflow.status = WorkflowStatus.COMPLETED
        assert workflow.is_complete()

        workflow.status = WorkflowStatus.FAILED
        assert workflow.is_complete()

        workflow.status = WorkflowStatus.CANCELLED
        assert workflow.is_complete()

    def test_workflow_can_execute(self):
        """Test workflow execution capability check."""
        workflow = Workflow(goal="Test")
        workflow.steps = [WorkflowStep(description="Step 1")]

        assert workflow.can_execute()

        workflow.status = WorkflowStatus.COMPLETED
        assert not workflow.can_execute()

        workflow.status = WorkflowStatus.READY
        workflow.current_step_index = 10
        assert not workflow.can_execute()

    def test_workflow_add_observation(self):
        """Test adding observation to workflow."""
        workflow = Workflow(goal="Test")
        observation = WorkflowObservation(step_id="step-1", result={"test": "data"})

        assert len(workflow.observations) == 0
        workflow.add_observation(observation)
        assert len(workflow.observations) == 1
        assert workflow.observations[0] == observation


class TestWorkflowState:
    """Tests for workflow state machine."""

    def test_valid_transition(self):
        """Test valid state transition."""
        assert WorkflowState.can_transition(WorkflowStatus.CREATED, WorkflowStatus.PLANNING)
        assert WorkflowState.can_transition(WorkflowStatus.PLANNING, WorkflowStatus.VALIDATING)
        assert WorkflowState.can_transition(WorkflowStatus.READY, WorkflowStatus.EXECUTING)

    def test_invalid_transition(self):
        """Test invalid state transition."""
        assert not WorkflowState.can_transition(WorkflowStatus.CREATED, WorkflowStatus.EXECUTING)
        assert not WorkflowState.can_transition(WorkflowStatus.COMPLETED, WorkflowStatus.READY)
        assert not WorkflowState.can_transition(WorkflowStatus.FAILED, WorkflowStatus.EXECUTING)

    def test_validate_transition_success(self):
        """Test successful transition validation."""
        WorkflowState.validate_transition(WorkflowStatus.CREATED, WorkflowStatus.PLANNING)
        WorkflowState.validate_transition(WorkflowStatus.READY, WorkflowStatus.EXECUTING)

    def test_validate_transition_failure(self):
        """Test failed transition validation."""
        with pytest.raises(WorkflowError):
            WorkflowState.validate_transition(WorkflowStatus.COMPLETED, WorkflowStatus.READY)

    def test_is_terminal(self):
        """Test terminal state check."""
        assert WorkflowState.is_terminal(WorkflowStatus.COMPLETED)
        assert WorkflowState.is_terminal(WorkflowStatus.FAILED)
        assert WorkflowState.is_terminal(WorkflowStatus.CANCELLED)
        assert WorkflowState.is_terminal(WorkflowStatus.TIMED_OUT)
        assert not WorkflowState.is_terminal(WorkflowStatus.READY)
        assert not WorkflowState.is_terminal(WorkflowStatus.EXECUTING)

    def test_can_continue(self):
        """Test continuation capability check."""
        assert WorkflowState.can_continue(WorkflowStatus.READY)
        assert WorkflowState.can_continue(WorkflowStatus.EXECUTING)
        assert not WorkflowState.can_continue(WorkflowStatus.COMPLETED)
        assert not WorkflowState.can_continue(WorkflowStatus.FAILED)

    def test_can_execute(self):
        """Test execution capability check."""
        assert WorkflowState.can_execute(WorkflowStatus.READY)
        assert WorkflowState.can_execute(WorkflowStatus.EXECUTING)
        assert not WorkflowState.can_execute(WorkflowStatus.PLANNING)
        assert not WorkflowState.can_execute(WorkflowStatus.COMPLETED)

    def test_requires_confirmation(self):
        """Test confirmation requirement check."""
        assert WorkflowState.requires_confirmation(WorkflowStatus.WAITING_CONFIRMATION)
        assert not WorkflowState.requires_confirmation(WorkflowStatus.READY)
        assert not WorkflowState.requires_confirmation(WorkflowStatus.EXECUTING)


class TestWorkflowLimits:
    """Tests for workflow limits enforcement."""

    def test_validate_step_count_success(self, workflow_limits):
        """Test successful step count validation."""
        workflow_limits.validate_step_count(5)
        workflow_limits.validate_step_count(10)

    def test_validate_step_count_failure(self, workflow_limits):
        """Test failed step count validation."""
        with pytest.raises(WorkflowValidationError):
            workflow_limits.validate_step_count(11)

    def test_validate_retry_count_success(self, workflow_limits):
        """Test successful retry count validation."""
        workflow_limits.validate_retry_count(0)
        workflow_limits.validate_retry_count(2)

    def test_validate_retry_count_failure(self, workflow_limits):
        """Test failed retry count validation."""
        with pytest.raises(WorkflowValidationError):
            workflow_limits.validate_retry_count(3)

    def test_validate_replan_count_success(self, workflow_limits):
        """Test successful replan count validation."""
        workflow_limits.validate_replan_count(0)
        workflow_limits.validate_replan_count(1)

    def test_validate_replan_count_failure(self, workflow_limits):
        """Test failed replan count validation."""
        with pytest.raises(WorkflowValidationError):
            workflow_limits.validate_replan_count(2)

    def test_validate_tool_call_count_success(self, workflow_limits):
        """Test successful tool call count validation."""
        workflow_limits.validate_tool_call_count(5)
        workflow_limits.validate_tool_call_count(20)

    def test_validate_tool_call_count_failure(self, workflow_limits):
        """Test failed tool call count validation."""
        with pytest.raises(WorkflowValidationError):
            workflow_limits.validate_tool_call_count(21)

    def test_validate_duration_success(self, workflow_limits):
        """Test successful duration validation."""
        start = datetime.utcnow()
        current = start + timedelta(seconds=100)
        workflow_limits.validate_duration(start, current)

    def test_validate_duration_failure(self, workflow_limits):
        """Test failed duration validation."""
        start = datetime.utcnow()
        current = start + timedelta(seconds=301)
        with pytest.raises(WorkflowError):
            workflow_limits.validate_duration(start, current)

    def test_can_retry(self, workflow_limits):
        """Test retry capability check."""
        assert workflow_limits.can_retry(0)
        assert workflow_limits.can_retry(1)
        assert not workflow_limits.can_retry(2)

    def test_can_replan(self, workflow_limits):
        """Test replan capability check."""
        assert workflow_limits.can_replan(0)
        assert not workflow_limits.can_replan(1)

    def test_can_add_step(self, workflow_limits):
        """Test step addition capability check."""
        assert workflow_limits.can_add_step(5)
        assert workflow_limits.can_add_step(9)
        assert not workflow_limits.can_add_step(10)

    def test_can_call_tool(self, workflow_limits):
        """Test tool call capability check."""
        assert workflow_limits.can_call_tool(5)
        assert workflow_limits.can_call_tool(19)
        assert not workflow_limits.can_call_tool(20)

    def test_is_within_duration(self, workflow_limits):
        """Test duration check."""
        start = datetime.utcnow()
        current = start + timedelta(seconds=100)
        assert workflow_limits.is_within_duration(start, current)

        current = start + timedelta(seconds=301)
        assert not workflow_limits.is_within_duration(start, current)


class TestWorkflowPlanner:
    """Tests for workflow planner."""

    def test_create_plan_calculator(self, workflow_planner):
        """Test creating plan for calculator operation."""
        workflow = workflow_planner.create_plan("Calculate 2+2", user_id=1)
        assert workflow.goal == "Calculate 2+2"
        assert workflow.user_id == 1
        assert workflow.status == WorkflowStatus.VALIDATING
        assert len(workflow.steps) == 1
        assert workflow.steps[0].tool_name == "calculator"

    def test_create_plan_system_info(self, workflow_planner):
        """Test creating plan for system info."""
        workflow = workflow_planner.create_plan("Get system information", user_id=1)
        assert len(workflow.steps) == 1
        assert workflow.steps[0].tool_name == "system_info"

    def test_create_plan_datetime(self, workflow_planner):
        """Test creating plan for datetime operation."""
        workflow = workflow_planner.create_plan("What time is it", user_id=1)
        assert len(workflow.steps) == 1
        assert workflow.steps[0].tool_name == "datetime"

    def test_create_plan_unit_conversion(self, workflow_planner):
        """Test creating plan for unit conversion."""
        workflow = workflow_planner.create_plan("Convert 100 Celsius to Fahrenheit", user_id=1)
        assert len(workflow.steps) == 1
        assert workflow.steps[0].tool_name == "unit_conversion"

    def test_create_plan_conversation(self, workflow_planner):
        """Test creating plan for conversation-only request."""
        workflow = workflow_planner.create_plan("Hello, how are you?", user_id=1)
        assert len(workflow.steps) == 1
        assert workflow.steps[0].tool_name is None

    def test_create_plan_step_count_limit(self, workflow_planner):
        """Test that plan respects step count limit."""
        # This test ensures the planner generates plans within limits
        workflow = workflow_planner.create_plan("Calculate 2+2", user_id=1)
        assert len(workflow.steps) <= workflow_planner.limits.max_steps

    def test_validate_step_success(self, workflow_planner):
        """Test successful step validation."""
        step = WorkflowStep(
            description="Test",
            tool_name="calculator",
            parameters={"operation": "add", "a": 2, "b": 2},
        )
        workflow_planner._validate_step(step)  # Should not raise

    def test_validate_step_unknown_tool(self, workflow_planner):
        """Test validation fails for unknown tool."""
        step = WorkflowStep(
            description="Test",
            tool_name="unknown_tool",
            parameters={},
        )
        with pytest.raises(WorkflowValidationError):
            workflow_planner._validate_step(step)

    def test_security_check_dangerous_keyword(self, workflow_planner):
        """Test security check rejects dangerous keywords."""
        step = WorkflowStep(
            description="Test",
            tool_name="calculator",
            parameters={"operation": "add", "a": 2, "b": "eval('dangerous')"},
        )
        with pytest.raises(WorkflowValidationError):
            workflow_planner._security_check_step(step)

    def test_security_check_unallowed_tool(self, workflow_planner):
        """Test security check rejects unallowed tools."""
        step = WorkflowStep(
            description="Test",
            tool_name="dangerous_tool",
            parameters={},
        )
        with pytest.raises(WorkflowValidationError):
            workflow_planner._security_check_step(step)

    def test_replan_success(self, workflow_planner):
        """Test successful replanning."""
        original_workflow = workflow_planner.create_plan("Calculate 2+2", user_id=1)
        new_workflow = workflow_planner.replan(original_workflow, "Step failed")
        assert new_workflow.replan_count == 1
        assert new_workflow.status == WorkflowStatus.VALIDATING

    def test_replan_limit_exceeded(self, workflow_planner):
        """Test replan limit enforcement."""
        original_workflow = workflow_planner.create_plan("Calculate 2+2", user_id=1)
        original_workflow.replan_count = 2  # Exceed limit (max is 1)
        with pytest.raises(WorkflowValidationError):
            workflow_planner.replan(original_workflow, "Step failed")


class TestWorkflowVerifier:
    """Tests for workflow verifier."""

    def test_verify_calculator_success(self, workflow_verifier):
        """Test successful calculator verification."""
        step = WorkflowStep(tool_name="calculator", parameters={})
        observation = WorkflowObservation(
            step_id="step-1",
            result={"success": True, "data": 4},
        )
        is_verified, error = workflow_verifier.verify_step(step, observation)
        assert is_verified is True
        assert error is None

    def test_verify_calculator_failure(self, workflow_verifier):
        """Test failed calculator verification."""
        step = WorkflowStep(tool_name="calculator", parameters={})
        observation = WorkflowObservation(
            step_id="step-1",
            result={"success": False, "error": "Calculation failed"},
        )
        is_verified, error = workflow_verifier.verify_step(step, observation)
        assert is_verified is False
        assert error is not None

    def test_verify_system_info_success(self, workflow_verifier):
        """Test successful system info verification."""
        step = WorkflowStep(tool_name="system_info", parameters={})
        observation = WorkflowObservation(
            step_id="step-1",
            result={"success": True, "data": {"cpu": "Intel", "memory": "16GB"}},
        )
        is_verified, error = workflow_verifier.verify_step(step, observation)
        assert is_verified is True

    def test_verify_datetime_success(self, workflow_verifier):
        """Test successful datetime verification."""
        step = WorkflowStep(tool_name="datetime", parameters={})
        observation = WorkflowObservation(
            step_id="step-1",
            result={"success": True, "data": {"date": "2024-01-01", "time": "12:00"}},
        )
        is_verified, error = workflow_verifier.verify_step(step, observation)
        assert is_verified is True

    def test_verify_unit_conversion_success(self, workflow_verifier):
        """Test successful unit conversion verification."""
        step = WorkflowStep(tool_name="unit_conversion", parameters={})
        observation = WorkflowObservation(
            step_id="step-1",
            result={"success": True, "data": {"value": 212, "from_unit": "C", "to_unit": "F"}},
        )
        is_verified, error = workflow_verifier.verify_step(step, observation)
        assert is_verified is True

    def test_verify_conversation_step(self, workflow_verifier):
        """Test verification of conversation-only step."""
        step = WorkflowStep(tool_name=None, parameters={})
        observation = WorkflowObservation(
            step_id="step-1",
            result={"success": True, "data": "Conversation completed"},
        )
        is_verified, error = workflow_verifier.verify_step(step, observation)
        assert is_verified is True


class TestWorkflowExecutor:
    """Tests for workflow executor."""

    def test_execute_step_conversation(self, workflow_executor):
        """Test executing conversation-only step."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(description="Conversation step", tool_name=None)
        workflow.steps = [step]

        workflow_executor.execute_step(workflow, step)
        assert step.status == WorkflowStepStatus.COMPLETED
        assert workflow.tool_call_count == 0

    def test_execute_step_tool(self, workflow_executor):
        """Test executing tool step."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Calculator step",
            tool_name="calculator",
            parameters={"operation": "add", "a": 2, "b": 2},
        )
        workflow.steps = [step]

        workflow_executor.execute_step(workflow, step)
        assert step.status == WorkflowStepStatus.COMPLETED
        assert workflow.tool_call_count == 1

    def test_execute_step_confirmation_required(self, workflow_executor):
        """Test step requiring confirmation."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Computer step",
            tool_name="computer_use",
            parameters={"action_type": "mouse_click", "parameters": {"x": 100, "y": 100}},
            requires_confirmation=True,
            confirmation_granted=False,
        )
        workflow.steps = [step]

        workflow_executor.execute_step(workflow, step)
        assert workflow.status == WorkflowStatus.WAITING_CONFIRMATION
        assert step.status == WorkflowStepStatus.PENDING

    def test_execute_step_with_confirmation_granted(self, workflow_executor):
        """Test step with confirmation granted."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Computer step",
            tool_name="computer_use",
            parameters={"action_type": "mouse_click", "parameters": {"x": 100, "y": 100}},
            requires_confirmation=True,
            confirmation_granted=True,
        )
        workflow.steps = [step]

        workflow_executor.execute_step(workflow, step)
        assert step.status == WorkflowStepStatus.COMPLETED

    def test_advance_workflow(self, workflow_executor):
        """Test advancing workflow."""
        workflow = Workflow(goal="Test", user_id=1)
        workflow.steps = [
            WorkflowStep(description="Step 1"),
            WorkflowStep(description="Step 2"),
        ]

        assert workflow.current_step_index == 0
        assert workflow_executor.advance_workflow(workflow) is True
        assert workflow.current_step_index == 1
        assert workflow.status == WorkflowStatus.READY

    def test_advance_workflow_completion(self, workflow_executor):
        """Test workflow completion on last step."""
        workflow = Workflow(goal="Test", user_id=1)
        workflow.steps = [WorkflowStep(description="Step 1")]
        workflow.current_step_index = 0

        assert workflow_executor.advance_workflow(workflow) is False
        assert workflow.status == WorkflowStatus.COMPLETED

    def test_can_retry_step(self, workflow_executor):
        """Test retry capability check."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(description="Test")
        workflow.steps = [step]

        assert workflow_executor.can_retry_step(workflow, step)
        step.retry_count = 2
        assert not workflow_executor.can_retry_step(workflow, step)

    def test_retry_step(self, workflow_executor):
        """Test retrying a step."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Test",
            status=WorkflowStepStatus.FAILED,
            error="Test error",
        )
        workflow.steps = [step]

        workflow_executor.retry_step(workflow, step)
        assert step.retry_count == 1
        assert step.status == WorkflowStepStatus.PENDING
        assert step.error is None
        assert workflow.retry_count == 1

    def test_confirm_step(self, workflow_executor):
        """Test confirming a step."""
        workflow = Workflow(goal="Test", user_id=1)
        workflow.status = WorkflowStatus.WAITING_CONFIRMATION
        step = WorkflowStep(
            description="Test",
            requires_confirmation=False,
        )
        workflow.steps = [step]

        workflow_executor.confirm_step(workflow, step)
        assert step.confirmation_granted is True
        assert workflow.status == WorkflowStatus.READY


class TestWorkflowService:
    """Tests for workflow service."""

    def test_create_workflow(self, workflow_service):
        """Test creating a workflow."""
        # Manually enable workflow for testing
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Calculate 2+2", user_id=1)
            assert workflow.goal == "Calculate 2+2"
            assert workflow.user_id == 1
            assert workflow.status == WorkflowStatus.READY
            assert len(workflow.steps) > 0
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_create_workflow_empty_goal(self, workflow_service):
        """Test creating workflow with empty goal fails."""
        with pytest.raises(WorkflowError):
            workflow_service.create_workflow("", user_id=1)

    def test_get_workflow(self, workflow_service):
        """Test getting a workflow."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            created = workflow_service.create_workflow("Test", user_id=1)
            retrieved = workflow_service.get_workflow(created.workflow_id, user_id=1)
            assert retrieved is not None
            assert retrieved.workflow_id == created.workflow_id
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_get_workflow_user_isolation(self, workflow_service):
        """Test user isolation for workflow access."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            created = workflow_service.create_workflow("Test", user_id=1)
            retrieved = workflow_service.get_workflow(created.workflow_id, user_id=2)
            assert retrieved is None
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_get_workflow_not_found(self, workflow_service):
        """Test getting non-existent workflow."""
        retrieved = workflow_service.get_workflow("non-existent", user_id=1)
        assert retrieved is None

    def test_execute_workflow_success(self, workflow_service):
        """Test successful workflow execution."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Calculate 2+2", user_id=1)
            executed = workflow_service.execute_workflow(workflow.workflow_id, user_id=1)
            assert executed.status == WorkflowStatus.COMPLETED
            assert executed.final_result is not None
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_execute_workflow_not_ready(self, workflow_service):
        """Test executing workflow not in ready state."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Test", user_id=1)
            workflow.status = WorkflowStatus.COMPLETED
            with pytest.raises(WorkflowError):
                workflow_service.execute_workflow(workflow.workflow_id, user_id=1)
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_cancel_workflow(self, workflow_service):
        """Test cancelling a workflow."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Test", user_id=1)
            cancelled = workflow_service.cancel_workflow(workflow.workflow_id, user_id=1)
            assert cancelled.status == WorkflowStatus.CANCELLED
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_cancel_workflow_terminal_state(self, workflow_service):
        """Test cancelling workflow in terminal state fails."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Test", user_id=1)
            workflow.status = WorkflowStatus.COMPLETED
            with pytest.raises(WorkflowError):
                workflow_service.cancel_workflow(workflow.workflow_id, user_id=1)
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_confirm_step(self, workflow_service):
        """Test confirming a step."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Test", user_id=1)
            workflow.status = WorkflowStatus.WAITING_CONFIRMATION
            step = workflow.get_current_step()
            if step:
                confirmed = workflow_service.confirm_step(workflow.workflow_id, step.step_id, user_id=1)
                assert confirmed.status == WorkflowStatus.READY
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_resume_workflow(self, workflow_service):
        """Test resuming a workflow."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Calculate 2+2", user_id=1)
            workflow.status = WorkflowStatus.READY
            resumed = workflow_service.resume_workflow(workflow.workflow_id, user_id=1)
            assert resumed.status == WorkflowStatus.COMPLETED
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled

    def test_list_workflows(self, workflow_service):
        """Test listing workflows."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow_service.create_workflow("Test 1", user_id=1)
            workflow_service.create_workflow("Test 2", user_id=1)
            workflow_service.create_workflow("Test 3", user_id=2)

            user1_workflows = workflow_service.list_workflows(user_id=1)
            assert len(user1_workflows) == 2

            all_workflows = workflow_service.list_workflows(user_id=None)
            assert len(all_workflows) == 3
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled


class TestWorkflowSecurity:
    """Security regression tests for workflow system."""

    def test_workflow_cannot_execute_arbitrary_code(self, workflow_planner):
        """Test workflow cannot execute arbitrary code."""
        step = WorkflowStep(
            description="Test",
            tool_name="calculator",
            parameters={"expression": "__import__('os').system('ls')"},
        )
        with pytest.raises(WorkflowValidationError):
            workflow_planner._security_check_step(step)

    def test_workflow_cannot_execute_shell_commands(self, workflow_planner):
        """Test workflow cannot execute shell commands."""
        step = WorkflowStep(
            description="Test",
            tool_name="calculator",
            parameters={"expression": "subprocess.run(['ls', '-la'])"},
        )
        with pytest.raises(WorkflowValidationError):
            workflow_planner._security_check_step(step)

    def test_workflow_cannot_bypass_permissions(self, workflow_executor):
        """Test workflow cannot bypass tool permissions."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Test",
            tool_name="unknown_tool",  # Not in registry
            parameters={},
        )
        workflow.steps = [step]

        with pytest.raises((WorkflowExecutionError, WorkflowValidationError)):
            workflow_executor.execute_step(workflow, step)

    def test_workflow_cannot_bypass_confirmation(self, workflow_executor):
        """Test workflow cannot bypass confirmation requirement."""
        workflow = Workflow(goal="Test", user_id=1)
        step = WorkflowStep(
            description="Test",
            tool_name="computer_use",
            parameters={"action_type": "mouse_click", "parameters": {"x": 100, "y": 100}},
            requires_confirmation=True,
            confirmation_granted=False,  # Not granted
        )
        workflow.steps = [step]

        workflow_executor.execute_step(workflow, step)
        assert workflow.status == WorkflowStatus.WAITING_CONFIRMATION
        assert step.status == WorkflowStepStatus.PENDING

    def test_workflow_always_terminates_under_bounds(self, workflow_service):
        """Test workflow always terminates under configured bounds."""
        import app.workflows.service as service_module
        original_enabled = service_module.settings.WORKFLOW_ENABLED
        service_module.settings.WORKFLOW_ENABLED = True

        try:
            workflow = workflow_service.create_workflow("Calculate 2+2", user_id=1)
            executed = workflow_service.execute_workflow(workflow.workflow_id, user_id=1)
            assert executed.is_terminal()
            assert executed.status in [WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED]
        finally:
            service_module.settings.WORKFLOW_ENABLED = original_enabled
