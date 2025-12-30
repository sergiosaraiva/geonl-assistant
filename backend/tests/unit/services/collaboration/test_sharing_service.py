"""
Unit tests for app/services/collaboration/sharing_service.py - Sharing Service.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.collaboration import ContentType, ShareVisibility
from app.services.collaboration.sharing_service import (
    SharingService,
    ShareNotFoundError,
    ShareExpiredError,
    SharePasswordRequiredError,
    SharePasswordInvalidError,
    get_sharing_service,
)


@pytest.fixture
def sharing_service():
    """Create a sharing service instance."""
    return SharingService()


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
def mock_share(mock_user):
    """Create a mock share without password."""
    share = MagicMock()
    share.id = uuid4()
    share.share_token = "abc123def456ghi789jkl012mno345pqr678stu901vwx234yz567"
    share.content_type = ContentType.QUERY.value
    share.content_id = uuid4()
    share.workspace_id = None
    share.visibility = ShareVisibility.LINK.value
    share.password_hash = None
    share.expires_at = None
    share.view_count = 0
    share.created_by = mock_user.id
    share.created_at = datetime.now(UTC)
    share.is_expired = MagicMock(return_value=False)
    return share


@pytest.fixture
def mock_password_share(mock_user):
    """Create a mock share with password."""
    share = MagicMock()
    share.id = uuid4()
    share.share_token = "password_protected_token_here_with_64_chars_total_random_string"
    share.content_type = ContentType.QUERY.value
    share.content_id = uuid4()
    share.workspace_id = None
    share.visibility = ShareVisibility.LINK.value
    # This is a real bcrypt hash of "testpassword"
    share.password_hash = "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.GTl.2QV.q.y/YO"
    share.expires_at = None
    share.view_count = 0
    share.created_by = mock_user.id
    share.created_at = datetime.now(UTC)
    share.is_expired = MagicMock(return_value=False)
    return share


@pytest.fixture
def mock_expired_share(mock_user):
    """Create a mock expired share."""
    share = MagicMock()
    share.id = uuid4()
    share.share_token = "expired_token_string_here_with_enough_characters_for_64_total"
    share.content_type = ContentType.QUERY.value
    share.content_id = uuid4()
    share.workspace_id = None
    share.visibility = ShareVisibility.LINK.value
    share.password_hash = None
    share.expires_at = datetime.now(UTC) - timedelta(days=1)
    share.view_count = 0
    share.created_by = mock_user.id
    share.created_at = datetime.now(UTC) - timedelta(days=10)
    share.is_expired = MagicMock(return_value=True)
    return share


class TestSharingServiceCreateShareLink:
    """Tests for create_share_link method."""

    @pytest.mark.asyncio
    async def test_create_share_link_basic(self, sharing_service, mock_db, mock_user):
        """Create a basic share link."""
        share = await sharing_service.create_share_link(
            db=mock_db,
            creator_id=mock_user.id,
            content_type=ContentType.QUERY,
            content_id=uuid4(),
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_create_share_link_with_workspace(self, sharing_service, mock_db, mock_user):
        """Create share link with workspace context."""
        workspace_id = uuid4()

        share = await sharing_service.create_share_link(
            db=mock_db,
            creator_id=mock_user.id,
            content_type=ContentType.LAYER,
            content_id=uuid4(),
            workspace_id=workspace_id,
        )

        assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_create_share_link_with_password(self, sharing_service, mock_db, mock_user):
        """Create password-protected share link."""
        share = await sharing_service.create_share_link(
            db=mock_db,
            creator_id=mock_user.id,
            content_type=ContentType.MAP,
            content_id=uuid4(),
            password="securepassword123",
        )

        assert mock_db.add.called
        # Check that password was hashed (would need to inspect the added object)

    @pytest.mark.asyncio
    async def test_create_share_link_with_expiration(self, sharing_service, mock_db, mock_user):
        """Create share link with expiration."""
        share = await sharing_service.create_share_link(
            db=mock_db,
            creator_id=mock_user.id,
            content_type=ContentType.WORKFLOW,
            content_id=uuid4(),
            expires_in_days=7,
        )

        assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_create_share_link_with_visibility(self, sharing_service, mock_db, mock_user):
        """Create share link with specific visibility."""
        share = await sharing_service.create_share_link(
            db=mock_db,
            creator_id=mock_user.id,
            content_type=ContentType.QUERY,
            content_id=uuid4(),
            visibility=ShareVisibility.PUBLIC,
        )

        assert mock_db.add.called


class TestSharingServiceGetShare:
    """Tests for get_share methods."""

    @pytest.mark.asyncio
    async def test_get_share_by_token(self, sharing_service, mock_db, mock_share):
        """Get share by token."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.get_share_by_token(mock_db, mock_share.share_token)

        assert share == mock_share

    @pytest.mark.asyncio
    async def test_get_share_by_token_not_found(self, sharing_service, mock_db):
        """Raise error when share token not found."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareNotFoundError):
            await sharing_service.get_share_by_token(mock_db, "nonexistent_token")

    @pytest.mark.asyncio
    async def test_get_share_by_id(self, sharing_service, mock_db, mock_share):
        """Get share by ID."""
        mock_db.get.return_value = mock_share

        share = await sharing_service.get_share_by_id(mock_db, mock_share.id)

        assert share == mock_share

    @pytest.mark.asyncio
    async def test_get_share_by_id_not_found(self, sharing_service, mock_db):
        """Raise error when share ID not found."""
        mock_db.get.return_value = None

        with pytest.raises(ShareNotFoundError):
            await sharing_service.get_share_by_id(mock_db, uuid4())


class TestSharingServiceValidateAccess:
    """Tests for validate_share_access method."""

    @pytest.mark.asyncio
    async def test_validate_access_public_share(self, sharing_service, mock_db, mock_share):
        """Validate access to public share."""
        mock_share.visibility = ShareVisibility.PUBLIC.value

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.validate_share_access(
            mock_db, mock_share.share_token
        )

        assert share == mock_share

    @pytest.mark.asyncio
    async def test_validate_access_link_share(self, sharing_service, mock_db, mock_share):
        """Validate access to link share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.validate_share_access(
            mock_db, mock_share.share_token
        )

        assert share == mock_share

    @pytest.mark.asyncio
    async def test_validate_access_expired_share(
        self, sharing_service, mock_db, mock_expired_share
    ):
        """Raise error for expired share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_expired_share
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareExpiredError):
            await sharing_service.validate_share_access(
                mock_db, mock_expired_share.share_token
            )

    @pytest.mark.asyncio
    async def test_validate_access_password_required(
        self, sharing_service, mock_db, mock_password_share
    ):
        """Raise error when password required but not provided."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_password_share
        mock_db.execute.return_value = mock_result

        with pytest.raises(SharePasswordRequiredError):
            await sharing_service.validate_share_access(
                mock_db, mock_password_share.share_token
            )

    @pytest.mark.asyncio
    async def test_validate_access_password_invalid(
        self, sharing_service, mock_db, mock_password_share
    ):
        """Raise error when wrong password provided."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_password_share
        mock_db.execute.return_value = mock_result

        with pytest.raises(SharePasswordInvalidError):
            await sharing_service.validate_share_access(
                mock_db, mock_password_share.share_token, password="wrongpassword"
            )

    @pytest.mark.asyncio
    async def test_validate_access_private_share_wrong_user(
        self, sharing_service, mock_db, mock_share
    ):
        """Private share not accessible by wrong user."""
        mock_share.visibility = ShareVisibility.PRIVATE.value

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareNotFoundError):
            await sharing_service.validate_share_access(
                mock_db, mock_share.share_token, user_id=uuid4()
            )

    @pytest.mark.asyncio
    async def test_validate_access_private_share_creator(
        self, sharing_service, mock_db, mock_share
    ):
        """Private share accessible by creator."""
        mock_share.visibility = ShareVisibility.PRIVATE.value

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.validate_share_access(
            mock_db, mock_share.share_token, user_id=mock_share.created_by
        )

        assert share == mock_share


class TestSharingServiceIncrementViewCount:
    """Tests for increment_view_count method."""

    @pytest.mark.asyncio
    async def test_increment_view_count(self, sharing_service, mock_db, mock_share):
        """Increment view count."""
        initial_count = mock_share.view_count

        await sharing_service.increment_view_count(mock_db, mock_share)

        assert mock_share.view_count == initial_count + 1
        assert mock_db.flush.called


class TestSharingServiceListShares:
    """Tests for listing share methods."""

    @pytest.mark.asyncio
    async def test_list_user_shares(self, sharing_service, mock_db, mock_user, mock_share):
        """List shares created by user."""
        mock_shares = [mock_share]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_shares

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        shares, total = await sharing_service.list_user_shares(mock_db, mock_user.id)

        assert len(shares) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_user_shares_filtered(
        self, sharing_service, mock_db, mock_user, mock_share
    ):
        """List user shares filtered by content type."""
        mock_shares = [mock_share]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_shares

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        shares, total = await sharing_service.list_user_shares(
            mock_db, mock_user.id, content_type=ContentType.QUERY
        )

        assert len(shares) == 1

    @pytest.mark.asyncio
    async def test_list_workspace_shares(self, sharing_service, mock_db, mock_share):
        """List shares in a workspace."""
        workspace_id = uuid4()
        mock_shares = [mock_share]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_shares

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        shares, total = await sharing_service.list_workspace_shares(mock_db, workspace_id)

        assert len(shares) == 1


class TestSharingServiceRevokeShare:
    """Tests for revoke_share method."""

    @pytest.mark.asyncio
    async def test_revoke_share_by_creator(
        self, sharing_service, mock_db, mock_share
    ):
        """Creator can revoke their share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        await sharing_service.revoke_share(
            mock_db, mock_share.share_token, mock_share.created_by
        )

        assert mock_db.delete.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_revoke_share_not_creator(
        self, sharing_service, mock_db, mock_share
    ):
        """Non-creator cannot revoke share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareNotFoundError):
            await sharing_service.revoke_share(mock_db, mock_share.share_token, uuid4())


class TestSharingServiceUpdateShare:
    """Tests for update_share method."""

    @pytest.mark.asyncio
    async def test_update_share_visibility(
        self, sharing_service, mock_db, mock_share
    ):
        """Update share visibility."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.update_share(
            mock_db,
            token=mock_share.share_token,
            user_id=mock_share.created_by,
            visibility=ShareVisibility.PUBLIC,
        )

        assert share.visibility == ShareVisibility.PUBLIC.value

    @pytest.mark.asyncio
    async def test_update_share_add_password(
        self, sharing_service, mock_db, mock_share
    ):
        """Add password to share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.update_share(
            mock_db,
            token=mock_share.share_token,
            user_id=mock_share.created_by,
            password="newpassword",
        )

        assert share.password_hash is not None

    @pytest.mark.asyncio
    async def test_update_share_clear_password(
        self, sharing_service, mock_db, mock_password_share
    ):
        """Clear password from share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_password_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.update_share(
            mock_db,
            token=mock_password_share.share_token,
            user_id=mock_password_share.created_by,
            clear_password=True,
        )

        assert share.password_hash is None

    @pytest.mark.asyncio
    async def test_update_share_add_expiration(
        self, sharing_service, mock_db, mock_share
    ):
        """Add expiration to share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        share = await sharing_service.update_share(
            mock_db,
            token=mock_share.share_token,
            user_id=mock_share.created_by,
            expires_in_days=30,
        )

        assert share.expires_at is not None

    @pytest.mark.asyncio
    async def test_update_share_not_creator(
        self, sharing_service, mock_db, mock_share
    ):
        """Non-creator cannot update share."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_share
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareNotFoundError):
            await sharing_service.update_share(
                mock_db,
                token=mock_share.share_token,
                user_id=uuid4(),
                visibility=ShareVisibility.PUBLIC,
            )


