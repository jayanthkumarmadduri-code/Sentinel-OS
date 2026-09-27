"""API routes for workflow endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.computer.service import get_computer_service
from app.confirmation import (
    CONSUME_EXPIRED,
    CONSUME_HASH_MISMATCH,
    CONSUME_NOT_FOUND,
    CONSUME_NOT_PENDING,
    CONSUME_OK,
    CONSUME_WRONG_USER,
    ConfirmationService,
    compute_request_hash,
    workflow_request_payload,
)
from app.confirmation.service import RESOURCE_WORKFLOW_STEP
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database import get_db
from app.models.user import User
from app.schemas.workflow import (
    WorkflowConfirmRequest,
    WorkflowCreateRequest,
    WorkflowErrorResponse,
    WorkflowResponse,
)
from app.tools import get_default_tool_registry
from app.workflows import WorkflowService, WorkflowVerifier
from app.workflows.executor import WorkflowExecutor
from app.workflows.limits import WorkflowLimits
from app.workflows.planner import WorkflowPlanner

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/workflows", tags=["Workflows"])


def get_workflow_service() -> WorkflowService:
    """Dependency to get WorkflowService instance if enabled."""
    if not settings.WORKFLOW_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Workflow is disabled in configuration",
        )

    try:
        # Initialize workflow components
        limits = WorkflowLimits.from_settings(settings)
        tool_registry = get_default_tool_registry()
        computer_service = get_computer_service()
        verifier = WorkflowVerifier()

        # Create planner
        planner = WorkflowPlanner(
            ai_service=None,  # No AI service for Phase 10 deterministic planning
            tool_registry=tool_registry,
            limits=limits,
        )

        # Create executor
        executor = WorkflowExecutor(
            tool_registry=tool_registry,
            computer_service=computer_service,
            verifier=verifier,
            limits=limits,
        )

        # Create service
        return WorkflowService(
            planner=planner,
            executor=executor,
            ai_service=None,
            tool_registry=tool_registry,
            computer_service=computer_service,
            limits=limits,
        )

    except Exception as exc:
        logger.error("Failed to initialize workflow service: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Workflow service is currently unavailable",
        ) from exc


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreateRequest,
    current_user: User = Depends(get_current_user),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> WorkflowResponse:
    """Create a new workflow from a user goal."""
    logger.debug("Creating workflow for user %s: %s", current_user.username, payload.goal)

    try:
        workflow = workflow_service.create_workflow(
            goal=payload.goal,
            user_id=current_user.id,
        )
        return _workflow_to_response(workflow)

    except Exception as exc:
        logger.error("Workflow creation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/{workflow_id}", response_model=WorkflowResponse)
def get_workflow(
    workflow_id: str,
    current_user: User = Depends(get_current_user),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> WorkflowResponse:
    """Get a workflow by ID."""
    logger.debug("Getting workflow %s for user %s", workflow_id, current_user.username)

    workflow = workflow_service.get_workflow(workflow_id, user_id=current_user.id)

    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    return _workflow_to_response(workflow)


@router.post("/{workflow_id}/execute", response_model=WorkflowResponse)
def execute_workflow(
    workflow_id: str,
    current_user: User = Depends(get_current_user),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> WorkflowResponse:
    """Execute a workflow step by step."""
    logger.debug("Executing workflow %s for user %s", workflow_id, current_user.username)

    try:
        workflow = workflow_service.execute_workflow(workflow_id, user_id=current_user.id)
        return _workflow_to_response(workflow)

    except Exception as exc:
        logger.error("Workflow execution failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/{workflow_id}/cancel", response_model=WorkflowResponse)
def cancel_workflow(
    workflow_id: str,
    current_user: User = Depends(get_current_user),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> WorkflowResponse:
    """Cancel a workflow."""
    logger.debug("Cancelling workflow %s for user %s", workflow_id, current_user.username)

    try:
        workflow = workflow_service.cancel_workflow(workflow_id, user_id=current_user.id)
        return _workflow_to_response(workflow)

    except Exception as exc:
        logger.error("Workflow cancellation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/{workflow_id}/confirm", response_model=WorkflowResponse)
def confirm_step(
    workflow_id: str,
    payload: WorkflowConfirmRequest,
    current_user: User = Depends(get_current_user),
    workflow_service: WorkflowService = Depends(get_workflow_service),
    db: Session = Depends(get_db),
) -> WorkflowResponse:
    """Grant confirmation for a step requiring confirmation.

    Phase 12B: the step's server-bound confirmation is consumed atomically
    before the executor marks the step confirmed. The confirm request never
    carries action parameters.
    """
    logger.debug(
        "Confirming step %s in workflow %s for user %s",
        payload.step_id,
        workflow_id,
        current_user.username,
    )

    try:
        workflow = workflow_service.get_workflow(workflow_id, user_id=current_user.id)
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Workflow not found",
            )

        step = workflow.get_current_step()
        if not step or step.step_id != payload.step_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Step not found or not current: {payload.step_id}",
            )

        # Consume the server-bound confirmation before confirming the step.
        if step.requires_confirmation:
            if not payload.confirmation_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="confirmation_id is required for confirmation-gated steps",
                )

            request_hash = compute_request_hash(
                workflow_request_payload(
                    workflow.workflow_id,
                    step.step_id,
                    step.tool_name,
                    step.parameters,
                )
            )
            result_code, _record = ConfirmationService.consume(
                db,
                confirmation_id=payload.confirmation_id,
                user_id=current_user.id,
                request_hash=request_hash,
            )
            if result_code != CONSUME_OK:
                detail = {
                    CONSUME_NOT_FOUND: "Confirmation not found",
                    CONSUME_WRONG_USER: "Confirmation belongs to another user",
                    CONSUME_EXPIRED: "Confirmation expired",
                    CONSUME_NOT_PENDING: "Confirmation is not pending",
                    CONSUME_HASH_MISMATCH: "Confirmation does not match this step",
                }.get(result_code, "Confirmation could not be consumed")
                code = {
                    CONSUME_NOT_FOUND: status.HTTP_404_NOT_FOUND,
                    CONSUME_WRONG_USER: status.HTTP_403_FORBIDDEN,
                    CONSUME_EXPIRED: status.HTTP_410_GONE,
                    CONSUME_NOT_PENDING: status.HTTP_409_CONFLICT,
                    CONSUME_HASH_MISMATCH: status.HTTP_409_CONFLICT,
                }.get(result_code, status.HTTP_400_BAD_REQUEST)
                raise HTTPException(status_code=code, detail=detail)

        workflow = workflow_service.confirm_step(
            workflow_id=workflow_id,
            step_id=payload.step_id,
            user_id=current_user.id,
        )
        return _workflow_to_response(workflow)

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Step confirmation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/{workflow_id}/resume", response_model=WorkflowResponse)
def resume_workflow(
    workflow_id: str,
    current_user: User = Depends(get_current_user),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> WorkflowResponse:
    """Resume a workflow after confirmation."""
    logger.debug("Resuming workflow %s for user %s", workflow_id, current_user.username)

    try:
        workflow = workflow_service.resume_workflow(workflow_id, user_id=current_user.id)
        return _workflow_to_response(workflow)

    except Exception as exc:
        logger.error("Workflow resume failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


def _workflow_to_response(workflow) -> WorkflowResponse:
    """Convert workflow domain model to API response."""
    from app.schemas.workflow import (
        WorkflowObservationResponse,
        WorkflowStepResponse,
    )

    steps_response = [
        WorkflowStepResponse(
            step_id=step.step_id,
            description=step.description,
            tool_name=step.tool_name,
            parameters=step.parameters,
            status=step.status.value,
            retry_count=step.retry_count,
            observation=step.observation,
            verification_result=step.verification_result,
            error=step.error,
            requires_confirmation=step.requires_confirmation,
            confirmation_granted=step.confirmation_granted,
            confirmation_id=step.confirmation_id,
        )
        for step in workflow.steps
    ]

    observations_response = [
        WorkflowObservationResponse(
            step_id=obs.step_id,
            result=obs.result,
            timestamp=obs.timestamp,
            metadata=obs.metadata,
        )
        for obs in workflow.observations
    ]

    return WorkflowResponse(
        workflow_id=workflow.workflow_id,
        user_id=workflow.user_id,
        goal=workflow.goal,
        status=workflow.status.value,
        steps=steps_response,
        current_step_index=workflow.current_step_index,
        created_at=workflow.created_at,
        updated_at=workflow.updated_at,
        retry_count=workflow.retry_count,
        replan_count=workflow.replan_count,
        observations=observations_response,
        final_result=workflow.final_result,
        failure_reason=workflow.failure_reason,
        tool_call_count=workflow.tool_call_count,
    )
