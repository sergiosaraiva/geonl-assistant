"""
WebSocket connection manager for real-time workflow progress updates.

Provides real-time progress notifications instead of polling.
Includes security features: user isolation, connection limits, rate limiting.
"""
import asyncio
import json
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, UTC
from typing import Any
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect

from app.core.metrics import (
    websocket_connections_total,
    websocket_active_connections,
    websocket_messages_total,
)

logger = logging.getLogger(__name__)

# Connection limits to prevent DoS
MAX_CONNECTIONS_PER_WORKFLOW = 10
MAX_CONNECTIONS_PER_USER = 50

# Idle timeout - disconnect after 5 minutes of no activity
IDLE_TIMEOUT_SECONDS = 300

# Rate limiting - max 10 messages per second per connection
MESSAGE_RATE_LIMIT = 10
MESSAGE_RATE_WINDOW_SECONDS = 1.0


@dataclass
class WorkflowConnection:
    """Represents a WebSocket connection for a specific workflow."""
    websocket: WebSocket
    workflow_id: UUID
    user_id: UUID
    connected_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_activity: float = field(default_factory=time.time)
    message_timestamps: list[float] = field(default_factory=list)


class ConnectionLimitExceeded(Exception):
    """Raised when connection limit is exceeded."""
    pass


class RateLimitExceeded(Exception):
    """Raised when message rate limit is exceeded."""
    pass


class IdleTimeoutError(Exception):
    """Raised when connection is idle too long."""
    pass


