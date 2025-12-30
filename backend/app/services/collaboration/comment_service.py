"""
CommentService - Manage comments with optional spatial anchoring.

Handles:
- Creating and managing comments on workspace content
- Threaded replies
- Spatial comments anchored to map locations
"""
import json
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from geoalchemy2.functions import ST_AsGeoJSON, ST_GeomFromGeoJSON, ST_SetSRID
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collaboration import Comment, ContentType
from app.models.user import User

logger = logging.getLogger(__name__)


class CommentServiceError(Exception):
    """Base exception for CommentService errors."""
    pass


class CommentNotFoundError(CommentServiceError):
    """Raised when a comment is not found."""
    pass


class CommentAccessDeniedError(CommentServiceError):
    """Raised when user doesn't have access to a comment."""
    pass


class CommentService:
    """
    Manage comments on workspace content.

    Provides methods for:
    - Creating comments with optional spatial anchors
    - Managing comment threads
    - Listing and filtering comments
    """

    def _make_point_geojson(self, lng: float, lat: float) -> str:
        """Create a GeoJSON Point string."""
        return json.dumps({
            "type": "Point",
            "coordinates": [lng, lat]
        })

    async def create_comment(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        content_type: ContentType,
        content_id: UUID,
        body: str,
        parent_id: UUID | None = None,
        location: dict[str, float] | None = None,
    ) -> Comment:
        """
        Create a new comment.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User creating the comment
            content_type: Type of content being commented on
            content_id: ID of the content
            body: Comment text
            parent_id: Optional parent comment for replies
            location: Optional location {'lng': float, 'lat': float}

        Returns:
            Created Comment
        """
        # Create the comment
        comment = Comment(
            workspace_id=workspace_id,
            content_type=content_type.value,
            content_id=content_id,
            user_id=user_id,
            parent_id=parent_id,
            body=body,
        )

        # Set geometry if location provided
        if location:
            geojson = self._make_point_geojson(location['lng'], location['lat'])
            comment.geometry = func.ST_SetSRID(
                func.ST_GeomFromGeoJSON(geojson),
                4326
            )

        db.add(comment)
        await db.flush()

        logger.info(
            f"User {user_id} created comment {comment.id} on {content_type.value} {content_id}"
        )
        return comment

    async def get_comment(
        self,
        db: AsyncSession,
        comment_id: UUID,
    ) -> Comment:
        """
        Get a comment by ID.

        Args:
            db: Database session
            comment_id: Comment UUID

        Returns:
            Comment

        Raises:
            CommentNotFoundError: If comment not found
        """
        comment = await db.get(Comment, comment_id)
        if not comment:
            raise CommentNotFoundError(f"Comment {comment_id} not found")
        return comment

    async def update_comment(
        self,
        db: AsyncSession,
        comment_id: UUID,
        user_id: UUID,
        body: str,
    ) -> Comment:
        """
        Update a comment's text.

        Args:
            db: Database session
            comment_id: Comment UUID
            user_id: User making the update
            body: New comment text

        Returns:
            Updated Comment

        Raises:
            CommentNotFoundError: If comment not found
            CommentAccessDeniedError: If user doesn't own the comment
        """
        comment = await self.get_comment(db, comment_id)

        if comment.user_id != user_id:
            raise CommentAccessDeniedError(
                f"User {user_id} cannot edit comment {comment_id}"
            )

        comment.body = body
        comment.updated_at = datetime.now(UTC)
        await db.flush()

        logger.info(f"User {user_id} updated comment {comment_id}")
        return comment

    async def delete_comment(
        self,
        db: AsyncSession,
        comment_id: UUID,
        user_id: UUID,
        is_admin: bool = False,
    ) -> None:
        """
        Delete a comment.

        Args:
            db: Database session
            comment_id: Comment UUID
            user_id: User requesting deletion
            is_admin: Whether user has admin privileges

        Raises:
            CommentNotFoundError: If comment not found
            CommentAccessDeniedError: If user doesn't own the comment
        """
        comment = await self.get_comment(db, comment_id)

        # Check permission (owner or admin can delete)
        if not is_admin and comment.user_id != user_id:
            raise CommentAccessDeniedError(
                f"User {user_id} cannot delete comment {comment_id}"
            )

        # Delete comment (cascade will delete replies)
        await db.delete(comment)
        await db.flush()

        logger.info(f"User {user_id} deleted comment {comment_id}")

    async def list_comments(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        content_type: ContentType | None = None,
        content_id: UUID | None = None,
        parent_id: UUID | None = None,
        include_replies: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[Comment, User, int]], int]:
        """
        List comments with user info and reply counts.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            content_type: Optional filter by content type
            content_id: Optional filter by content ID
            parent_id: Optional filter by parent (None = top-level only)
            include_replies: If False and parent_id is None, only top-level comments
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of ((comment, user, reply_count) list, total count)
        """
        # Subquery for reply counts
        reply_count_subq = (
            select(
                Comment.parent_id,
                func.count(Comment.id).label("reply_count")
            )
            .where(Comment.workspace_id == workspace_id)
            .where(Comment.parent_id.isnot(None))
            .group_by(Comment.parent_id)
            .subquery()
        )

        # Main query
        query = (
            select(
                Comment,
                User,
                func.coalesce(reply_count_subq.c.reply_count, 0).label("reply_count")
            )
            .join(User, Comment.user_id == User.id)
            .outerjoin(reply_count_subq, Comment.id == reply_count_subq.c.parent_id)
            .where(Comment.workspace_id == workspace_id)
        )

        if content_type:
            query = query.where(Comment.content_type == content_type.value)

        if content_id:
            query = query.where(Comment.content_id == content_id)

        if parent_id:
            # Get replies to a specific comment
            query = query.where(Comment.parent_id == parent_id)
        elif not include_replies:
            # Only top-level comments
            query = query.where(Comment.parent_id.is_(None))

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = (
            query
            .order_by(Comment.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        result = await db.execute(query)
        comments_with_info = [
            (row[0], row[1], row[2])
            for row in result.fetchall()
        ]

        return comments_with_info, total

    async def get_comment_with_user(
        self,
        db: AsyncSession,
        comment_id: UUID,
    ) -> tuple[Comment, User, int]:
        """
        Get a comment with user info and reply count.

        Args:
            db: Database session
            comment_id: Comment UUID

        Returns:
            Tuple of (comment, user, reply_count)

        Raises:
            CommentNotFoundError: If comment not found
        """
        # Subquery for reply count
        reply_count_subq = (
            select(func.count(Comment.id))
            .where(Comment.parent_id == comment_id)
            .scalar_subquery()
        )

        query = (
            select(Comment, User, reply_count_subq)
            .join(User, Comment.user_id == User.id)
            .where(Comment.id == comment_id)
        )

        result = await db.execute(query)
        row = result.fetchone()

        if not row:
            raise CommentNotFoundError(f"Comment {comment_id} not found")

        return row[0], row[1], row[2] or 0

    async def get_comment_location(
        self,
        db: AsyncSession,
        comment: Comment,
    ) -> dict[str, float] | None:
        """
        Get the location of a spatial comment as a dict.

        Args:
            db: Database session
            comment: Comment instance

        Returns:
            Location dict {'lng': float, 'lat': float} or None
        """
        # Query the database directly to avoid lazy loading issues
        # that can cause greenlet errors in async contexts
        query = select(
            func.ST_AsGeoJSON(Comment.geometry)
        ).where(Comment.id == comment.id)

        result = await db.execute(query)
        geojson_str = result.scalar()

        if not geojson_str:
            return None

        geojson = json.loads(geojson_str)
        coords = geojson.get("coordinates", [])
        if len(coords) >= 2:
            return {"lng": coords[0], "lat": coords[1]}

        return None

    async def list_spatial_comments(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        content_type: ContentType | None = None,
        content_id: UUID | None = None,
        bbox: tuple[float, float, float, float] | None = None,
    ) -> list[tuple[Comment, User, dict[str, float]]]:
        """
        List spatial comments (those with locations).

        Args:
            db: Database session
            workspace_id: Workspace UUID
            content_type: Optional filter by content type
            content_id: Optional filter by content ID
            bbox: Optional bounding box (minx, miny, maxx, maxy)

        Returns:
            List of (comment, user, location) tuples
        """
        query = (
            select(Comment, User, func.ST_AsGeoJSON(Comment.geometry))
            .join(User, Comment.user_id == User.id)
            .where(Comment.workspace_id == workspace_id)
            .where(Comment.geometry.isnot(None))
        )

        if content_type:
            query = query.where(Comment.content_type == content_type.value)

        if content_id:
            query = query.where(Comment.content_id == content_id)

        if bbox:
            minx, miny, maxx, maxy = bbox
            envelope = func.ST_MakeEnvelope(minx, miny, maxx, maxy, 4326)
            query = query.where(func.ST_Intersects(Comment.geometry, envelope))

        result = await db.execute(query)

        comments_with_location = []
        for row in result.fetchall():
            comment, user, geojson_str = row
            if geojson_str:
                geojson = json.loads(geojson_str)
                coords = geojson.get("coordinates", [])
                if len(coords) >= 2:
                    location = {"lng": coords[0], "lat": coords[1]}
                    comments_with_location.append((comment, user, location))

        return comments_with_location


@lru_cache(maxsize=1)
def get_comment_service() -> CommentService:
    """Get or create the CommentService singleton."""
    return CommentService()
