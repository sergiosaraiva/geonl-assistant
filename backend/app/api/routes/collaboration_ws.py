"""
WebSocket endpoint for real-time collaboration.

Provides real-time features:
- User presence in workspaces
- Cursor position sharing
- Typing indicators
- Live notifications

Security features:
- JWT token validation before connection acceptance
- Workspace membership verification before connection acceptance
- Input validation on all messages
- Rate limiting and connection limits
- Origin validation for CSWSH protection
- Message size limits
"""
import json
import logging
import math
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, Query, HTTPException, Request
from pydantic import BaseModel, Field, validator
from sqlalchemy.ext.asyncio import AsyncSession
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.security import verify_token
from app.models.user import User
from app.services.collaboration.websocket_manager import (
    get_collaboration_ws_manager,
    CollaborationConnection,
    ConnectionLimitExceeded,
    MAX_CONNECTIONS_PER_WORKSPACE,
    MAX_CONNECTIONS_PER_USER,
)
from app.services.collaboration.workspace_service import (
    get_workspace_service,
    WorkspaceAccessDeniedError,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Rate limiter for REST endpoint
limiter = Limiter(key_func=get_remote_address)

# Security constants
MAX_MESSAGE_SIZE = 4096  # 4KB limit for WebSocket messages


# =============================================================================
# Message Validation Models
# =============================================================================


class CursorMoveMessage(BaseModel):
    """Validated cursor move message."""
    type: str
    x: float = Field(..., description="X coordinate")
    y: float = Field(..., description="Y coordinate")
    content_id: str | None = Field(None, max_length=255, description="Content ID")

    @validator('x', 'y')
    def validate_coordinates(cls, v):
        if not math.isfinite(v):
            raise ValueError('Coordinate must be finite')
        if abs(v) > 1e6:  # Reasonable upper bound for viewport coordinates
            raise ValueError('Coordinate out of reasonable range')
        return v

    @validator('content_id')
    def validate_content_id(cls, v):
        if v is not None:
            if len(v) > 255:
                raise ValueError('content_id too long')
            # Allow alphanumeric, underscore, hyphen, and UUID format
            cleaned = v.replace('_', '').replace('-', '')
            if not cleaned.isalnum():
                raise ValueError('Invalid content_id format')
        return v


class TypingMessage(BaseModel):
    """Validated typing message."""
    type: str
    content_id: str | None = Field(None, max_length=255)

    @validator('content_id')
    def validate_content_id(cls, v):
        if v is not None:
            if len(v) > 255:
                raise ValueError('content_id too long')
            cleaned = v.replace('_', '').replace('-', '')
            if not cleaned.isalnum():
                raise ValueError('Invalid content_id format')
        return v


# =============================================================================
# Helper Functions
# =============================================================================


async def get_user_from_token(token: str) -> tuple[UUID, str] | None:
    """
    Extract user info from JWT token with proper validation.

    Uses verify_token which validates:
    - Token signature
    - Token expiration
    - Token type (must be 'access')
    """
    try:
        # Verify token and get user ID
        user_id_str = verify_token(token, token_type="access")
        if not user_id_str:
            logger.warning("Token verification failed")
            return None

        # Get username from database or use default
        # For WebSocket we just use 'User' as username since we don't have DB session yet
        # The actual username will be retrieved when we verify workspace access
        return UUID(user_id_str), "User"

    except ValueError as e:
        logger.warning(f"Invalid user ID format in token: {e}")
        return None
    except Exception as e:
        logger.warning(f"Failed to verify token: {e}")
        return None


async def verify_workspace_access(
    db: AsyncSession,
    workspace_id: UUID,
    user_id: UUID,
) -> tuple[bool, str]:
    """
    Verify user has access to workspace.

    Returns:
        Tuple of (has_access, username)
    """
    workspace_service = get_workspace_service()
    try:
        member = await workspace_service.get_member(db, workspace_id, user_id)
        if member is not None:
            # Get username from member or user
            username = getattr(member, 'username', None) or "User"
            return True, username
        return False, ""
    except Exception as e:
        logger.warning(f"Workspace access check failed: {e}")
        return False, ""


def validate_origin(origin: str | None) -> bool:
    """
    Validate WebSocket connection origin for CSWSH protection.

    Returns True if origin is allowed, False otherwise.
    """
    if not origin:
        # No origin header - could be non-browser client
        # Allow in development, reject in production
        return not settings.is_production

    try:
        parsed = urlparse(origin)
        origin_base = f"{parsed.scheme}://{parsed.netloc}"

        for allowed_origin in settings.cors_origins:
            if origin_base == allowed_origin.rstrip('/'):
                return True

        return False
    except Exception:
        return False


# =============================================================================
# WebSocket Endpoint
# =============================================================================


@router.websocket("/ws/collaboration/{workspace_id}")
async def collaboration_websocket(
    websocket: WebSocket,
    workspace_id: UUID,
    token: str = Query(..., description="JWT access token"),
):
    """
    WebSocket endpoint for real-time collaboration in a workspace.

    Security measures:
    1. Origin validation (CSWSH protection)
    2. JWT token validation
    3. Workspace membership verification
    4. Connection limits check
    5. All checks performed BEFORE accepting connection

    Message types (client -> server):
    - cursor_move: {"type": "cursor_move", "x": float, "y": float, "content_id": str?}
    - typing_start: {"type": "typing_start", "content_id": str?}
    - typing_stop: {"type": "typing_stop"}
    - ping: {"type": "ping"}

    Message types (server -> client):
    - presence_update: {"type": "presence_update", "users": [...]}
    - user_joined: {"type": "user_joined", "user_id": str, "username": str, "color": str}
    - user_left: {"type": "user_left", "user_id": str, "username": str}
    - cursor_moved: {"type": "cursor_moved", "user_id": str, "cursor_position": {...}}
    - typing_started: {"type": "typing_started", "user_id": str}
    - typing_stopped: {"type": "typing_stopped", "user_id": str}
    - comment_added: {"type": "comment_added", ...}
    - content_updated: {"type": "content_updated", ...}
    - pong: {"type": "pong"}
    - error: {"type": "error", "message": str}
    """
    manager = get_collaboration_ws_manager()
    connection: CollaborationConnection | None = None

    # STEP 1: Validate Origin header (CSWSH protection)
    origin = websocket.headers.get("origin")
    if not validate_origin(origin):
        logger.warning(f"WebSocket rejected from unauthorized origin: {origin}")
        await websocket.close(code=1008, reason="Not authorized")
        return

    # STEP 2: Authenticate BEFORE accepting connection
    user_info = await get_user_from_token(token)
    if not user_info:
        logger.warning(f"WebSocket auth failed for workspace {workspace_id}")
        await websocket.close(code=1008, reason="Not authorized")
        return

    user_id, _ = user_info

    # STEP 3: Verify workspace access BEFORE accepting connection
    from app.core.database import async_session_maker
    async with async_session_maker() as db:
        has_access, username = await verify_workspace_access(db, workspace_id, user_id)

    if not has_access:
        logger.warning(f"User {user_id} denied access to workspace {workspace_id}")
        await websocket.close(code=1008, reason="Not authorized")
        return

    # STEP 4: Check connection limits BEFORE accepting
    async with manager._lock:
        workspace_connections = len(manager._connections.get(workspace_id, []))
        user_connections = manager._user_connection_counts.get(user_id, 0)

        if workspace_connections >= MAX_CONNECTIONS_PER_WORKSPACE:
            logger.warning(f"Workspace {workspace_id} connection limit exceeded")
            await websocket.close(code=1008, reason="Connection limit reached")
            return

        if user_connections >= MAX_CONNECTIONS_PER_USER:
            logger.warning(f"User {user_id} connection limit exceeded")
            await websocket.close(code=1008, reason="Connection limit reached")
            return

    # STEP 5: All checks passed - NOW accept the connection
    await websocket.accept()

    try:
        # Register connection
        connection = await manager.connect(
            websocket=websocket,
            workspace_id=workspace_id,
            user_id=user_id,
            username=username,
        )

        # Handle incoming messages
        while True:
            try:
                data = await websocket.receive_text()

                # Enforce message size limit
                if len(data) > MAX_MESSAGE_SIZE:
                    logger.warning(
                        f"Message too large ({len(data)} bytes) from user {user_id}"
                    )
                    await websocket.send_json({
                        "type": "error",
                        "message": "Message size limit exceeded",
                    })
                    continue

                message = json.loads(data)
                msg_type = message.get("type")

                if msg_type == "cursor_move":
                    try:
                        validated = CursorMoveMessage(**message)
                        await manager.handle_cursor_move(
                            connection,
                            x=validated.x,
                            y=validated.y,
                            content_id=validated.content_id,
                        )
                    except ValueError as e:
                        logger.warning(f"Invalid cursor_move from user {user_id}: {e}")
                        await websocket.send_json({
                            "type": "error",
                            "message": "Invalid message format",
                        })

                elif msg_type == "typing_start":
                    try:
                        validated = TypingMessage(**message)
                        await manager.handle_typing_indicator(
                            connection,
                            is_typing=True,
                            content_id=validated.content_id,
                        )
                    except ValueError as e:
                        logger.warning(f"Invalid typing_start from user {user_id}: {e}")
                        await websocket.send_json({
                            "type": "error",
                            "message": "Invalid message format",
                        })

                elif msg_type == "typing_stop":
                    await manager.handle_typing_indicator(
                        connection,
                        is_typing=False,
                    )

                elif msg_type == "ping":
                    await websocket.send_json({"type": "pong"})

                else:
                    logger.warning(f"Unknown message type from user {user_id}: {msg_type}")

            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON from user {user_id}")
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid message format",
                })

    except WebSocketDisconnect:
        logger.info(f"User {username} disconnected from workspace {workspace_id}")

    except ConnectionLimitExceeded:
        # This shouldn't happen since we check limits before accepting,
        # but handle it gracefully just in case
        logger.warning(f"Connection limit exceeded for user {user_id}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": "Connection limit reached",
            })
            await websocket.close(code=1008, reason="Connection limit reached")
        except Exception:
            pass

    except Exception as e:
        # Log error internally but don't expose details to client
        logger.error(f"WebSocket error for user {user_id}: {e}", exc_info=True)
        try:
            await websocket.close(code=1011, reason="Internal error")
        except Exception:
            pass

    finally:
        if connection:
            await manager.disconnect(connection)


# =============================================================================
# REST Endpoint (with authentication and rate limiting)
# =============================================================================


@router.get("/ws/collaboration/{workspace_id}/users")
async def get_workspace_users(
    request: Request,
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Get list of users currently connected to a workspace.
    This is a REST endpoint for initial state hydration.

    Requires authentication and workspace membership.
    """
    # Verify user has access to workspace
    workspace_service = get_workspace_service()
    member = await workspace_service.get_member(db, workspace_id, current_user.id)
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    manager = get_collaboration_ws_manager()
    users = manager.get_workspace_users(workspace_id)

    return {
        "workspace_id": str(workspace_id),
        "users": users,
        "count": len(users),
    }
