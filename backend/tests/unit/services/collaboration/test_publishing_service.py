"""
Unit tests for app/services/collaboration/publishing_service.py - Publishing Service.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services.collaboration.publishing_service import (
    PublishingService,
    PublishedMapNotFoundError,
    SlugAlreadyExistsError,
    PublishingAccessDeniedError,
    get_publishing_service,
)


@pytest.fixture
def publishing_service():
    """Create a publishing service instance."""
    return PublishingService()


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
def mock_map_config():
    """Create a mock map configuration."""
    return {
        "center": [-122.4194, 37.7749],
        "zoom": 12,
        "layers": [{"id": "layer1", "visible": True}],
        "style": {"basemap": "light"},
    }


@pytest.fixture
def mock_published_map(mock_user, mock_map_config):
    """Create a mock published map."""
    published_map = MagicMock()
    published_map.id = uuid4()
    published_map.workspace_id = None
    published_map.title = "San Francisco Points of Interest"
    published_map.description = "A map of POIs in SF"
    published_map.slug = "sf-poi-abc12345"
    published_map.config = mock_map_config
    published_map.is_public = True
    published_map.view_count = 0
    published_map.custom_domain = None
    published_map.created_by = mock_user.id
    published_map.created_at = datetime.now(UTC)
    published_map.updated_at = datetime.now(UTC)
    published_map.get_embed_code = MagicMock(
        return_value='<iframe src="http://localhost:3000/embed/map/sf-poi-abc12345" width="100%" height="400" frameborder="0" allowfullscreen></iframe>'
    )
    return published_map


@pytest.fixture
def mock_private_map(mock_user, mock_map_config):
    """Create a mock private published map."""
    published_map = MagicMock()
    published_map.id = uuid4()
    published_map.workspace_id = None
    published_map.title = "Private Map"
    published_map.description = "A private map"
    published_map.slug = "private-map-xyz98765"
    published_map.config = mock_map_config
    published_map.is_public = False
    published_map.view_count = 0
    published_map.custom_domain = None
    published_map.created_by = mock_user.id
    published_map.created_at = datetime.now(UTC)
    published_map.updated_at = datetime.now(UTC)
    return published_map


class TestPublishingServiceValidateSlug:
    """Tests for _validate_slug method."""

    def test_valid_slug(self, publishing_service):
        """Valid slug formats."""
        assert publishing_service._validate_slug("my-map-123") is True
        assert publishing_service._validate_slug("abc") is True
        assert publishing_service._validate_slug("map-with-many-words-123") is True

    def test_invalid_slug_too_short(self, publishing_service):
        """Slug too short."""
        assert publishing_service._validate_slug("ab") is False

    def test_invalid_slug_too_long(self, publishing_service):
        """Slug too long."""
        long_slug = "a" * 81
        assert publishing_service._validate_slug(long_slug) is False

    def test_invalid_slug_uppercase(self, publishing_service):
        """Slug must be lowercase."""
        assert publishing_service._validate_slug("My-Map") is False

    def test_invalid_slug_consecutive_hyphens(self, publishing_service):
        """Slug cannot have consecutive hyphens."""
        assert publishing_service._validate_slug("my--map") is False

    def test_invalid_slug_special_chars(self, publishing_service):
        """Slug cannot have special characters."""
        assert publishing_service._validate_slug("my_map") is False
        assert publishing_service._validate_slug("my.map") is False

    def test_invalid_slug_start_or_end_hyphen(self, publishing_service):
        """Slug cannot start or end with hyphen."""
        assert publishing_service._validate_slug("-my-map") is False
        assert publishing_service._validate_slug("my-map-") is False


class TestPublishingServicePublishMap:
    """Tests for publish_map method."""

    @pytest.mark.asyncio
    async def test_publish_map_basic(
        self, publishing_service, mock_db, mock_user, mock_map_config
    ):
        """Publish a basic map."""
        # Mock slug availability check
        slug_result = MagicMock()
        slug_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = slug_result

        published_map = await publishing_service.publish_map(
            db=mock_db,
            creator_id=mock_user.id,
            title="My Test Map",
            config=mock_map_config,
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_publish_map_with_custom_slug(
        self, publishing_service, mock_db, mock_user, mock_map_config
    ):
        """Publish a map with custom slug."""
        slug_result = MagicMock()
        slug_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = slug_result

        published_map = await publishing_service.publish_map(
            db=mock_db,
            creator_id=mock_user.id,
            title="My Test Map",
            config=mock_map_config,
            custom_slug="my-custom-slug",
        )

        assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_publish_map_custom_slug_taken(
        self, publishing_service, mock_db, mock_user, mock_map_config, mock_published_map
    ):
        """Raise error when custom slug is already taken."""
        slug_result = MagicMock()
        slug_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = slug_result

        with pytest.raises(SlugAlreadyExistsError) as exc_info:
            await publishing_service.publish_map(
                db=mock_db,
                creator_id=mock_user.id,
                title="My Test Map",
                config=mock_map_config,
                custom_slug="sf-poi-abc12345",
            )

        assert exc_info.value.slug == "sf-poi-abc12345"

    @pytest.mark.asyncio
    async def test_publish_map_invalid_custom_slug(
        self, publishing_service, mock_db, mock_user, mock_map_config
    ):
        """Raise error for invalid custom slug format."""
        with pytest.raises(ValueError, match="Invalid slug format"):
            await publishing_service.publish_map(
                db=mock_db,
                creator_id=mock_user.id,
                title="My Test Map",
                config=mock_map_config,
                custom_slug="Invalid--Slug",
            )

    @pytest.mark.asyncio
    async def test_publish_map_with_workspace(
        self, publishing_service, mock_db, mock_user, mock_map_config
    ):
        """Publish a map with workspace context."""
        workspace_id = uuid4()
        slug_result = MagicMock()
        slug_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = slug_result

        published_map = await publishing_service.publish_map(
            db=mock_db,
            creator_id=mock_user.id,
            title="Workspace Map",
            config=mock_map_config,
            workspace_id=workspace_id,
        )

        assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_publish_map_public(
        self, publishing_service, mock_db, mock_user, mock_map_config
    ):
        """Publish a public map."""
        slug_result = MagicMock()
        slug_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = slug_result

        published_map = await publishing_service.publish_map(
            db=mock_db,
            creator_id=mock_user.id,
            title="Public Map",
            config=mock_map_config,
            is_public=True,
        )

        assert mock_db.add.called


class TestPublishingServiceGetMap:
    """Tests for get map methods."""

    @pytest.mark.asyncio
    async def test_get_map_by_slug(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Get map by slug."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = mock_result

        published_map = await publishing_service.get_map_by_slug(
            mock_db, mock_published_map.slug
        )

        assert published_map == mock_published_map

    @pytest.mark.asyncio
    async def test_get_map_by_slug_not_found(self, publishing_service, mock_db):
        """Raise error when slug not found."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(PublishedMapNotFoundError):
            await publishing_service.get_map_by_slug(mock_db, "nonexistent-slug")

    @pytest.mark.asyncio
    async def test_get_map_by_id(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Get map by ID."""
        mock_db.get.return_value = mock_published_map

        published_map = await publishing_service.get_map_by_id(
            mock_db, mock_published_map.id
        )

        assert published_map == mock_published_map

    @pytest.mark.asyncio
    async def test_get_map_by_id_not_found(self, publishing_service, mock_db):
        """Raise error when ID not found."""
        mock_db.get.return_value = None

        with pytest.raises(PublishedMapNotFoundError):
            await publishing_service.get_map_by_id(mock_db, uuid4())


class TestPublishingServiceUpdateMap:
    """Tests for update_map method."""

    @pytest.mark.asyncio
    async def test_update_map_title(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Update map title."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = mock_result

        published_map = await publishing_service.update_map(
            mock_db,
            slug=mock_published_map.slug,
            user_id=mock_published_map.created_by,
            title="Updated Title",
        )

        assert published_map.title == "Updated Title"
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_update_map_config(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Update map config."""
        new_config = {"center": [0, 0], "zoom": 5}

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = mock_result

        published_map = await publishing_service.update_map(
            mock_db,
            slug=mock_published_map.slug,
            user_id=mock_published_map.created_by,
            config=new_config,
        )

        assert published_map.config == new_config

    @pytest.mark.asyncio
    async def test_update_map_visibility(
        self, publishing_service, mock_db, mock_private_map
    ):
        """Update map visibility."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_private_map
        mock_db.execute.return_value = mock_result

        published_map = await publishing_service.update_map(
            mock_db,
            slug=mock_private_map.slug,
            user_id=mock_private_map.created_by,
            is_public=True,
        )

        assert published_map.is_public is True

    @pytest.mark.asyncio
    async def test_update_map_not_owner(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Non-owner cannot update map."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = mock_result

        with pytest.raises(PublishingAccessDeniedError):
            await publishing_service.update_map(
                mock_db,
                slug=mock_published_map.slug,
                user_id=uuid4(),
                title="Hacked Title",
            )


class TestPublishingServiceUnpublishMap:
    """Tests for unpublish_map method."""

    @pytest.mark.asyncio
    async def test_unpublish_map_by_owner(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Owner can unpublish their map."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = mock_result

        await publishing_service.unpublish_map(
            mock_db, mock_published_map.slug, mock_published_map.created_by
        )

        assert mock_db.delete.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_unpublish_map_not_owner(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Non-owner cannot unpublish map."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_published_map
        mock_db.execute.return_value = mock_result

        with pytest.raises(PublishingAccessDeniedError):
            await publishing_service.unpublish_map(
                mock_db, mock_published_map.slug, uuid4()
            )


class TestPublishingServiceIncrementViewCount:
    """Tests for increment_view_count method."""

    @pytest.mark.asyncio
    async def test_increment_view_count(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Increment view count."""
        initial_count = mock_published_map.view_count

        await publishing_service.increment_view_count(mock_db, mock_published_map)

        assert mock_published_map.view_count == initial_count + 1
        assert mock_db.flush.called


class TestPublishingServiceListMaps:
    """Tests for listing maps methods."""

    @pytest.mark.asyncio
    async def test_list_public_maps(
        self, publishing_service, mock_db, mock_published_map
    ):
        """List public maps."""
        mock_maps = [mock_published_map]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_maps

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        maps, total = await publishing_service.list_public_maps(mock_db)

        assert len(maps) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_public_maps_with_search(
        self, publishing_service, mock_db, mock_published_map
    ):
        """List public maps with search term."""
        mock_maps = [mock_published_map]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_maps

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        maps, total = await publishing_service.list_public_maps(
            mock_db, search="Francisco"
        )

        assert len(maps) == 1

    @pytest.mark.asyncio
    async def test_list_user_maps(
        self, publishing_service, mock_db, mock_user, mock_published_map
    ):
        """List maps created by user."""
        mock_maps = [mock_published_map]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_maps

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        maps, total = await publishing_service.list_user_maps(mock_db, mock_user.id)

        assert len(maps) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_workspace_maps(
        self, publishing_service, mock_db, mock_published_map
    ):
        """List maps in workspace."""
        workspace_id = uuid4()
        mock_maps = [mock_published_map]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_maps

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        maps, total = await publishing_service.list_workspace_maps(mock_db, workspace_id)

        assert len(maps) == 1


class TestPublishingServiceGetCreatorUsername:
    """Tests for get_creator_username method."""

    @pytest.mark.asyncio
    async def test_get_creator_username(
        self, publishing_service, mock_db, mock_published_map, mock_user
    ):
        """Get creator username."""
        mock_db.get.return_value = mock_user

        username = await publishing_service.get_creator_username(
            mock_db, mock_published_map
        )

        assert username == mock_user.username

    @pytest.mark.asyncio
    async def test_get_creator_username_not_found(
        self, publishing_service, mock_db, mock_published_map
    ):
        """Return 'Unknown' when user not found."""
        mock_db.get.return_value = None

        username = await publishing_service.get_creator_username(
            mock_db, mock_published_map
        )

        assert username == "Unknown"


class TestPublishingServiceEmbedCode:
    """Tests for embed code generation."""

    def test_get_embed_code(
        self, publishing_service, mock_published_map
    ):
        """Generate embed code."""
        base_url = "http://localhost:3000"

        embed_code = publishing_service.get_embed_code(mock_published_map, base_url)

        mock_published_map.get_embed_code.assert_called_with(base_url)

    def test_get_public_url(
        self, publishing_service, mock_published_map
    ):
        """Generate public URL."""
        base_url = "http://localhost:3000"

        public_url = publishing_service.get_public_url(mock_published_map, base_url)

        assert public_url == f"{base_url}/map/{mock_published_map.slug}"


class TestPublishingServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_publishing_service_returns_same_instance(self):
        """get_publishing_service should return singleton."""
        s1 = get_publishing_service()
        s2 = get_publishing_service()
        assert s1 is s2

    def test_get_publishing_service_returns_publishing_service_instance(self):
        """get_publishing_service should return PublishingService instance."""
        service = get_publishing_service()
        assert isinstance(service, PublishingService)
