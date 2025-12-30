"""Unit tests for background task service."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.services.tasks import (
    BackgroundTaskService,
    run_workflow_execution_background,
    with_timeout,
    TASK_TIMEOUT_SECONDS,
)


class TestTimeoutDecorator:
    """Tests for the with_timeout decorator."""

    @pytest.mark.asyncio
    async def test_timeout_decorator_succeeds(self):
        """Test that decorator passes through successful calls."""

        @with_timeout(timeout_seconds=1)
        async def fast_task():
            await asyncio.sleep(0.1)
            return "success"

        result = await fast_task()
        assert result == "success"

    @pytest.mark.asyncio
    async def test_timeout_decorator_raises_timeout(self):
        """Test that decorator raises TimeoutError for slow tasks."""

        @with_timeout(timeout_seconds=0.5)
        async def slow_task():
            await asyncio.sleep(2)
            return "should not reach here"

        with pytest.raises(TimeoutError) as exc_info:
            await slow_task()

        assert "timed out" in str(exc_info.value).lower()


class TestBackgroundTaskService:
    """Tests for BackgroundTaskService."""

    def test_create_workflow_execution_task(self):
        """Test that create_workflow_execution_task returns a callable."""
        service = BackgroundTaskService()
        workflow_id = uuid4()
        user_id = uuid4()

        task = service.create_workflow_execution_task(
            workflow_id=workflow_id,
            user_id=user_id,
            continue_on_error=False,
        )

        # Should return a callable
        assert callable(task)


class TestRunWorkflowExecutionBackground:
    """Tests for run_workflow_execution_background."""

    @pytest.mark.asyncio
    @patch("app.services.tasks.async_session_maker")
    @patch("app.services.tasks.get_workflow_executor")
    async def test_successful_execution(self, mock_executor_fn, mock_session_maker):
        """Test successful workflow execution in background."""
        # Setup mocks
        mock_db = AsyncMock()
        mock_db.commit = AsyncMock()
        mock_db.close = AsyncMock()
        mock_db.__aenter__ = AsyncMock(return_value=mock_db)
        mock_db.__aexit__ = AsyncMock(return_value=None)
        mock_session_maker.return_value = mock_db

        mock_executor = MagicMock()
        mock_executor.execute_workflow = AsyncMock()
        mock_executor_fn.return_value = mock_executor

        workflow_id = uuid4()
        user_id = uuid4()

        # Execute
        await run_workflow_execution_background(
            workflow_id=workflow_id,
            user_id=user_id,
            continue_on_error=False,
        )

        # Verify executor was called
        mock_executor.execute_workflow.assert_called_once()
        mock_db.commit.assert_called()
        mock_db.close.assert_called()

    @pytest.mark.asyncio
    @patch("app.services.tasks.async_session_maker")
    @patch("app.services.tasks.get_workflow_executor")
    @patch("app.services.tasks.get_state_manager")
    async def test_execution_error_handling(
        self, mock_state_manager_fn, mock_executor_fn, mock_session_maker
    ):
        """Test that execution errors are handled gracefully."""
        # Setup mocks
        mock_db = AsyncMock()
        mock_db.commit = AsyncMock()
        mock_db.close = AsyncMock()
        mock_db.__aenter__ = AsyncMock(return_value=mock_db)
        mock_db.__aexit__ = AsyncMock(return_value=None)
        mock_session_maker.return_value = mock_db

        mock_executor = MagicMock()
        mock_executor.execute_workflow = AsyncMock(side_effect=Exception("Test error"))
        mock_executor_fn.return_value = mock_executor

        mock_state_manager = MagicMock()
        mock_state_manager.update_workflow_status = AsyncMock()
        mock_state_manager_fn.return_value = mock_state_manager

        workflow_id = uuid4()
        user_id = uuid4()

        # Execute - should not raise exception
        await run_workflow_execution_background(
            workflow_id=workflow_id,
            user_id=user_id,
            continue_on_error=False,
        )

        # Verify error was handled
        mock_state_manager.update_workflow_status.assert_called_once()
        call_args = mock_state_manager.update_workflow_status.call_args
        assert "FAILED" in str(call_args)
        mock_db.commit.assert_called()
        mock_db.close.assert_called()

    @pytest.mark.asyncio
    @patch("app.services.tasks.async_session_maker")
    @patch("app.services.tasks._execute_workflow_with_timeout")
    @patch("app.services.tasks.get_state_manager")
    async def test_timeout_handling(
        self, mock_state_manager_fn, mock_execute_fn, mock_session_maker
    ):
        """Test that timeout errors are handled properly."""
        # Setup mocks
        mock_db = AsyncMock()
        mock_db.commit = AsyncMock()
        mock_db.close = AsyncMock()
        mock_db.__aenter__ = AsyncMock(return_value=mock_db)
        mock_db.__aexit__ = AsyncMock(return_value=None)
        mock_session_maker.return_value = mock_db

        # Simulate timeout
        mock_execute_fn.side_effect = TimeoutError("Task timed out")

        mock_state_manager = MagicMock()
        mock_state_manager.update_workflow_status = AsyncMock()
        mock_state_manager_fn.return_value = mock_state_manager

        workflow_id = uuid4()
        user_id = uuid4()

        # Execute - should not raise exception
        await run_workflow_execution_background(
            workflow_id=workflow_id,
            user_id=user_id,
            continue_on_error=False,
        )

        # Verify timeout was handled
        mock_state_manager.update_workflow_status.assert_called_once()
        call_args = mock_state_manager.update_workflow_status.call_args
        assert "timed out" in str(call_args).lower()
        mock_db.commit.assert_called()
        mock_db.close.assert_called()
