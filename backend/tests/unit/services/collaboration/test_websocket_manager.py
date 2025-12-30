"""
Unit tests for app/services/collaboration/websocket_manager.py - Collaboration WebSocket Manager.
"""
import asyncio
import time
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.services.collaboration.websocket_manager import (
    CollaborationWebSocketManager,
    CollaborationConnection,
    ConnectionLimitExceeded,
    RateLimitExceeded,
    get_collaboration_ws_manager,
    init_collaboration_ws_manager,
    shutdown_collaboration_ws_manager,
    MAX_CONNECTIONS_PER_WORKSPACE,
    MAX_CONNECTIONS_PER_USER,
    MESSAGE_RATE_LIMIT,
    MESSAGE_RATE_WINDOW,
    USER_COLORS,
)


@pytest.fixture
def manager():
    """Create a fresh WebSocket manager for each test."""
    return CollaborationWebSocketManager()


@pytest.fixture
def mock_websocket():
    """Create a mock WebSocket."""
    ws = AsyncMock()
    ws.send_text = AsyncMock()
    ws.close = AsyncMock()
    return ws


@pytest.fixture
def workspace_id():
    """Create a workspace ID."""
    return uuid4()


@pytest.fixture
def user_id():
    """Create a user ID."""
    return uuid4()


@pytest.fixture
def user_id2():
    """Create a second user ID."""
    return uuid4()


