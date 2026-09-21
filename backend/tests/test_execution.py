import pytest

from app.orchestrator.execution import ExecutionObservation, ExecutionState, ExecutionStatus
from app.orchestrator.verifier import ToolVerifier


class TestExecutionState:
    def test_execution_state_initialization(self):
        state = ExecutionState()
        assert state.status == ExecutionStatus.PLANNED
        assert state.execution_count == 0
        assert state.tool_results == []
        assert state.verification_status == "pending"

    def test_execution_state_with_custom_values(self):
        state = ExecutionState(
            status=ExecutionStatus.EXECUTING,
            intent="question",
            selected_tool="system_info",
        )
        assert state.status == ExecutionStatus.EXECUTING
        assert state.intent == "question"
        assert state.selected_tool == "system_info"

    def test_can_execute_within_limit(self):
        state = ExecutionState()
        assert state.can_execute() is True
        state.increment_execution()
        assert state.can_execute() is True
        state.increment_execution()
        assert state.can_execute() is True

    def test_cannot_execute_beyond_limit(self):
        state = ExecutionState()
        state.increment_execution()
        state.increment_execution()
        state.increment_execution()
        assert state.can_execute() is False

    def test_can_replan_within_limit(self):
        state = ExecutionState()
        assert state.can_replan() is True
        state.increment_execution()
        assert state.can_replan() is False

    def test_increment_execution(self):
        state = ExecutionState()
        assert state.execution_count == 0
        state.increment_execution()
        assert state.execution_count == 1
        state.increment_execution()
        assert state.execution_count == 2

    def test_add_observation(self):
        state = ExecutionState()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data={"os": "Windows"},
        )
        state.add_observation(observation)
        assert len(state.tool_results) == 1
        assert state.tool_results[0].tool_name == "system_info"

    def test_max_executions_constant(self):
        state = ExecutionState()
        assert state.MAX_EXECUTIONS == 3

    def test_max_replans_constant(self):
        state = ExecutionState()
        assert state.MAX_REPLANS == 1


class TestExecutionObservation:
    def test_observation_creation(self):
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data={"key": "value"},
        )
        assert observation.tool_name == "system_info"
        assert observation.success is True
        assert observation.data == {"key": "value"}
        assert observation.error is None

    def test_observation_with_error(self):
        observation = ExecutionObservation(
            tool_name="system_info",
            success=False,
            error="Tool failed",
        )
        assert observation.success is False
        assert observation.error == "Tool failed"
        assert observation.data is None


class TestToolVerifier:
    def test_verifier_initialization(self):
        verifier = ToolVerifier()
        assert verifier is not None

    def test_verify_failed_execution(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=False,
            error="Failed",
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is False
        assert "failed" in error.lower()

    def test_verify_no_data(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data=None,
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is False
        assert "no data" in error.lower()

    def test_verify_system_info_success(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data={
                "operating_system": "Windows",
                "python_version": "3.12.0",
            },
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is True
        assert error is None

    def test_verify_system_info_missing_required_field(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data={
                "operating_system": "Windows",
                # Missing python_version
            },
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is False
        assert "missing" in error.lower()

    def test_verify_system_info_not_dict(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data="not a dict",
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is False
        assert "dictionary" in error.lower()

    def test_verify_system_info_sensitive_data_detection(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="system_info",
            success=True,
            data={
                "operating_system": "Windows",
                "python_version": "3.12.0",
                "password": "secret123",  # Sensitive data
            },
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is False
        assert "sensitive" in error.lower()

    def test_verify_generic_tool_success(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="other_tool",
            success=True,
            data={"result": "success"},
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is True
        assert error is None

    def test_verify_generic_tool_empty_data(self):
        verifier = ToolVerifier()
        observation = ExecutionObservation(
            tool_name="other_tool",
            success=True,
            data="",
        )
        is_valid, error = verifier.verify(observation)
        assert is_valid is False
        assert "empty" in error.lower()


class TestExecutionStatus:
    def test_execution_status_enum(self):
        assert ExecutionStatus.PLANNED == "planned"
        assert ExecutionStatus.VALIDATING == "validating"
        assert ExecutionStatus.EXECUTING == "executing"
        assert ExecutionStatus.OBSERVING == "observing"
        assert ExecutionStatus.VERIFYING == "verifying"
        assert ExecutionStatus.COMPLETED == "completed"
        assert ExecutionStatus.FAILED == "failed"
        assert ExecutionStatus.AWAITING_REPLAN == "awaiting_replan"
