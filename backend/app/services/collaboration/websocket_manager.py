"""
WebSocket manager for real-time collaboration features.

Provides:
- User presence tracking (who's online in a workspace)
- Cursor position sharing
- Typing indicators
- Real-time comment notifications
- Content update notifications
"""
import asyncio
import json
import logging
import secrets
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

# Connection limits
MAX_CONNECTIONS_PER_WORKSPACE = 50
MAX_CONNECTIONS_PER_USER = 20

# Timeouts
IDLE_TIMEOUT_SECONDS = 300  # 5 minutes
PRESENCE_UPDATE_INTERVAL = 30  # Send presence updates every 30 seconds

# Rate limiting
MESSAGE_RATE_LIMIT = 20  # 20 messages per second per connection
MESSAGE_RATE_WINDOW = 1.0

# User colors for cursors (cycle through these)
USER_COLORS = [
    "#3B82F6",  # Blue
    "#10B981",  # Green
    "#F59E0B",  # Amber
    "#EF4444",  # Red
    "#8B5CF6",  # Purple
    "#EC4899",  # Pink
    "#06B6D4",  # Cyan
    "#F97316",  # Orange
]


@dataclass
class CollaborationConnection:
    """Represents a WebSocket connection for collaboration."""
    websocket: WebSocket
    workspace_id: UUID
    user_id: UUID
    username: str
    color: str
    connected_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_activity: float = field(default_factory=time.time)
    message_timestamps: list[float] = field(default_factory=list)
    cursor_position: dict[str, float] | None = None
    active_content_id: str | None = None
    is_typing: bool = False


class ConnectionLimitExceeded(Exception):
    """Raised when connection limit is exceeded."""
    pass


class RateLimitExceeded(Exception):
    """Raised when message rate limit is exceeded."""
    pass


