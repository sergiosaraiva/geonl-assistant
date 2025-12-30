"""
Unit tests for app/services/collaboration/comment_service.py - Comment Service.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.collaboration import ContentType
from app.services.collaboration.comment_service import (
    CommentService,
    CommentNotFoundError,
    CommentAccessDeniedError,
    get_comment_service,
)


@pytest.fixture
def comment_service():
    """Create a comment service instance."""
    return CommentService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.get = AsyncMock()
    db.delete = AsyncMock()
    return db


@pytest.fixture
def mock_user():
    """Create a mock user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    return user


@pytest.fixture
def mock_user2():
    """Create a second mock user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test2@example.com"
    user.username = "testuser2"
    return user


@pytest.fixture
def mock_workspace():
    """Create a mock workspace."""
    workspace = MagicMock()
    workspace.id = uuid4()
    workspace.name = "Test Workspace"
    return workspace


@pytest.fixture
def mock_comment(mock_user, mock_workspace):
    """Create a mock comment."""
    comment = MagicMock()
    comment.id = uuid4()
    comment.workspace_id = mock_workspace.id
    comment.content_type = ContentType.QUERY.value
    comment.content_id = uuid4()
    comment.user_id = mock_user.id
    comment.parent_id = None
    comment.body = "This is a test comment"
    comment.geometry = None
    comment.created_at = datetime.now(UTC)
    comment.updated_at = datetime.now(UTC)
    return comment


@pytest.fixture
def mock_reply_comment(mock_user2, mock_workspace, mock_comment):
    """Create a mock reply comment."""
    comment = MagicMock()
    comment.id = uuid4()
    comment.workspace_id = mock_workspace.id
    comment.content_type = ContentType.QUERY.value
    comment.content_id = mock_comment.content_id
    comment.user_id = mock_user2.id
    comment.parent_id = mock_comment.id
    comment.body = "This is a reply"
    comment.geometry = None
    comment.created_at = datetime.now(UTC)
    comment.updated_at = datetime.now(UTC)
    return comment


@pytest.fixture
def mock_spatial_comment(mock_user, mock_workspace):
    """Create a mock comment with spatial location."""
    comment = MagicMock()
    comment.id = uuid4()
    comment.workspace_id = mock_workspace.id
    comment.content_type = ContentType.MAP.value
    comment.content_id = uuid4()
    comment.user_id = mock_user.id
    comment.parent_id = None
    comment.body = "Comment at this location"
    comment.geometry = "POINT(-122.4194 37.7749)"  # Mock geometry
    comment.created_at = datetime.now(UTC)
    comment.updated_at = datetime.now(UTC)
    return comment


class TestCommentServiceCreateComment:
    """Tests for create_comment method."""

    @pytest.mark.asyncio
    async def test_create_comment_basic(
        self, comment_service, mock_db, mock_workspace, mock_user
    ):
        """Create a basic comment."""
        comment = await comment_service.create_comment(
            db=mock_db,
            workspace_id=mock_workspace.id,
            user_id=mock_user.id,
            content_type=ContentType.QUERY,
            content_id=uuid4(),
            body="Test comment",
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_create_comment_with_parent(
        self, comment_service, mock_db, mock_workspace, mock_user, mock_comment
    ):
        """Create a reply comment."""
        comment = await comment_service.create_comment(
            db=mock_db,
            workspace_id=mock_workspace.id,
            user_id=mock_user.id,
            content_type=ContentType.QUERY,
            content_id=mock_comment.content_id,
            body="Reply to comment",
            parent_id=mock_comment.id,
        )

        assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_create_comment_with_location(
        self, comment_service, mock_db, mock_workspace, mock_user
    ):
        """Create a spatial comment with location."""
        location = {"lng": -122.4194, "lat": 37.7749}

        comment = await comment_service.create_comment(
            db=mock_db,
            workspace_id=mock_workspace.id,
            user_id=mock_user.id,
            content_type=ContentType.MAP,
            content_id=uuid4(),
            body="Comment at San Francisco",
            location=location,
        )

        assert mock_db.add.called


class TestCommentServiceGetComment:
    """Tests for get_comment method."""

    @pytest.mark.asyncio
    async def test_get_comment_success(
        self, comment_service, mock_db, mock_comment
    ):
        """Get an existing comment."""
        mock_db.get.return_value = mock_comment

        comment = await comment_service.get_comment(mock_db, mock_comment.id)

        assert comment == mock_comment

    @pytest.mark.asyncio
    async def test_get_comment_not_found(self, comment_service, mock_db):
        """Raise error when comment not found."""
        mock_db.get.return_value = None

        with pytest.raises(CommentNotFoundError):
            await comment_service.get_comment(mock_db, uuid4())


class TestCommentServiceUpdateComment:
    """Tests for update_comment method."""

    @pytest.mark.asyncio
    async def test_update_comment_by_owner(
        self, comment_service, mock_db, mock_comment
    ):
        """Comment owner can update their comment."""
        mock_db.get.return_value = mock_comment

        comment = await comment_service.update_comment(
            mock_db, mock_comment.id, mock_comment.user_id, "Updated body"
        )

        assert comment.body == "Updated body"
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_update_comment_not_owner(
        self, comment_service, mock_db, mock_comment
    ):
        """Non-owner cannot update comment."""
        mock_db.get.return_value = mock_comment

        with pytest.raises(CommentAccessDeniedError):
            await comment_service.update_comment(
                mock_db, mock_comment.id, uuid4(), "Updated body"
            )


class TestCommentServiceDeleteComment:
    """Tests for delete_comment method."""

    @pytest.mark.asyncio
    async def test_delete_comment_by_owner(
        self, comment_service, mock_db, mock_comment
    ):
        """Comment owner can delete their comment."""
        mock_db.get.return_value = mock_comment

        await comment_service.delete_comment(
            mock_db, mock_comment.id, mock_comment.user_id
        )

        assert mock_db.delete.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_delete_comment_by_admin(
        self, comment_service, mock_db, mock_comment
    ):
        """Admin can delete any comment."""
        mock_db.get.return_value = mock_comment

        await comment_service.delete_comment(
            mock_db, mock_comment.id, uuid4(), is_admin=True
        )

        assert mock_db.delete.called

    @pytest.mark.asyncio
    async def test_delete_comment_not_owner_not_admin(
        self, comment_service, mock_db, mock_comment
    ):
        """Non-owner/non-admin cannot delete comment."""
        mock_db.get.return_value = mock_comment

        with pytest.raises(CommentAccessDeniedError):
            await comment_service.delete_comment(
                mock_db, mock_comment.id, uuid4()
            )


class TestCommentServiceListComments:
    """Tests for list_comments method."""

    @pytest.mark.asyncio
    async def test_list_comments_basic(
        self, comment_service, mock_db, mock_workspace, mock_comment, mock_user
    ):
        """List comments in workspace."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(mock_comment, mock_user, 0)]

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        comments_with_info, total = await comment_service.list_comments(
            mock_db, mock_workspace.id
        )

        assert total == 1
        assert len(comments_with_info) == 1
        assert comments_with_info[0][0] == mock_comment

    @pytest.mark.asyncio
    async def test_list_comments_filter_by_content(
        self, comment_service, mock_db, mock_workspace, mock_comment, mock_user
    ):
        """List comments filtered by content type and ID."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(mock_comment, mock_user, 0)]

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        comments_with_info, total = await comment_service.list_comments(
            mock_db,
            workspace_id=mock_workspace.id,
            content_type=ContentType.QUERY,
            content_id=mock_comment.content_id,
        )

        assert total == 1

    @pytest.mark.asyncio
    async def test_list_comments_replies_only(
        self, comment_service, mock_db, mock_workspace, mock_comment, mock_reply_comment, mock_user2
    ):
        """List only replies to a specific comment."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(mock_reply_comment, mock_user2, 0)]

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        comments_with_info, total = await comment_service.list_comments(
            mock_db,
            workspace_id=mock_workspace.id,
            parent_id=mock_comment.id,
        )

        assert total == 1
        assert comments_with_info[0][0] == mock_reply_comment

    @pytest.mark.asyncio
    async def test_list_comments_top_level_only(
        self, comment_service, mock_db, mock_workspace, mock_comment, mock_user
    ):
        """List only top-level comments (no replies)."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(mock_comment, mock_user, 2)]

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        comments_with_info, total = await comment_service.list_comments(
            mock_db,
            workspace_id=mock_workspace.id,
            include_replies=False,
        )

        assert total == 1
        # Reply count should be 2
        assert comments_with_info[0][2] == 2

    @pytest.mark.asyncio
    async def test_list_comments_pagination(
        self, comment_service, mock_db, mock_workspace
    ):
        """Test comment listing pagination."""
        mock_comments = [MagicMock(), MagicMock()]
        mock_user = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(c, mock_user, 0) for c in mock_comments]

        count_mock = MagicMock()
        count_mock.scalar.return_value = 10

        mock_db.execute.side_effect = [count_mock, mock_result]

        comments_with_info, total = await comment_service.list_comments(
            mock_db, mock_workspace.id, limit=2, offset=0
        )

        assert len(comments_with_info) == 2
        assert total == 10


class TestCommentServiceGetCommentWithUser:
    """Tests for get_comment_with_user method."""

    @pytest.mark.asyncio
    async def test_get_comment_with_user(
        self, comment_service, mock_db, mock_comment, mock_user
    ):
        """Get comment with user info and reply count."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (mock_comment, mock_user, 3)
        mock_db.execute.return_value = mock_result

        comment, user, reply_count = await comment_service.get_comment_with_user(
            mock_db, mock_comment.id
        )

        assert comment == mock_comment
        assert user == mock_user
        assert reply_count == 3

    @pytest.mark.asyncio
    async def test_get_comment_with_user_not_found(
        self, comment_service, mock_db
    ):
        """Raise error when comment not found."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(CommentNotFoundError):
            await comment_service.get_comment_with_user(mock_db, uuid4())


class TestCommentServiceGetCommentLocation:
    """Tests for get_comment_location method."""

    @pytest.mark.asyncio
    async def test_get_comment_location_none(
        self, comment_service, mock_db, mock_comment
    ):
        """Return None when comment has no location (no geometry in DB)."""
        # Mock database returning None (no geometry)
        mock_result = MagicMock()
        mock_result.scalar.return_value = None
        mock_db.execute = AsyncMock(return_value=mock_result)

        location = await comment_service.get_comment_location(mock_db, mock_comment)

        assert location is None

    @pytest.mark.asyncio
    async def test_get_comment_location_exists(
        self, comment_service, mock_db, mock_spatial_comment
    ):
        """Return location dict when comment has geometry."""
        import json
        geojson = json.dumps({"type": "Point", "coordinates": [-122.4194, 37.7749]})

        mock_result = MagicMock()
        mock_result.scalar.return_value = geojson
        mock_db.execute = AsyncMock(return_value=mock_result)

        location = await comment_service.get_comment_location(
            mock_db, mock_spatial_comment
        )

        assert location is not None
        assert location["lng"] == -122.4194
        assert location["lat"] == 37.7749


class TestCommentServiceListSpatialComments:
    """Tests for list_spatial_comments method."""

    @pytest.mark.asyncio
    async def test_list_spatial_comments(
        self, comment_service, mock_db, mock_workspace, mock_spatial_comment, mock_user
    ):
        """List spatial comments with locations."""
        import json
        geojson = json.dumps({"type": "Point", "coordinates": [-122.4194, 37.7749]})

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(mock_spatial_comment, mock_user, geojson)]
        mock_db.execute.return_value = mock_result

        comments_with_location = await comment_service.list_spatial_comments(
            mock_db, mock_workspace.id
        )

        assert len(comments_with_location) == 1
        comment, user, location = comments_with_location[0]
        assert comment == mock_spatial_comment
        assert location["lng"] == -122.4194
        assert location["lat"] == 37.7749

    @pytest.mark.asyncio
    async def test_list_spatial_comments_with_bbox(
        self, comment_service, mock_db, mock_workspace, mock_spatial_comment, mock_user
    ):
        """List spatial comments within bounding box."""
        import json
        geojson = json.dumps({"type": "Point", "coordinates": [-122.4194, 37.7749]})

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(mock_spatial_comment, mock_user, geojson)]
        mock_db.execute.return_value = mock_result

        bbox = (-123.0, 37.0, -122.0, 38.0)

        comments_with_location = await comment_service.list_spatial_comments(
            mock_db, mock_workspace.id, bbox=bbox
        )

        assert len(comments_with_location) == 1

    @pytest.mark.asyncio
    async def test_list_spatial_comments_empty(
        self, comment_service, mock_db, mock_workspace
    ):
        """Return empty list when no spatial comments."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_db.execute.return_value = mock_result

        comments_with_location = await comment_service.list_spatial_comments(
            mock_db, mock_workspace.id
        )

        assert len(comments_with_location) == 0


class TestCommentServiceMakePointGeojson:
    """Tests for _make_point_geojson helper method."""

    def test_make_point_geojson(self, comment_service):
        """Create valid GeoJSON point."""
        import json

        geojson_str = comment_service._make_point_geojson(-122.4194, 37.7749)
        geojson = json.loads(geojson_str)

        assert geojson["type"] == "Point"
        assert geojson["coordinates"] == [-122.4194, 37.7749]


class TestCommentServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_comment_service_returns_same_instance(self):
        """get_comment_service should return singleton."""
        s1 = get_comment_service()
        s2 = get_comment_service()
        assert s1 is s2

    def test_get_comment_service_returns_comment_service_instance(self):
        """get_comment_service should return CommentService instance."""
        service = get_comment_service()
        assert isinstance(service, CommentService)