class WebSocketManager:
    """
    Manages WebSocket connections for workflow progress updates.

    Supports:
    - Multiple connections per workflow (limited to MAX_CONNECTIONS_PER_WORKFLOW)
    - User isolation (only receive updates for own workflows)
    - Per-user connection limits (MAX_CONNECTIONS_PER_USER)
    - Broadcasting progress updates to all connected clients
    - Automatic cleanup on disconnect
    - Idle timeout detection
    - Message rate limiting
    """

    def __init__(self):
        # Map of workflow_id -> list of connections
        self._connections: dict[UUID, list[WorkflowConnection]] = {}
        # Map of user_id -> connection count (for per-user limits)
        self._user_connection_counts: dict[UUID, int] = {}
        self._lock = asyncio.Lock()
        # Background task for idle connection cleanup
        self._cleanup_task: asyncio.Task | None = None

    async def _check_rate_limit(self, connection: WorkflowConnection) -> bool:
        """
        Check if connection is within rate limit (thread-safe).

        Args:
            connection: The connection to check

        Returns:
            True if within limit, False if rate limited
        """
        async with self._lock:
            now = time.time()
            window_start = now - MESSAGE_RATE_WINDOW_SECONDS

            # Remove old timestamps outside the window (bounded to MESSAGE_RATE_LIMIT)
            connection.message_timestamps = [
                ts for ts in connection.message_timestamps[-MESSAGE_RATE_LIMIT:]
                if ts > window_start
            ]

            # Check if we're at the limit
            if len(connection.message_timestamps) >= MESSAGE_RATE_LIMIT:
                return False

            # Record this message
            connection.message_timestamps.append(now)
            connection.last_activity = now
            return True

    def _is_idle(self, connection: WorkflowConnection) -> bool:
        """Check if connection has been idle too long."""
        return (time.time() - connection.last_activity) > IDLE_TIMEOUT_SECONDS

    async def start_cleanup_task(self) -> None:
        """Start background task for cleaning up idle connections."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_idle_connections())

    async def stop_cleanup_task(self) -> None:
        """Stop the cleanup task."""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

    async def _cleanup_idle_connections(self) -> None:
        """Background task to clean up idle connections."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute

                async with self._lock:
                    idle_connections = []
                    for workflow_id, connections in self._connections.items():
                        for conn in connections:
                            if self._is_idle(conn):
                                idle_connections.append(conn)

                # Disconnect idle connections (outside lock)
                for conn in idle_connections:
                    try:
                        logger.info(
                            f"Closing idle WebSocket for workflow {conn.workflow_id} "
                            f"(user {conn.user_id})"
                        )
                        await conn.websocket.close(code=4008, reason="Idle timeout")
                    except Exception as e:
                        logger.debug(f"Error closing idle connection: {e}")
                    await self.disconnect(conn)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup task: {e}")

    async def connect(
        self,
        websocket: WebSocket,
        workflow_id: UUID,
        user_id: UUID,
    ) -> WorkflowConnection:
        """
        Register a new WebSocket connection (websocket should already be accepted).

        Args:
            websocket: The WebSocket connection (already accepted)
            workflow_id: Workflow to subscribe to
            user_id: User making the connection

        Returns:
            The registered connection

        Raises:
            ConnectionLimitExceeded: If connection limits are exceeded
        """
        async with self._lock:
            # Check per-workflow limit
            workflow_connections = self._connections.get(workflow_id, [])
            if len(workflow_connections) >= MAX_CONNECTIONS_PER_WORKFLOW:
                websocket_connections_total.labels(status="rejected").inc()
                raise ConnectionLimitExceeded(
                    f"Maximum connections per workflow ({MAX_CONNECTIONS_PER_WORKFLOW}) exceeded"
                )

            # Check per-user limit
            user_count = self._user_connection_counts.get(user_id, 0)
            if user_count >= MAX_CONNECTIONS_PER_USER:
                websocket_connections_total.labels(status="rejected").inc()
                raise ConnectionLimitExceeded(
                    f"Maximum connections per user ({MAX_CONNECTIONS_PER_USER}) exceeded"
                )

            connection = WorkflowConnection(
                websocket=websocket,
                workflow_id=workflow_id,
                user_id=user_id,
            )

            if workflow_id not in self._connections:
                self._connections[workflow_id] = []
            self._connections[workflow_id].append(connection)

            # Track per-user count
            self._user_connection_counts[user_id] = user_count + 1

            # Update metrics
            websocket_connections_total.labels(status="connected").inc()
            websocket_active_connections.inc()

        logger.info(f"WebSocket connected for workflow {workflow_id} (user {user_id})")
        return connection

    async def disconnect(self, connection: WorkflowConnection) -> None:
        """
        Remove a WebSocket connection.

        Args:
            connection: The connection to remove
        """
        async with self._lock:
            workflow_id = connection.workflow_id
            user_id = connection.user_id

            if workflow_id in self._connections:
                original_count = len(self._connections[workflow_id])
                self._connections[workflow_id] = [
                    c for c in self._connections[workflow_id]
                    if c.websocket != connection.websocket
                ]
                # Clean up empty list
                if not self._connections[workflow_id]:
                    del self._connections[workflow_id]

                # Update metrics only if we actually removed a connection
                if len(self._connections.get(workflow_id, [])) < original_count:
                    websocket_connections_total.labels(status="disconnected").inc()
                    websocket_active_connections.dec()

            # Decrement user connection count
            if user_id in self._user_connection_counts:
                self._user_connection_counts[user_id] -= 1
                if self._user_connection_counts[user_id] <= 0:
                    del self._user_connection_counts[user_id]

        logger.info(f"WebSocket disconnected for workflow {workflow_id}")

    async def broadcast_progress(
        self,
        workflow_id: UUID,
        progress_data: dict[str, Any],
        owner_user_id: UUID | None = None,
    ) -> None:
        """
        Broadcast progress update to all connections for a workflow.

        Args:
            workflow_id: Workflow to broadcast to
            progress_data: Progress data to send
            owner_user_id: Optional user ID for isolation verification.
                           If provided, only sends to connections with matching user_id.
        """
        async with self._lock:
            connections = list(self._connections.get(workflow_id, []))

        if not connections:
            return

        message = json.dumps({
            "type": "progress",
            "workflow_id": str(workflow_id),
            "timestamp": datetime.now(UTC).isoformat(),
            "data": progress_data,
        })

        # Determine message type for metrics
        message_type = progress_data.get("event", "progress")

        # Send to all connected clients (with user isolation if owner specified)
        disconnected = []
        rate_limited = []
        for conn in connections:
            # Defense in depth: verify user_id if owner is specified
            if owner_user_id is not None and conn.user_id != owner_user_id:
                logger.warning(
                    f"User isolation check failed: connection user {conn.user_id} "
                    f"!= workflow owner {owner_user_id} for workflow {workflow_id}"
                )
                continue

            # Check rate limit (skip for heartbeats)
            if message_type != "heartbeat" and not await self._check_rate_limit(conn):
                rate_limited.append(conn)
                logger.warning(
                    f"Rate limit exceeded for connection user {conn.user_id} "
                    f"workflow {workflow_id}"
                )
                continue

            try:
                await conn.websocket.send_text(message)
                # Update activity timestamp
                conn.last_activity = time.time()
                # Record metrics
                websocket_messages_total.labels(
                    direction="outbound", message_type=message_type
                ).inc()
            except Exception as e:
                logger.warning(f"Failed to send to WebSocket: {e}")
                disconnected.append(conn)

        # Clean up disconnected clients
        for conn in disconnected:
            await self.disconnect(conn)

    async def broadcast_step_complete(
        self,
        workflow_id: UUID,
        step_number: int,
        step_description: str,
        result_count: int | None = None,
        error: str | None = None,
    ) -> None:
        """
        Broadcast step completion notification.

        Args:
            workflow_id: Workflow ID
            step_number: Completed step number
            step_description: Step description
            result_count: Number of results from step
            error: Error message if step failed
        """
        await self.broadcast_progress(workflow_id, {
            "event": "step_complete",
            "step_number": step_number,
            "description": step_description,
            "result_count": result_count,
            "error": error,
            "status": "failed" if error else "completed",
        })

    async def broadcast_workflow_complete(
        self,
        workflow_id: UUID,
        status: str,
        summary: str | None = None,
        error: str | None = None,
    ) -> None:
        """
        Broadcast workflow completion notification.

        Args:
            workflow_id: Workflow ID
            status: Final workflow status
            summary: Summary of results
            error: Error message if failed
        """
        await self.broadcast_progress(workflow_id, {
            "event": "workflow_complete",
            "status": status,
            "summary": summary,
            "error": error,
        })

    async def send_heartbeat(self, workflow_id: UUID) -> None:
        """
        Send heartbeat to keep connections alive.

        Args:
            workflow_id: Workflow to send heartbeat to
        """
        await self.broadcast_progress(workflow_id, {
            "event": "heartbeat",
        })

    def get_connection_count(self, workflow_id: UUID) -> int:
        """Get number of connections for a workflow."""
        return len(self._connections.get(workflow_id, []))

    def get_total_connections(self) -> int:
        """Get total number of active connections."""
        return sum(len(conns) for conns in self._connections.values())

    async def record_inbound_message(
        self,
        connection: WorkflowConnection,
        message_type: str = "message",
    ) -> bool:
        """
        Record an inbound message and check rate limits.

        Args:
            connection: The connection receiving the message
            message_type: Type of message for metrics

        Returns:
            True if within rate limit, False if rate limited
        """
        # Record metric (safe without lock)
        websocket_messages_total.labels(
            direction="inbound", message_type=message_type
        ).inc()

        # Check rate limit (this also updates activity timestamp inside lock)
        return await self._check_rate_limit(connection)

    def get_connection_for_websocket(
        self,
        websocket: WebSocket,
        workflow_id: UUID,
    ) -> WorkflowConnection | None:
        """Find the connection object for a websocket."""
        connections = self._connections.get(workflow_id, [])
        for conn in connections:
            if conn.websocket == websocket:
                return conn
        return None


# Global singleton instance
_websocket_manager: WebSocketManager | None = None


def get_websocket_manager() -> WebSocketManager:
    """Get or create the WebSocket manager singleton."""
    global _websocket_manager
    if _websocket_manager is None:
        _websocket_manager = WebSocketManager()
    return _websocket_manager


async def init_websocket_manager() -> WebSocketManager:
    """Initialize WebSocket manager and start cleanup task."""
    manager = get_websocket_manager()
    await manager.start_cleanup_task()
    return manager


async def shutdown_websocket_manager() -> None:
    """Shutdown WebSocket manager and stop cleanup task."""
    global _websocket_manager
    if _websocket_manager is not None:
        await _websocket_manager.stop_cleanup_task()
        _websocket_manager = None