class CollaborationWebSocketManager:
    """
    Manages WebSocket connections for real-time collaboration.

    Features:
    - Multi-workspace support with per-workspace connection tracking
    - User presence broadcasting
    - Cursor position sharing
    - Typing indicators
    - Real-time event notifications
    """

    def __init__(self):
        # Map of workspace_id -> list of connections
        self._connections: dict[UUID, list[CollaborationConnection]] = defaultdict(list)
        # Map of user_id -> connection count
        self._user_connection_counts: dict[UUID, int] = defaultdict(int)
        # Color assignment for users (workspace_id -> user_id -> color)
        self._user_colors: dict[UUID, dict[UUID, str]] = defaultdict(dict)
        self._color_index: dict[UUID, int] = defaultdict(int)
        self._lock = asyncio.Lock()
        self._cleanup_task: asyncio.Task | None = None
        self._presence_task: asyncio.Task | None = None

    def _assign_color(self, workspace_id: UUID, user_id: UUID) -> str:
        """Assign a unique color to a user in a workspace."""
        if user_id not in self._user_colors[workspace_id]:
            color = USER_COLORS[self._color_index[workspace_id] % len(USER_COLORS)]
            self._user_colors[workspace_id][user_id] = color
            self._color_index[workspace_id] += 1
        return self._user_colors[workspace_id][user_id]

    async def _check_rate_limit(self, connection: CollaborationConnection) -> bool:
        """Check if connection is within rate limit."""
        now = time.time()
        window_start = now - MESSAGE_RATE_WINDOW

        # Remove old timestamps
        connection.message_timestamps = [
            ts for ts in connection.message_timestamps[-MESSAGE_RATE_LIMIT:]
            if ts > window_start
        ]

        if len(connection.message_timestamps) >= MESSAGE_RATE_LIMIT:
            return False

        connection.message_timestamps.append(now)
        connection.last_activity = now
        return True

    def _is_idle(self, connection: CollaborationConnection) -> bool:
        """Check if connection has been idle too long."""
        return (time.time() - connection.last_activity) > IDLE_TIMEOUT_SECONDS

    async def start_background_tasks(self) -> None:
        """Start background tasks for cleanup and presence updates."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_idle_connections())
        if self._presence_task is None or self._presence_task.done():
            self._presence_task = asyncio.create_task(self._broadcast_presence_updates())

    async def stop_background_tasks(self) -> None:
        """Stop background tasks."""
        for task in [self._cleanup_task, self._presence_task]:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._cleanup_task = None
        self._presence_task = None

    async def _cleanup_idle_connections(self) -> None:
        """Background task to clean up idle connections."""
        while True:
            try:
                await asyncio.sleep(60)

                idle_connections = []
                async with self._lock:
                    for workspace_id, connections in self._connections.items():
                        for conn in connections:
                            if self._is_idle(conn):
                                idle_connections.append(conn)

                for conn in idle_connections:
                    try:
                        logger.info(
                            f"Closing idle collaboration WebSocket for user {conn.user_id} "
                            f"in workspace {conn.workspace_id}"
                        )
                        await conn.websocket.close(code=4008, reason="Idle timeout")
                    except Exception as e:
                        logger.debug(f"Error closing idle connection: {e}")
                    await self.disconnect(conn)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in collaboration cleanup task: {e}")

    async def _broadcast_presence_updates(self) -> None:
        """Periodically broadcast presence updates to all workspaces."""
        while True:
            try:
                await asyncio.sleep(PRESENCE_UPDATE_INTERVAL)

                async with self._lock:
                    workspace_ids = list(self._connections.keys())

                for workspace_id in workspace_ids:
                    await self.broadcast_presence(workspace_id)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in presence broadcast task: {e}")

    async def connect(
        self,
        websocket: WebSocket,
        workspace_id: UUID,
        user_id: UUID,
        username: str,
    ) -> CollaborationConnection:
        """
        Register a new WebSocket connection for collaboration.

        Args:
            websocket: The WebSocket connection (already accepted)
            workspace_id: Workspace to join
            user_id: User making the connection
            username: Username for display

        Returns:
            The registered connection

        Raises:
            ConnectionLimitExceeded: If limits are exceeded
        """
        async with self._lock:
            # Check per-workspace limit
            if len(self._connections[workspace_id]) >= MAX_CONNECTIONS_PER_WORKSPACE:
                raise ConnectionLimitExceeded(
                    f"Maximum connections per workspace ({MAX_CONNECTIONS_PER_WORKSPACE}) exceeded"
                )

            # Check per-user limit
            if self._user_connection_counts[user_id] >= MAX_CONNECTIONS_PER_USER:
                raise ConnectionLimitExceeded(
                    f"Maximum connections per user ({MAX_CONNECTIONS_PER_USER}) exceeded"
                )

            # Assign color
            color = self._assign_color(workspace_id, user_id)

            connection = CollaborationConnection(
                websocket=websocket,
                workspace_id=workspace_id,
                user_id=user_id,
                username=username,
                color=color,
            )

            self._connections[workspace_id].append(connection)
            self._user_connection_counts[user_id] += 1

        logger.info(f"User {username} ({user_id}) connected to workspace {workspace_id}")

        # Broadcast user joined event
        await self.broadcast_event(workspace_id, {
            "type": "user_joined",
            "user_id": str(user_id),
            "username": username,
            "color": color,
        }, exclude_user=None)  # Include the joining user in broadcast

        # Send current presence to new user
        await self.send_presence_to_connection(connection)

        return connection

    async def disconnect(self, connection: CollaborationConnection) -> None:
        """Remove a WebSocket connection."""
        async with self._lock:
            workspace_id = connection.workspace_id
            user_id = connection.user_id

            if workspace_id in self._connections:
                self._connections[workspace_id] = [
                    c for c in self._connections[workspace_id]
                    if c.websocket != connection.websocket
                ]
                if not self._connections[workspace_id]:
                    del self._connections[workspace_id]

            self._user_connection_counts[user_id] -= 1
            if self._user_connection_counts[user_id] <= 0:
                del self._user_connection_counts[user_id]

        logger.info(f"User {connection.username} disconnected from workspace {workspace_id}")

        # Broadcast user left event
        await self.broadcast_event(workspace_id, {
            "type": "user_left",
            "user_id": str(user_id),
            "username": connection.username,
        })

    async def broadcast_event(
        self,
        workspace_id: UUID,
        event: dict[str, Any],
        exclude_user: UUID | None = None,
    ) -> None:
        """
        Broadcast an event to all connections in a workspace.

        Args:
            workspace_id: Target workspace
            event: Event data to broadcast
            exclude_user: Optional user to exclude from broadcast
        """
        async with self._lock:
            connections = list(self._connections.get(workspace_id, []))

        if not connections:
            return

        message = json.dumps({
            "workspace_id": str(workspace_id),
            "timestamp": datetime.now(UTC).isoformat(),
            **event,
        })

        disconnected = []
        for conn in connections:
            if exclude_user and conn.user_id == exclude_user:
                continue

            try:
                await conn.websocket.send_text(message)
            except Exception as e:
                logger.warning(f"Failed to send to WebSocket: {e}")
                disconnected.append(conn)

        for conn in disconnected:
            await self.disconnect(conn)

    async def broadcast_presence(self, workspace_id: UUID) -> None:
        """Broadcast current presence list to all users in workspace."""
        async with self._lock:
            connections = list(self._connections.get(workspace_id, []))

        if not connections:
            return

        # Build presence list (deduplicate by user_id, keep most recent)
        user_presence: dict[str, dict] = {}
        for conn in connections:
            user_id = str(conn.user_id)
            if user_id not in user_presence or conn.last_activity > user_presence[user_id].get("last_activity", 0):
                user_presence[user_id] = {
                    "user_id": user_id,
                    "username": conn.username,
                    "color": conn.color,
                    "cursor_position": conn.cursor_position,
                    "active_content_id": conn.active_content_id,
                    "is_typing": conn.is_typing,
                    "last_activity": conn.last_activity,
                }

        message = json.dumps({
            "type": "presence_update",
            "workspace_id": str(workspace_id),
            "timestamp": datetime.now(UTC).isoformat(),
            "users": list(user_presence.values()),
        })

        for conn in connections:
            try:
                await conn.websocket.send_text(message)
            except Exception:
                pass

    async def send_presence_to_connection(self, connection: CollaborationConnection) -> None:
        """Send current presence to a specific connection."""
        async with self._lock:
            connections = list(self._connections.get(connection.workspace_id, []))

        users = []
        for conn in connections:
            users.append({
                "user_id": str(conn.user_id),
                "username": conn.username,
                "color": conn.color,
                "cursor_position": conn.cursor_position,
                "active_content_id": conn.active_content_id,
                "is_typing": conn.is_typing,
            })

        message = json.dumps({
            "type": "presence_update",
            "workspace_id": str(connection.workspace_id),
            "timestamp": datetime.now(UTC).isoformat(),
            "users": users,
        })

        try:
            await connection.websocket.send_text(message)
        except Exception as e:
            logger.warning(f"Failed to send presence to connection: {e}")

    async def handle_cursor_move(
        self,
        connection: CollaborationConnection,
        x: float,
        y: float,
        content_id: str | None = None,
    ) -> None:
        """Handle cursor movement from a user."""
        if not await self._check_rate_limit(connection):
            return

        connection.cursor_position = {"x": x, "y": y}
        connection.active_content_id = content_id

        await self.broadcast_event(connection.workspace_id, {
            "type": "cursor_moved",
            "user_id": str(connection.user_id),
            "username": connection.username,
            "color": connection.color,
            "cursor_position": {"x": x, "y": y},
            "content_id": content_id,
        }, exclude_user=connection.user_id)

    async def handle_typing_indicator(
        self,
        connection: CollaborationConnection,
        is_typing: bool,
        content_id: str | None = None,
    ) -> None:
        """Handle typing indicator from a user."""
        connection.is_typing = is_typing
        connection.active_content_id = content_id
        connection.last_activity = time.time()

        event_type = "typing_started" if is_typing else "typing_stopped"
        await self.broadcast_event(connection.workspace_id, {
            "type": event_type,
            "user_id": str(connection.user_id),
            "username": connection.username,
            "content_id": content_id,
        }, exclude_user=connection.user_id)

    async def broadcast_comment_added(
        self,
        workspace_id: UUID,
        comment_id: str,
        content_type: str,
        content_id: str,
        user_id: UUID,
        username: str,
        body_preview: str,
    ) -> None:
        """Broadcast that a new comment was added."""
        await self.broadcast_event(workspace_id, {
            "type": "comment_added",
            "comment_id": comment_id,
            "content_type": content_type,
            "content_id": content_id,
            "user_id": str(user_id),
            "username": username,
            "body_preview": body_preview[:100],
        })

    async def broadcast_content_updated(
        self,
        workspace_id: UUID,
        content_type: str,
        content_id: str,
        user_id: UUID,
        username: str,
        update_type: str,
    ) -> None:
        """Broadcast that content was updated."""
        await self.broadcast_event(workspace_id, {
            "type": "content_updated",
            "content_type": content_type,
            "content_id": content_id,
            "user_id": str(user_id),
            "username": username,
            "update_type": update_type,
        })

    def get_workspace_users(self, workspace_id: UUID) -> list[dict]:
        """Get list of users currently connected to a workspace."""
        connections = self._connections.get(workspace_id, [])
        seen_users: dict[str, dict] = {}

        for conn in connections:
            user_id = str(conn.user_id)
            if user_id not in seen_users:
                seen_users[user_id] = {
                    "user_id": user_id,
                    "username": conn.username,
                    "color": conn.color,
                }

        return list(seen_users.values())

    def get_connection_count(self, workspace_id: UUID) -> int:
        """Get number of connections for a workspace."""
        return len(self._connections.get(workspace_id, []))

    def get_total_connections(self) -> int:
        """Get total number of active connections."""
        return sum(len(conns) for conns in self._connections.values())


# Global singleton instance
_collaboration_ws_manager: CollaborationWebSocketManager | None = None


def get_collaboration_ws_manager() -> CollaborationWebSocketManager:
    """Get or create the collaboration WebSocket manager singleton."""
    global _collaboration_ws_manager
    if _collaboration_ws_manager is None:
        _collaboration_ws_manager = CollaborationWebSocketManager()
    return _collaboration_ws_manager


async def init_collaboration_ws_manager() -> CollaborationWebSocketManager:
    """Initialize collaboration WebSocket manager and start background tasks."""
    manager = get_collaboration_ws_manager()
    await manager.start_background_tasks()
    return manager


async def shutdown_collaboration_ws_manager() -> None:
    """Shutdown collaboration WebSocket manager."""
    global _collaboration_ws_manager
    if _collaboration_ws_manager is not None:
        await _collaboration_ws_manager.stop_background_tasks()
        _collaboration_ws_manager = None