class TestCollaborationWebSocketManagerConnect:
    """Tests for connect method."""

    @pytest.mark.asyncio
    async def test_connect_success(self, manager, mock_websocket, workspace_id, user_id):
        """Successfully connect a WebSocket."""
        connection = await manager.connect(
            websocket=mock_websocket,
            workspace_id=workspace_id,
            user_id=user_id,
            username="testuser",
        )

        assert connection.workspace_id == workspace_id
        assert connection.user_id == user_id
        assert connection.username == "testuser"
        assert connection.color in USER_COLORS
        assert manager.get_connection_count(workspace_id) == 1
        assert manager.get_total_connections() == 1

    @pytest.mark.asyncio
    async def test_connect_assigns_unique_colors(self, manager, workspace_id):
        """Different users get different colors."""
        colors = []
        for i in range(3):
            ws = AsyncMock()
            ws.send_text = AsyncMock()
            connection = await manager.connect(
                websocket=ws,
                workspace_id=workspace_id,
                user_id=uuid4(),
                username=f"user{i}",
            )
            colors.append(connection.color)

        # Each user should have a different color
        assert len(set(colors)) == 3

    @pytest.mark.asyncio
    async def test_connect_same_color_for_same_user(self, manager, workspace_id, user_id):
        """Same user gets same color when reconnecting."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="testuser",
        )

        # Disconnect and reconnect
        await manager.disconnect(conn1)

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        conn2 = await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id,
            username="testuser",
        )

        assert conn1.color == conn2.color

    @pytest.mark.asyncio
    async def test_connect_exceeds_workspace_limit(self, manager, workspace_id):
        """Connection fails when workspace limit exceeded."""
        # Fill up the workspace
        for i in range(MAX_CONNECTIONS_PER_WORKSPACE):
            ws = AsyncMock()
            ws.send_text = AsyncMock()
            await manager.connect(
                websocket=ws,
                workspace_id=workspace_id,
                user_id=uuid4(),
                username=f"user{i}",
            )

        # Try to add one more
        ws = AsyncMock()
        with pytest.raises(ConnectionLimitExceeded) as exc_info:
            await manager.connect(
                websocket=ws,
                workspace_id=workspace_id,
                user_id=uuid4(),
                username="overflow_user",
            )

        assert "workspace" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_connect_exceeds_user_limit(self, manager, user_id):
        """Connection fails when user limit exceeded."""
        # Create connections across different workspaces
        for i in range(MAX_CONNECTIONS_PER_USER):
            ws = AsyncMock()
            ws.send_text = AsyncMock()
            await manager.connect(
                websocket=ws,
                workspace_id=uuid4(),  # Different workspace each time
                user_id=user_id,
                username="testuser",
            )

        # Try to add one more
        ws = AsyncMock()
        with pytest.raises(ConnectionLimitExceeded) as exc_info:
            await manager.connect(
                websocket=ws,
                workspace_id=uuid4(),
                user_id=user_id,
                username="testuser",
            )

        assert "user" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_connect_broadcasts_user_joined(self, manager, workspace_id, user_id, user_id2):
        """Connection broadcasts user_joined event."""
        # First user connects
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        # Second user connects
        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # ws1 should receive user_joined for user2
        calls = [call[0][0] for call in ws1.send_text.call_args_list]
        user_joined_sent = any("user_joined" in call for call in calls)
        assert user_joined_sent


class TestCollaborationWebSocketManagerDisconnect:
    """Tests for disconnect method."""

    @pytest.mark.asyncio
    async def test_disconnect_removes_connection(self, manager, mock_websocket, workspace_id, user_id):
        """Disconnect removes connection from manager."""
        connection = await manager.connect(
            websocket=mock_websocket,
            workspace_id=workspace_id,
            user_id=user_id,
            username="testuser",
        )

        await manager.disconnect(connection)

        assert manager.get_connection_count(workspace_id) == 0
        assert manager.get_total_connections() == 0

    @pytest.mark.asyncio
    async def test_disconnect_decrements_user_count(self, manager, workspace_id, user_id):
        """Disconnect decrements per-user connection count."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="testuser",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        conn2 = await manager.connect(
            websocket=ws2,
            workspace_id=uuid4(),
            user_id=user_id,
            username="testuser",
        )

        assert manager._user_connection_counts[user_id] == 2

        await manager.disconnect(conn1)
        assert manager._user_connection_counts[user_id] == 1

        await manager.disconnect(conn2)
        assert user_id not in manager._user_connection_counts

    @pytest.mark.asyncio
    async def test_disconnect_broadcasts_user_left(self, manager, workspace_id, user_id, user_id2):
        """Disconnect broadcasts user_left event."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        conn2 = await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()

        # Disconnect user2
        await manager.disconnect(conn2)

        # ws1 should receive user_left for user2
        calls = [call[0][0] for call in ws1.send_text.call_args_list]
        user_left_sent = any("user_left" in call for call in calls)
        assert user_left_sent


class TestCollaborationWebSocketManagerBroadcast:
    """Tests for broadcast methods."""

    @pytest.mark.asyncio
    async def test_broadcast_event_to_workspace(self, manager, workspace_id, user_id, user_id2):
        """Broadcast sends to all connections in workspace."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()
        ws2.send_text.reset_mock()

        # Broadcast event
        await manager.broadcast_event(workspace_id, {"type": "test_event", "data": "test"})

        # Both should receive
        assert ws1.send_text.called
        assert ws2.send_text.called

    @pytest.mark.asyncio
    async def test_broadcast_event_excludes_user(self, manager, workspace_id, user_id, user_id2):
        """Broadcast can exclude a specific user."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()
        ws2.send_text.reset_mock()

        # Broadcast excluding user1
        await manager.broadcast_event(
            workspace_id,
            {"type": "test_event", "data": "test"},
            exclude_user=user_id,
        )

        # Only ws2 should receive
        assert not ws1.send_text.called
        assert ws2.send_text.called

    @pytest.mark.asyncio
    async def test_broadcast_event_empty_workspace(self, manager, workspace_id):
        """Broadcast to empty workspace does nothing."""
        # Should not raise
        await manager.broadcast_event(workspace_id, {"type": "test"})

    @pytest.mark.asyncio
    async def test_broadcast_disconnects_failed_websocket(self, manager, workspace_id, user_id, user_id2):
        """Broadcast disconnects WebSocket if send fails."""
        # Create ws1 that works initially but fails on later sends
        call_count = [0]
        async def fail_after_initial(*args, **kwargs):
            call_count[0] += 1
            # Allow first few calls (connection messages), then fail
            if call_count[0] > 3:
                raise Exception("Connection closed")
            return None

        ws1 = AsyncMock()
        ws1.send_text = AsyncMock(side_effect=fail_after_initial)
        await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        initial_count = manager.get_connection_count(workspace_id)
        assert initial_count == 2

        # Broadcast - ws1 will fail now (call_count > 3)
        await manager.broadcast_event(workspace_id, {"type": "test"})

        # ws1 should be disconnected
        assert manager.get_connection_count(workspace_id) == 1


class TestCollaborationWebSocketManagerPresence:
    """Tests for presence-related methods."""

    @pytest.mark.asyncio
    async def test_broadcast_presence_sends_user_list(self, manager, workspace_id, user_id, user_id2):
        """Broadcast presence sends list of all users."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()
        ws2.send_text.reset_mock()

        # Broadcast presence
        await manager.broadcast_presence(workspace_id)

        # Both should receive presence_update
        assert ws1.send_text.called
        assert ws2.send_text.called
        sent_msg = ws1.send_text.call_args[0][0]
        assert "presence_update" in sent_msg
        assert "user1" in sent_msg
        assert "user2" in sent_msg

    @pytest.mark.asyncio
    async def test_send_presence_to_connection(self, manager, workspace_id, user_id, user_id2):
        """Send current presence to specific connection."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()

        # Send presence to conn1 only
        await manager.send_presence_to_connection(conn1)

        assert ws1.send_text.called
        sent_msg = ws1.send_text.call_args[0][0]
        assert "presence_update" in sent_msg

    @pytest.mark.asyncio
    async def test_get_workspace_users(self, manager, workspace_id, user_id, user_id2):
        """Get list of users currently in workspace."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        users = manager.get_workspace_users(workspace_id)

        assert len(users) == 2
        usernames = [u["username"] for u in users]
        assert "user1" in usernames
        assert "user2" in usernames