class TestSharingServiceGetCreatorUsername:
    """Tests for get_creator_username method."""

    @pytest.mark.asyncio
    async def test_get_creator_username(
        self, sharing_service, mock_db, mock_share, mock_user
    ):
        """Get username of share creator."""
        mock_db.get.return_value = mock_user

        username = await sharing_service.get_creator_username(mock_db, mock_share)

        assert username == mock_user.username

    @pytest.mark.asyncio
    async def test_get_creator_username_not_found(
        self, sharing_service, mock_db, mock_share
    ):
        """Return 'Unknown' when user not found."""
        mock_db.get.return_value = None

        username = await sharing_service.get_creator_username(mock_db, mock_share)

        assert username == "Unknown"


class TestSharingServicePasswordHashing:
    """Tests for password hashing methods."""

    def test_hash_password(self, sharing_service):
        """Password should be hashed."""
        password = "testpassword123"
        hashed = sharing_service._hash_password(password)

        assert hashed != password
        assert hashed.startswith("$2b$")  # bcrypt prefix

    def test_verify_password_correct(self, sharing_service):
        """Correct password should verify."""
        password = "testpassword123"
        hashed = sharing_service._hash_password(password)

        assert sharing_service._verify_password(password, hashed) is True

    def test_verify_password_incorrect(self, sharing_service):
        """Incorrect password should not verify."""
        password = "testpassword123"
        hashed = sharing_service._hash_password(password)

        assert sharing_service._verify_password("wrongpassword", hashed) is False


class TestSharingServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_sharing_service_returns_same_instance(self):
        """get_sharing_service should return singleton."""
        s1 = get_sharing_service()
        s2 = get_sharing_service()
        assert s1 is s2

    def test_get_sharing_service_returns_sharing_service_instance(self):
        """get_sharing_service should return SharingService instance."""
        service = get_sharing_service()
        assert isinstance(service, SharingService)
