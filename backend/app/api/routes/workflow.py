"""
Workflow API endpoints for agentic GIS multi-step spatial analysis.

Enables users to create, plan, execute, and manage complex spatial analysis workflows.
"""
import asyncio
import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, WebSocket, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, require_scope
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.models.workflow import WorkflowStatus
from app.schemas.workflow import (
    WorkflowApprovalRequest,
    WorkflowCreateRequest,
    WorkflowErrorResponse,
    WorkflowExecuteRequest,
    WorkflowFinalResult,
    WorkflowListResponse,
    WorkflowProgressResponse,
    WorkflowResponse,
    WorkflowSummaryResponse,
)
from app.services.agents.executor import get_workflow_executor
from app.services.agents.planner import get_workflow_planner
from app.services.agents.state_manager import get_state_manager
from app.services.layers.layer_service import get_layer_service
from app.services.llm.prompts import LayerInfo
from app.services.tasks import get_background_task_service

logger = logging.getLogger(__name__)

router = APIRouter()

# Rate limiter instance
limiter = Limiter(key_func=get_remote_address)


@router.post("/workflow", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/hour")
async def create_workflow(
    request: Request,  # Required for rate limiter
    workflow_request: WorkflowCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    scoped_user: User = Depends(require_scope("query")),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """
    Create a new workflow from a natural language goal.

    The system will analyze the goal and create a step-by-step plan.
    The plan must be approved before execution.

    Args:
        request: Workflow creation request with goal

    Returns:
        Created workflow with generated plan
    """
    planner = get_workflow_planner()
    state_manager = get_state_manager()
    layer_service = get_layer_service()

    try:
        # Check if user has exceeded max workflow history limit
        total_workflows = await state_manager.count_total_workflows(db, current_user.id)
        if total_workflows >= settings.max_workflow_history_per_user:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Maximum workflow history limit ({settings.max_workflow_history_per_user}) reached. Please delete some workflows before creating new ones."
            )

        # Create workflow record
        workflow = await state_manager.create_workflow(
            db=db,
            user_id=current_user.id,
            goal=workflow_request.goal,
        )

        # Get user's layers for planning context
        user_layers = None
        user_layer_records = await layer_service.get_user_layers(db, current_user.id)
        if user_layer_records:
            user_layers = [
                LayerInfo(
                    table_name=layer.get_table_name(),
                    display_name=layer.display_name,
                    description=layer.description,
                    geometry_type=layer.geometry_type,
                    columns=layer.columns or [],
                )
                for layer in user_layer_records
            ]

        # Generate plan
        plan = await planner.create_plan(
            goal=workflow_request.goal,
            user_layers=user_layers,
        )

        # Save plan to workflow
        workflow = await state_manager.save_plan(
            db=db,
            workflow_id=workflow.id,
            plan=plan,
        )

        await db.commit()

        # If auto_execute, start execution in background
        if workflow_request.auto_execute:
            # Check if user has exceeded max concurrent workflows limit
            active_count = await state_manager.count_active_workflows(db, current_user.id)
            if active_count >= settings.max_concurrent_workflows_per_user:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Maximum concurrent workflows ({settings.max_concurrent_workflows_per_user}) exceeded. Please wait for existing workflows to complete."
                )

            task_service = get_background_task_service()

            # Update status to executing
            await state_manager.update_workflow_status(
                db=db,
                workflow_id=workflow.id,
                status=WorkflowStatus.EXECUTING,
            )
            await db.commit()

            # Create and schedule background task
            task = task_service.create_workflow_execution_task(
                workflow_id=workflow.id,
                user_id=current_user.id,
                continue_on_error=False,
            )
            background_tasks.add_task(task)

            # Refresh to get updated state
            workflow = await state_manager.get_workflow(db, workflow.id)

        return state_manager.to_response(workflow)

    except ValueError as e:
        logger.error(f"Workflow creation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.exception(f"Workflow creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create workflow",
        )


