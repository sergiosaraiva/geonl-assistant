"""
Integration tests for Collaboration API endpoints.

Tests the full API flow including:
- Workspace creation and management
- Member invitation and role management
- Share link creation and access
- Map publishing
- Comments with spatial anchoring
"""
import pytest
from datetime import UTC, datetime
from httpx import AsyncClient
from uuid import uuid4

from app.models.collaboration import WorkspaceRole


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def workspace_data():
    """Sample workspace creation data."""
    return {
        "name": "Test Workspace",
        "description": "A test workspace for integration tests",
        "settings": {
            "default_visibility": "private",
            "allow_public_sharing": True,
            "allow_comments": True,
        }
    }


@pytest.fixture
def map_config():
    """Sample map configuration."""
    return {
        "center": [-122.4194, 37.7749],
        "zoom": 12,
        "layers": [
            {"id": "base", "type": "tile", "url": "https://example.com/tiles/{z}/{x}/{y}.png"}
        ],
        "style": {"theme": "light"},
    }


# =============================================================================
# Workspace Tests
# =============================================================================


class TestWorkspaceAPI:
    """Integration tests for workspace endpoints."""

    @pytest.mark.asyncio
    async def test_create_workspace(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Create a new workspace."""
        response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["workspace"]["name"] == workspace_data["name"]
        assert data["workspace"]["current_user_role"] == "owner"

    @pytest.mark.asyncio
    async def test_list_workspaces(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """List user's workspaces."""
        # Create a workspace first
        await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )

        response = await client.get(
            "/api/v1/workspaces",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "workspaces" in data
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_get_workspace(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Get workspace details."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Get workspace
        response = await client.get(
            f"/api/v1/workspaces/{workspace_id}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["workspace"]["id"] == workspace_id

    @pytest.mark.asyncio
    async def test_update_workspace(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Update workspace settings."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Update workspace
        response = await client.put(
            f"/api/v1/workspaces/{workspace_id}",
            json={"name": "Updated Workspace Name"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["workspace"]["name"] == "Updated Workspace Name"

    @pytest.mark.asyncio
    async def test_delete_workspace(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Delete a workspace."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Delete workspace
        response = await client.delete(
            f"/api/v1/workspaces/{workspace_id}",
            headers=auth_headers,
        )

        assert response.status_code == 204

        # Verify it's gone
        get_response = await client.get(
            f"/api/v1/workspaces/{workspace_id}",
            headers=auth_headers,
        )
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_workspace_access_denied_for_non_member(
        self, client: AsyncClient, auth_headers: dict, auth_headers_user2: dict, workspace_data: dict
    ):
        """Non-members cannot access workspace."""
        # Create workspace as user 1
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Try to access as user 2
        response = await client.get(
            f"/api/v1/workspaces/{workspace_id}",
            headers=auth_headers_user2,
        )

        assert response.status_code == 403


# =============================================================================
# Member Management Tests
# =============================================================================


class TestMemberAPI:
    """Integration tests for member management endpoints."""

    @pytest.mark.asyncio
    async def test_invite_member(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict, test_user2_email: str
    ):
        """Invite a user to workspace."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Invite member
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/members",
            json={"email": test_user2_email, "role": "editor"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["member"]["role"] == "editor"

    @pytest.mark.asyncio
    async def test_list_members(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """List workspace members."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # List members
        response = await client.get(
            f"/api/v1/workspaces/{workspace_id}/members",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["members"]) == 1  # Owner is automatically a member
        assert data["members"][0]["role"] == "owner"

    @pytest.mark.asyncio
    async def test_update_member_role(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict,
        test_user2_email: str, test_user2_id: str
    ):
        """Update a member's role."""
        # Create workspace and invite member
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        await client.post(
            f"/api/v1/workspaces/{workspace_id}/members",
            json={"email": test_user2_email, "role": "viewer"},
            headers=auth_headers,
        )

        # Update role
        response = await client.put(
            f"/api/v1/workspaces/{workspace_id}/members/{test_user2_id}",
            json={"role": "admin"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["member"]["role"] == "admin"

    @pytest.mark.asyncio
    async def test_remove_member(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict,
        test_user2_email: str, test_user2_id: str
    ):
        """Remove a member from workspace."""
        # Create workspace and invite member
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        await client.post(
            f"/api/v1/workspaces/{workspace_id}/members",
            json={"email": test_user2_email, "role": "editor"},
            headers=auth_headers,
        )

        # Remove member
        response = await client.delete(
            f"/api/v1/workspaces/{workspace_id}/members/{test_user2_id}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["success"] is True

    @pytest.mark.asyncio
    async def test_cannot_remove_owner(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict, test_user_id: str
    ):
        """Cannot remove the workspace owner."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Try to remove owner
        response = await client.delete(
            f"/api/v1/workspaces/{workspace_id}/members/{test_user_id}",
            headers=auth_headers,
        )

        assert response.status_code == 403


# =============================================================================
# Sharing Tests
# =============================================================================


class TestSharingAPI:
    """Integration tests for sharing endpoints."""

    @pytest.mark.asyncio
    async def test_create_share_link(self, client: AsyncClient, auth_headers: dict):
        """Create a share link."""
        response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert "share_token" in data["share_link"]
        assert "full_url" in data

    @pytest.mark.asyncio
    async def test_create_password_protected_share(self, client: AsyncClient, auth_headers: dict):
        """Create a password-protected share link."""
        response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
                "password": "secretpassword",
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["share_link"]["has_password"] is True

    @pytest.mark.asyncio
    async def test_create_expiring_share(self, client: AsyncClient, auth_headers: dict):
        """Create an expiring share link."""
        response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
                "expires_in_days": 7,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["share_link"]["expires_at"] is not None

    @pytest.mark.asyncio
    async def test_access_shared_content(self, client: AsyncClient, auth_headers: dict):
        """Access shared content via token."""
        # Create share
        create_response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
            },
            headers=auth_headers,
        )
        token = create_response.json()["share_link"]["share_token"]

        # Access share (public endpoint, no auth needed)
        response = await client.get(f"/api/v1/share/{token}")

        assert response.status_code == 200
        data = response.json()
        assert data["content_type"] == "query"

    @pytest.mark.asyncio
    async def test_password_required_for_protected_share(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Password-protected shares require password."""
        # Create protected share
        create_response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
                "password": "secretpassword",
            },
            headers=auth_headers,
        )
        token = create_response.json()["share_link"]["share_token"]

        # Try to access without password
        response = await client.get(f"/api/v1/share/{token}")

        assert response.status_code == 401
        assert "SHARE_PASSWORD_REQUIRED" in str(response.json())

    @pytest.mark.asyncio
    async def test_revoke_share_link(self, client: AsyncClient, auth_headers: dict):
        """Revoke a share link."""
        # Create share
        create_response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
            },
            headers=auth_headers,
        )
        token = create_response.json()["share_link"]["share_token"]

        # Revoke
        response = await client.delete(
            f"/api/v1/share/{token}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["success"] is True

        # Verify it's gone
        access_response = await client.get(f"/api/v1/share/{token}")
        assert access_response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_user_shares(self, client: AsyncClient, auth_headers: dict):
        """List user's share links."""
        # Create a share
        await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
            },
            headers=auth_headers,
        )

        # List shares
        response = await client.get(
            "/api/v1/share/user/list",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "shares" in data
        assert data["total"] >= 1


# =============================================================================
# Publishing Tests
# =============================================================================


class TestPublishingAPI:
    """Integration tests for map publishing endpoints."""

    @pytest.mark.asyncio
    async def test_publish_map(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Publish a map."""
        response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Test Map",
                "description": "A test published map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert "slug" in data["map"]
        assert "public_url" in data

    @pytest.mark.asyncio
    async def test_publish_map_with_custom_slug(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Publish a map with custom slug."""
        custom_slug = f"my-custom-map-{uuid4().hex[:8]}"

        response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Custom Slug Map",
                "config": map_config,
                "is_public": True,
                "custom_slug": custom_slug,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["map"]["slug"] == custom_slug

    @pytest.mark.asyncio
    async def test_get_published_map(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Get a published map by slug."""
        # Publish map
        publish_response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Test Map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )
        slug = publish_response.json()["map"]["slug"]

        # Get map (public endpoint)
        response = await client.get(f"/api/v1/publish/{slug}")

        assert response.status_code == 200
        data = response.json()
        assert data["slug"] == slug
        assert "config" in data

    @pytest.mark.asyncio
    async def test_update_published_map(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Update a published map."""
        # Publish map
        publish_response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Test Map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )
        slug = publish_response.json()["map"]["slug"]

        # Update map
        response = await client.put(
            f"/api/v1/publish/{slug}",
            json={"title": "Updated Map Title"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["map"]["title"] == "Updated Map Title"

    @pytest.mark.asyncio
    async def test_unpublish_map(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Unpublish a map."""
        # Publish map
        publish_response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Test Map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )
        slug = publish_response.json()["map"]["slug"]

        # Unpublish
        response = await client.delete(
            f"/api/v1/publish/{slug}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["success"] is True

        # Verify it's gone
        get_response = await client.get(f"/api/v1/publish/{slug}")
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_public_maps(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """List publicly visible maps."""
        # Publish a public map
        await client.post(
            "/api/v1/publish",
            json={
                "title": "Public Test Map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )

        # List public maps (public endpoint)
        response = await client.get("/api/v1/publish")

        assert response.status_code == 200
        data = response.json()
        assert "maps" in data
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_private_map_not_in_public_list(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Private maps don't appear in public listing."""
        # Publish a private map
        publish_response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Private Test Map",
                "config": map_config,
                "is_public": False,
            },
            headers=auth_headers,
        )
        private_slug = publish_response.json()["map"]["slug"]

        # List public maps
        response = await client.get("/api/v1/publish")

        data = response.json()
        slugs = [m["slug"] for m in data["maps"]]
        assert private_slug not in slugs

    @pytest.mark.asyncio
    async def test_get_map_embed(
        self, client: AsyncClient, auth_headers: dict, map_config: dict
    ):
        """Get map configuration for embedding."""
        # Publish map
        publish_response = await client.post(
            "/api/v1/publish",
            json={
                "title": "Embeddable Map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )
        slug = publish_response.json()["map"]["slug"]

        # Get embed data
        response = await client.get(f"/api/v1/embed/map/{slug}")

        assert response.status_code == 200
        data = response.json()
        assert data["embed"] is True
        assert "config" in data


# =============================================================================
# Comment Tests
# =============================================================================


class TestCommentAPI:
    """Integration tests for comment endpoints."""

    @pytest.mark.asyncio
    async def test_create_comment(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Create a comment on workspace content."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Create comment
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/comments",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "body": "This is a test comment",
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["comment"]["body"] == "This is a test comment"

    @pytest.mark.asyncio
    async def test_create_spatial_comment(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Create a comment with spatial location."""
        # Create workspace
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Create spatial comment
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/comments",
            json={
                "content_type": "map",
                "content_id": str(uuid4()),
                "body": "Comment at this location",
                "location": {"lng": -122.4194, "lat": 37.7749},
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["comment"]["location"] is not None
        assert data["comment"]["location"]["lng"] == -122.4194

    @pytest.mark.asyncio
    async def test_create_reply_comment(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """Create a reply to an existing comment."""
        # Create workspace and parent comment
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        content_id = str(uuid4())
        parent_response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/comments",
            json={
                "content_type": "query",
                "content_id": content_id,
                "body": "Parent comment",
            },
            headers=auth_headers,
        )
        parent_id = parent_response.json()["comment"]["id"]

        # Create reply
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/comments",
            json={
                "content_type": "query",
                "content_id": content_id,
                "body": "This is a reply",
                "parent_id": parent_id,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["comment"]["parent_id"] == parent_id

    @pytest.mark.asyncio
    async def test_list_comments(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """List comments in a workspace."""
        # Create workspace and comment
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        await client.post(
            f"/api/v1/workspaces/{workspace_id}/comments",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "body": "Test comment",
            },
            headers=auth_headers,
        )

        # List comments
        response = await client.get(
            f"/api/v1/workspaces/{workspace_id}/comments",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["comments"]) >= 1
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_delete_own_comment(
        self, client: AsyncClient, auth_headers: dict, workspace_data: dict
    ):
        """User can delete their own comment."""
        # Create workspace and comment
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        comment_response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/comments",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "body": "Comment to delete",
            },
            headers=auth_headers,
        )
        comment_id = comment_response.json()["comment"]["id"]

        # Delete comment
        response = await client.delete(
            f"/api/v1/comments/{comment_id}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["success"] is True


# =============================================================================
# Authorization Tests
# =============================================================================


class TestAuthorizationAPI:
    """Integration tests for authorization enforcement."""

    @pytest.mark.asyncio
    async def test_viewer_cannot_invite_members(
        self, client: AsyncClient, auth_headers: dict, auth_headers_user2: dict,
        workspace_data: dict, test_user2_email: str, test_user3_email: str
    ):
        """Viewer role cannot invite new members."""
        # Create workspace as user 1
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Invite user 2 as viewer
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/members",
            json={"email": test_user2_email, "role": "viewer"},
            headers=auth_headers,
        )

        # User 2 tries to invite user 3 - should fail
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/members",
            json={"email": test_user3_email, "role": "viewer"},
            headers=auth_headers_user2,
        )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_non_owner_cannot_delete_workspace(
        self, client: AsyncClient, auth_headers: dict, auth_headers_user2: dict,
        workspace_data: dict, test_user2_email: str
    ):
        """Only owner can delete workspace."""
        # Create workspace as user 1
        create_response = await client.post(
            "/api/v1/workspaces",
            json=workspace_data,
            headers=auth_headers,
        )
        workspace_id = create_response.json()["workspace"]["id"]

        # Invite user 2 as admin
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/members",
            json={"email": test_user2_email, "role": "admin"},
            headers=auth_headers,
        )

        # User 2 (admin) tries to delete - should fail
        response = await client.delete(
            f"/api/v1/workspaces/{workspace_id}",
            headers=auth_headers_user2,
        )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_cannot_revoke_others_share_link(
        self, client: AsyncClient, auth_headers: dict, auth_headers_user2: dict
    ):
        """Users cannot revoke share links they didn't create."""
        # User 1 creates share
        create_response = await client.post(
            "/api/v1/share",
            json={
                "content_type": "query",
                "content_id": str(uuid4()),
                "visibility": "link",
            },
            headers=auth_headers,
        )
        token = create_response.json()["share_link"]["share_token"]

        # User 2 tries to revoke - should fail (returns 404 to not reveal existence)
        response = await client.delete(
            f"/api/v1/share/{token}",
            headers=auth_headers_user2,
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_cannot_edit_others_published_map(
        self, client: AsyncClient, auth_headers: dict, auth_headers_user2: dict, map_config: dict
    ):
        """Users cannot edit maps they didn't publish."""
        # User 1 publishes map
        publish_response = await client.post(
            "/api/v1/publish",
            json={
                "title": "User 1's Map",
                "config": map_config,
                "is_public": True,
            },
            headers=auth_headers,
        )
        slug = publish_response.json()["map"]["slug"]

        # User 2 tries to edit - should fail
        response = await client.put(
            f"/api/v1/publish/{slug}",
            json={"title": "Hacked Title"},
            headers=auth_headers_user2,
        )

        assert response.status_code == 403
