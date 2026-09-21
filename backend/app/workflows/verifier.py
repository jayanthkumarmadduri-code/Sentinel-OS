"""Workflow verifier for step-level verification."""

from typing import Any

from app.core.logging import get_logger
from app.workflows.base import WorkflowVerificationError
from app.workflows.models import WorkflowObservation, WorkflowStep

logger = get_logger(__name__)


class WorkflowVerifier:
    """Verifies that workflow steps achieve their intended results."""

    def __init__(self, vision_service: Any = None):
        """Initialize workflow verifier.

        Args:
            vision_service: Optional VisionService for visual verification
        """
        self.vision_service = vision_service

    def verify_step(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Verify that a step achieved its intended result.

        Args:
            step: Workflow step that was executed
            observation: Observation from step execution

        Returns:
            (is_verified, error_message) tuple
        """
        try:
            # If step has no tool (conversation-only), it's automatically verified
            if step.tool_name is None:
                return True, None

            # Verify based on tool type
            if step.tool_name == "calculator":
                return self._verify_calculator(step, observation)
            elif step.tool_name == "system_info":
                return self._verify_system_info(step, observation)
            elif step.tool_name == "datetime":
                return self._verify_datetime(step, observation)
            elif step.tool_name == "unit_conversion":
                return self._verify_unit_conversion(step, observation)
            elif step.tool_name == "computer_use":
                return self._verify_computer_use(step, observation)
            else:
                # For unknown tools, perform basic verification
                return self._verify_generic(step, observation)

        except Exception as exc:
            logger.error("Step verification failed: %s", exc)
            return False, f"Verification error: {str(exc)}"

    def _verify_calculator(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Verify calculator step result.

        For Phase 10, basic verification: check that result is numeric.
        """
        result = observation.result

        if result is None:
            return False, "Calculator produced no result"

        if isinstance(result, dict):
            # Check for success flag and data
            if not result.get("success", False):
                return False, result.get("error", "Calculator execution failed")

            data = result.get("data")
            if data is None:
                return False, "Calculator produced no data"

            # Calculator returns a dict with operation, a, b, result
            # Check that the actual result field is numeric
            if isinstance(data, dict):
                actual_result = data.get("result")
                if actual_result is None:
                    return False, "Calculator result field is missing"
                if not isinstance(actual_result, (int, float)):
                    return False, f"Calculator result is not numeric: {type(actual_result)}"
                return True, None

            # Check that data is numeric (direct result)
            if not isinstance(data, (int, float)):
                return False, f"Calculator result is not numeric: {type(data)}"

            return True, None

        # Direct numeric result
        if isinstance(result, (int, float)):
            return True, None

        return False, f"Unexpected calculator result type: {type(result)}"

    def _verify_system_info(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Verify system info step result.

        For Phase 10, basic verification: check that result contains expected fields.
        """
        result = observation.result

        if result is None:
            return False, "System info produced no result"

        if isinstance(result, dict):
            if not result.get("success", False):
                return False, result.get("error", "System info execution failed")

            data = result.get("data")
            if data is None:
                return False, "System info produced no data"

            # Check for expected system info fields
            if not isinstance(data, dict):
                return False, f"System info data is not a dict: {type(data)}"

            # At least one expected field should be present
            expected_fields = ["cpu", "memory", "disk", "os", "hostname"]
            has_expected_field = any(field in data for field in expected_fields)

            if not has_expected_field:
                return False, "System info missing expected fields"

            return True, None

        return False, f"Unexpected system info result type: {type(result)}"

    def _verify_datetime(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Verify datetime step result.

        For Phase 10, basic verification: check that result contains date/time info.
        """
        result = observation.result

        if result is None:
            return False, "Datetime produced no result"

        if isinstance(result, dict):
            if not result.get("success", False):
                return False, result.get("error", "Datetime execution failed")

            data = result.get("data")
            if data is None:
                return False, "Datetime produced no data"

            # Check for expected datetime fields
            if not isinstance(data, dict):
                return False, f"Datetime data is not a dict: {type(data)}"

            # At least one expected field should be present
            expected_fields = ["date", "time", "timestamp", "iso"]
            has_expected_field = any(field in data for field in expected_fields)

            if not has_expected_field:
                return False, "Datetime missing expected fields"

            return True, None

        return False, f"Unexpected datetime result type: {type(result)}"

    def _verify_unit_conversion(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Verify unit conversion step result.

        For Phase 10, basic verification: check that result contains converted value.
        """
        result = observation.result

        if result is None:
            return False, "Unit conversion produced no result"

        if isinstance(result, dict):
            if not result.get("success", False):
                return False, result.get("error", "Unit conversion execution failed")

            data = result.get("data")
            if data is None:
                return False, "Unit conversion produced no data"

            # Check for expected conversion fields
            if not isinstance(data, dict):
                return False, f"Unit conversion data is not a dict: {type(data)}"

            # At least one expected field should be present
            expected_fields = ["value", "from_unit", "to_unit", "result"]
            has_expected_field = any(field in data for field in expected_fields)

            if not has_expected_field:
                return False, "Unit conversion missing expected fields"

            return True, None

        return False, f"Unexpected unit conversion result type: {type(result)}"

    def _verify_computer_use(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Verify computer use step result.

        For Phase 10, basic verification: check that action executed successfully.
        Visual verification through VisionService can be added in future phases.
        """
        result = observation.result

        if result is None:
            return False, "Computer use produced no result"

        if isinstance(result, dict):
            if not result.get("success", False):
                return False, result.get("error", "Computer use execution failed")

            # Basic verification: action executed
            # In future phases, could use VisionService to verify UI state
            return True, None

        return False, f"Unexpected computer use result type: {type(result)}"

    def _verify_generic(self, step: WorkflowStep, observation: WorkflowObservation) -> tuple[bool, str | None]:
        """Generic verification for unknown tools.

        For Phase 10, basic verification: check that result exists and has success flag.
        """
        result = observation.result

        if result is None:
            return False, "Tool produced no result"

        if isinstance(result, dict):
            if not result.get("success", False):
                return False, result.get("error", "Tool execution failed")

            return True, None

        # Non-dict result is considered successful if not None
        return True, None