@router.get("/workflow", response_model=WorkflowListResponse)
@limiter.limit("60/minute")
async def list_workflows(
    request: Request,  # Required for rate limiter
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    status_filter: str | None = Query(default=None, description="Filter by status"),
) -> WorkflowListResponse:
    """
    List user's workflows with pagination.

    Args:
        page: Page number (1-indexed)
        page_size: Items per page (max 100)
        status_filter: Optional status filter

    Returns:
        Paginated list of workflow summaries
    """
    state_manager = get_state_manager()

    # Parse status filter
    status_enum = None
    if status_filter:
        try:
            status_enum = WorkflowStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    workflows, total = await state_manager.list_workflows(
        db=db,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        status_filter=status_enum,
    )

    return WorkflowListResponse(
        workflows=[state_manager.to_summary(w) for w in workflows],
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/workflow/{workflow_id}", response_model=WorkflowResponse)
@limiter.limit("60/minute")
async def get_workflow(
    request: Request,  # Required for rate limiter
    workflow_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """
    Get workflow details including plan and step results.

    Args:
        workflow_id: Workflow ID

    Returns:
        Full workflow details
    """
    state_manager = get_state_manager()

    workflow = await state_manager.get_workflow_for_user(
        db=db,
        workflow_id=workflow_id,
        user_id=current_user.id,
    )

    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    return state_manager.to_response(workflow)


@router.post("/workflow/{workflow_id}/approve", response_model=WorkflowResponse)
@limiter.limit("30/minute")
async def approve_workflow(
    request: Request,
    workflow_id: UUID,
    approval_request: WorkflowApprovalRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """
    Approve a workflow plan for execution.

    Optionally modify the plan before approval.

    Args:
        workflow_id: Workflow ID
        request: Approval request with optional modifications

    Returns:
        Updated workflow
    """
    state_manager = get_state_manager()
    planner = get_workflow_planner()

    workflow = await state_manager.get_workflow_for_user(
        db=db,
        workflow_id=workflow_id,
        user_id=current_user.id,
    )

    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    if workflow.status != WorkflowStatus.AWAITING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Workflow is in '{workflow.status}' status and cannot be approved",
        )

    if not approval_request.approved:
        # Cancel the workflow
        await state_manager.update_workflow_status(
            db=db,
            workflow_id=workflow_id,
            status=WorkflowStatus.CANCELLED,
        )
    elif approval_request.modified_steps:
        # Apply modifications
        from app.schemas.workflow import WorkflowPlan

        new_plan = WorkflowPlan(
            goal=workflow.goal,
            steps=approval_request.modified_steps,
            estimated_steps=len(approval_request.modified_steps),
            reasoning="Modified by user",
        )

        # Clear existing steps and save new plan
        workflow = await state_manager.save_plan(
            db=db,
            workflow_id=workflow_id,
            plan=new_plan,
        )

    await db.commit()

    workflow = await state_manager.get_workflow(db, workflow_id)
    return state_manager.to_response(workflow)


@router.post("/workflow/{workflow_id}/execute", response_model=WorkflowProgressResponse)
@limiter.limit("20/hour")
async def execute_workflow(
    request: Request,  # Required for rate limiter
    workflow_id: UUID,
    workflow_request: WorkflowExecuteRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    scoped_user: User = Depends(require_scope("query")),
    db: AsyncSession = Depends(get_db),
) -> WorkflowProgressResponse:
    """
    Start workflow execution in the background.

    The workflow will be executed asynchronously. Use the `/workflow/{workflow_id}/progress`
    endpoint to poll for updates and check completion status.

    Note: Workflows have a 10-minute execution timeout. If execution takes longer,
    the workflow will be marked as failed.

    Args:
        workflow_id: Workflow ID
        request: Execution options

    Returns:
        Initial progress response with status "executing"
    """
    state_manager = get_state_manager()
    task_service = get_background_task_service()

    workflow = await state_manager.get_workflow_for_user(
        db=db,
        workflow_id=workflow_id,
        user_id=current_user.id,
    )

    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    if workflow.status not in (
        WorkflowStatus.AWAITING_APPROVAL.value,
        WorkflowStatus.EXECUTING.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Workflow is in '{workflow.status}' status and cannot be executed",
        )

    try:
        # Check if user has exceeded max concurrent workflows limit
        # Only check if workflow is not already executing (to allow re-execution polling)
        if workflow.status == WorkflowStatus.AWAITING_APPROVAL.value:
            active_count = await state_manager.count_active_workflows(db, current_user.id)
            if active_count >= settings.max_concurrent_workflows_per_user:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Maximum concurrent workflows ({settings.max_concurrent_workflows_per_user}) exceeded. Please wait for existing workflows to complete."
                )

        # Update status to executing
        await state_manager.update_workflow_status(
            db=db,
            workflow_id=workflow_id,
            status=WorkflowStatus.EXECUTING,
        )
        await db.commit()

        # Create and schedule background task
        task = task_service.create_workflow_execution_task(
            workflow_id=workflow_id,
            user_id=current_user.id,
            continue_on_error=workflow_request.continue_on_error,
        )
        background_tasks.add_task(task)

        # Return immediate response
        return WorkflowProgressResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.EXECUTING,
            current_step=0,
            total_steps=len(workflow.steps),
            current_step_description="Starting execution...",
            latest_result=None,
            is_complete=False,
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.exception(f"Failed to start workflow execution: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start workflow execution",
        )


@router.get("/workflow/{workflow_id}/progress", response_model=WorkflowProgressResponse)
@limiter.limit("120/minute")
async def get_workflow_progress(
    request: Request,  # Required for rate limiter
    workflow_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> WorkflowProgressResponse:
    """
    Get current progress of a workflow.

    Use this endpoint to poll for progress during execution.

    Args:
        workflow_id: Workflow ID

    Returns:
        Current progress information
    """
    executor = get_workflow_executor()

    try:
        return await executor.get_progress(
            db=db,
            workflow_id=workflow_id,
            user_id=current_user.id,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.delete("/workflow/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("20/minute")
async def delete_workflow(
    request: Request,
    workflow_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete a workflow.

    Args:
        workflow_id: Workflow ID to delete
    """
    state_manager = get_state_manager()

    deleted = await state_manager.delete_workflow(
        db=db,
        workflow_id=workflow_id,
        user_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    await db.commit()


@router.post("/workflow/{workflow_id}/cancel", response_model=WorkflowResponse)
@limiter.limit("30/minute")
async def cancel_workflow(
    request: Request,
    workflow_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """
    Cancel a running or pending workflow.

    Args:
        workflow_id: Workflow ID to cancel

    Returns:
        Updated workflow
    """
    state_manager = get_state_manager()
    executor = get_workflow_executor()

    cancelled = await executor.cancel_workflow(
        db=db,
        workflow_id=workflow_id,
        user_id=current_user.id,
    )

    if not cancelled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workflow cannot be cancelled (not found or already completed)",
        )

    await db.commit()

    workflow = await state_manager.get_workflow(db, workflow_id)
    return state_manager.to_response(workflow)


@router.websocket("/workflow/{workflow_id}/ws")
async def workflow_progress_websocket(
    websocket: WebSocket,
    workflow_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    WebSocket endpoint for real-time workflow progress updates.

    Connect to receive step completion and workflow status notifications
    instead of polling the progress endpoint.

    **Authentication Protocol:**
    1. Connect to WebSocket (no query params needed)
    2. Send first message: {"type": "auth", "token": "JWT_TOKEN"}
    3. Receive: {"type": "authenticated", "workflow_id": "...", "status": "..."}
       OR connection closed with error code

    **Progress Message format:**
    ```json
    {
        "type": "progress",
        "workflow_id": "uuid",
        "timestamp": "ISO8601",
        "data": {
            "event": "step_complete|workflow_complete|heartbeat",
            "step_number": 1,
            "description": "Step description",
            "result_count": 42,
            "status": "completed|failed",
            "error": null
        }
    }
    ```
    """
    import json
    from fastapi import WebSocketDisconnect
    from app.services.auth import get_auth_service
    from app.services.websocket_manager import get_websocket_manager

    await websocket.accept()

    # Wait for authentication message (first message must be auth)
    try:
        # 30 second timeout for auth message
        auth_message = await asyncio.wait_for(
            websocket.receive_text(),
            timeout=30.0
        )
        auth_data = json.loads(auth_message)

        if auth_data.get("type") != "auth" or not auth_data.get("token"):
            await websocket.send_json({
                "type": "error",
                "code": 4001,
                "message": "First message must be auth with token"
            })
            await websocket.close(code=4001, reason="Invalid auth message")
            return

        token = auth_data["token"]

    except asyncio.TimeoutError:
        await websocket.close(code=4001, reason="Authentication timeout")
        return
    except (json.JSONDecodeError, KeyError):
        await websocket.close(code=4001, reason="Invalid auth message format")
        return

    # Validate token
    auth_service = get_auth_service()
    user = await auth_service.get_current_user(db, token)
    if not user:
        await websocket.send_json({
            "type": "error",
            "code": 4001,
            "message": "Invalid or expired token"
        })
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    # Verify workflow belongs to user
    state_manager = get_state_manager()
    workflow = await state_manager.get_workflow_for_user(db, workflow_id, user.id)
    if not workflow:
        await websocket.send_json({
            "type": "error",
            "code": 4004,
            "message": "Workflow not found"
        })
        await websocket.close(code=4004, reason="Workflow not found")
        return

    # Register connection with user_id for isolation
    ws_manager = get_websocket_manager()
    try:
        connection = await ws_manager.connect(websocket, workflow_id, user.id)
    except Exception as e:
        # Connection limit exceeded
        await websocket.send_json({
            "type": "error",
            "code": 4029,
            "message": str(e)
        })
        await websocket.close(code=4029, reason="Connection limit exceeded")
        return

    try:
        # Send authentication success with initial status
        await websocket.send_json({
            "type": "authenticated",
            "workflow_id": str(workflow_id),
            "status": workflow.status,
            "current_step": workflow.current_step,
        })

        # Keep connection open and handle incoming messages
        while True:
            try:
                # Wait for messages (ping/pong to keep alive)
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
            except WebSocketDisconnect:
                break

    finally:
        await ws_manager.disconnect(connection)