class TestCollaborationWebSocketManagerCursorMove:
    """Tests for cursor movement handling."""

    @pytest.mark.asyncio
    async def test_handle_cursor_move(self, manager, workspace_id, user_id, user_id2):
        """Handle cursor move broadcasts to other users."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()
        ws2.send_text.reset_mock()

        # User1 moves cursor
        await manager.handle_cursor_move(conn1, x=100.5, y=200.5, content_id="map1")

        # ws2 should receive, ws1 should not (sender excluded)
        assert not ws1.send_text.called
        assert ws2.send_text.called
        sent_msg = ws2.send_text.call_args[0][0]
        assert "cursor_moved" in sent_msg
        assert "100.5" in sent_msg
        assert "200.5" in sent_msg

    @pytest.mark.asyncio
    async def test_cursor_move_updates_connection_state(self, manager, workspace_id, user_id):
        """Cursor move updates connection's cursor position."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        conn = await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        await manager.handle_cursor_move(conn, x=100, y=200, content_id="map1")

        assert conn.cursor_position == {"x": 100, "y": 200}
        assert conn.active_content_id == "map1"


class TestCollaborationWebSocketManagerTypingIndicator:
    """Tests for typing indicator handling."""

    @pytest.mark.asyncio
    async def test_handle_typing_start(self, manager, workspace_id, user_id, user_id2):
        """Handle typing start broadcasts to other users."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws1.send_text.reset_mock()
        ws2.send_text.reset_mock()

        # User1 starts typing
        await manager.handle_typing_indicator(conn1, is_typing=True, content_id="query")

        # ws2 should receive
        assert ws2.send_text.called
        sent_msg = ws2.send_text.call_args[0][0]
        assert "typing_started" in sent_msg

    @pytest.mark.asyncio
    async def test_handle_typing_stop(self, manager, workspace_id, user_id, user_id2):
        """Handle typing stop broadcasts to other users."""
        ws1 = AsyncMock()
        ws1.send_text = AsyncMock()
        conn1 = await manager.connect(
            websocket=ws1,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws2 = AsyncMock()
        ws2.send_text = AsyncMock()
        await manager.connect(
            websocket=ws2,
            workspace_id=workspace_id,
            user_id=user_id2,
            username="user2",
        )

        # Clear previous calls
        ws2.send_text.reset_mock()

        # User1 stops typing
        await manager.handle_typing_indicator(conn1, is_typing=False)

        sent_msg = ws2.send_text.call_args[0][0]
        assert "typing_stopped" in sent_msg

    @pytest.mark.asyncio
    async def test_typing_updates_connection_state(self, manager, workspace_id, user_id):
        """Typing indicator updates connection state."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        conn = await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        await manager.handle_typing_indicator(conn, is_typing=True, content_id="query")

        assert conn.is_typing is True
        assert conn.active_content_id == "query"


class TestCollaborationWebSocketManagerCommentAndContent:
    """Tests for comment and content update broadcasts."""

    @pytest.mark.asyncio
    async def test_broadcast_comment_added(self, manager, workspace_id, user_id):
        """Broadcast comment added event."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws.send_text.reset_mock()

        await manager.broadcast_comment_added(
            workspace_id=workspace_id,
            comment_id="comment123",
            content_type="query",
            content_id="query456",
            user_id=uuid4(),
            username="commenter",
            body_preview="This is a test comment that should be truncated...",
        )

        sent_msg = ws.send_text.call_args[0][0]
        assert "comment_added" in sent_msg
        assert "comment123" in sent_msg
        assert "commenter" in sent_msg

    @pytest.mark.asyncio
    async def test_broadcast_content_updated(self, manager, workspace_id, user_id):
        """Broadcast content updated event."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        ws.send_text.reset_mock()

        await manager.broadcast_content_updated(
            workspace_id=workspace_id,
            content_type="map",
            content_id="map123",
            user_id=uuid4(),
            username="editor",
            update_type="modified",
        )

        sent_msg = ws.send_text.call_args[0][0]
        assert "content_updated" in sent_msg
        assert "map123" in sent_msg
        assert "modified" in sent_msg


