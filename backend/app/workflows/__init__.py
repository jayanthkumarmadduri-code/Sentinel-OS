"""Bounded autonomous workflow engine for SentinelOS.

This module provides a controlled workflow system that allows Sentinel to:
- Receive user objectives
- Create bounded multi-step plans
- Execute steps using existing tools/computer capabilities
- Observe results and verify each step
- Recover from bounded failures with retry/replanning
- Produce final results with hard safety bounds

Phase 10: Bounded Autonomous Workflow Engine
"""

from app.workflows.base import WorkflowError, WorkflowValidationError
from app.workflows.executor import WorkflowExecutor
from app.workflows.limits import WorkflowLimits
from app.workflows.models import (
    Workflow,
    WorkflowObservation,
    WorkflowStep,
    WorkflowStepStatus,
    WorkflowStatus,
)
from app.workflows.planner import WorkflowPlanner
from app.workflows.service import WorkflowService
from app.workflows.state import WorkflowState
from app.workflows.verifier import WorkflowVerifier

__all__ = [
    "WorkflowError",
    "WorkflowValidationError",
    "WorkflowExecutor",
    "WorkflowLimits",
    "Workflow",
    "WorkflowObservation",
    "WorkflowStep",
    "WorkflowStepStatus",
    "WorkflowStatus",
    "WorkflowPlanner",
    "WorkflowService",
    "WorkflowState",
    "WorkflowVerifier",
]