class TestCollaborationWebSocketManagerRateLimiting:
    """Tests for rate limiting."""

    @pytest.mark.asyncio
    async def test_rate_limit_cursor_moves(self, manager, workspace_id, user_id):
        """Cursor moves are rate limited."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        conn = await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        # Spam cursor moves
        for i in range(MESSAGE_RATE_LIMIT + 5):
            await manager.handle_cursor_move(conn, x=i, y=i)

        # Should be rate limited after MESSAGE_RATE_LIMIT
        # The cursor position should stop updating
        # We can verify by checking message_timestamps
        assert len(conn.message_timestamps) <= MESSAGE_RATE_LIMIT


class TestCollaborationWebSocketManagerIdleTimeout:
    """Tests for idle timeout detection."""

    @pytest.mark.asyncio
    async def test_is_idle_returns_false_for_active(self, manager, workspace_id, user_id):
        """Active connections are not idle."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        conn = await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        assert not manager._is_idle(conn)

    @pytest.mark.asyncio
    async def test_is_idle_returns_true_for_inactive(self, manager, workspace_id, user_id):
        """Inactive connections are detected as idle."""
        ws = AsyncMock()
        ws.send_text = AsyncMock()
        conn = await manager.connect(
            websocket=ws,
            workspace_id=workspace_id,
            user_id=user_id,
            username="user1",
        )

        # Artificially age the connection
        conn.last_activity = time.time() - 400  # Older than IDLE_TIMEOUT_SECONDS

        assert manager._is_idle(conn)


class TestCollaborationWebSocketManagerBackgroundTasks:
    """Tests for background task management."""

    @pytest.mark.asyncio
    async def test_start_background_tasks(self, manager):
        """Background tasks can be started."""
        await manager.start_background_tasks()

        assert manager._cleanup_task is not None
        assert manager._presence_task is not None
        assert not manager._cleanup_task.done()
        assert not manager._presence_task.done()

        # Cleanup
        await manager.stop_background_tasks()

    @pytest.mark.asyncio
    async def test_stop_background_tasks(self, manager):
        """Background tasks can be stopped."""
        await manager.start_background_tasks()
        await manager.stop_background_tasks()

        assert manager._cleanup_task is None
        assert manager._presence_task is None


class TestCollaborationWebSocketManagerSingleton:
    """Tests for singleton pattern and initialization."""

    def test_get_collaboration_ws_manager_returns_same_instance(self):
        """get_collaboration_ws_manager returns singleton."""
        # Reset singleton for test
        import app.services.collaboration.websocket_manager as ws_module
        ws_module._collaboration_ws_manager = None

        m1 = get_collaboration_ws_manager()
        m2 = get_collaboration_ws_manager()

        assert m1 is m2

    @pytest.mark.asyncio
    async def test_init_starts_background_tasks(self):
        """init_collaboration_ws_manager starts background tasks."""
        # Reset singleton for test
        import app.services.collaboration.websocket_manager as ws_module
        ws_module._collaboration_ws_manager = None

        manager = await init_collaboration_ws_manager()

        assert manager._cleanup_task is not None
        assert manager._presence_task is not None

        # Cleanup
        await shutdown_collaboration_ws_manager()

    @pytest.mark.asyncio
    async def test_shutdown_stops_tasks_and_clears_singleton(self):
        """shutdown_collaboration_ws_manager cleans up properly."""
        # Reset singleton for test
        import app.services.collaboration.websocket_manager as ws_module
        ws_module._collaboration_ws_manager = None

        await init_collaboration_ws_manager()
        await shutdown_collaboration_ws_manager()

        assert ws_module._collaboration_ws_manager is None


class TestCollaborationConnection:
    """Tests for CollaborationConnection dataclass."""

    def test_connection_default_values(self, mock_websocket, workspace_id, user_id):
        """Connection has correct default values."""
        conn = CollaborationConnection(
            websocket=mock_websocket,
            workspace_id=workspace_id,
            user_id=user_id,
            username="testuser",
            color="#3B82F6",
        )

        assert conn.cursor_position is None
        assert conn.active_content_id is None
        assert conn.is_typing is False
        assert conn.message_timestamps == []
        assert isinstance(conn.connected_at, datetime)
        assert conn.last_activity > 0
