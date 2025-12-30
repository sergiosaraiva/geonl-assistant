"""
SavedQueryService - Manages saved queries for reuse and sharing.
"""
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.saved_query import SavedQuery, SavedQueryView
from app.schemas.saved_query import SaveQueryRequest, UpdateSavedQueryRequest


class SavedQueryLimitError(Exception):
    """User has reached saved query limit."""

    pass


class SavedQueryNotFoundError(Exception):
    """Saved query not found or not owned by user."""

    pass


class SavedQueryService:
    """Service for managing saved queries."""

    MAX_QUERIES_FREE = 50
    MAX_QUERIES_PRO = 500  # TODO: Implement pro tier check

    async def save_query(
        self,
        db: AsyncSession,
        user_id: UUID,
        request: SaveQueryRequest,
    ) -> SavedQuery:
        """Save a new query."""
        # Check limit
        count = await self._get_user_query_count(db, user_id)
        if count >= self.MAX_QUERIES_FREE:  # TODO: Check pro status
            raise SavedQueryLimitError(
                f"Maximum {self.MAX_QUERIES_FREE} saved queries reached"
            )

        query = SavedQuery(
            user_id=user_id,
            name=request.name,
            description=request.description,
            natural_query=request.natural_query,
            query_intent=request.query_intent,
            tags=request.tags,
        )
        db.add(query)
        await db.flush()
        return query

    async def get_user_queries(
        self,
        db: AsyncSession,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        tags: list[str] | None = None,
    ) -> tuple[list[SavedQuery], int]:
        """Get user's saved queries with pagination."""
        stmt = select(SavedQuery).where(SavedQuery.user_id == user_id)

        if search:
            search_pattern = f"%{search}%"
            stmt = stmt.where(
                SavedQuery.name.ilike(search_pattern)
                | SavedQuery.description.ilike(search_pattern)
                | SavedQuery.natural_query.ilike(search_pattern)
            )

        if tags:
            stmt = stmt.where(SavedQuery.tags.overlap(tags))

        # Count total
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt) or 0

        # Paginate
        stmt = stmt.order_by(SavedQuery.updated_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        result = await db.execute(stmt)
        return list(result.scalars().all()), total

    async def get_query(
        self,
        db: AsyncSession,
        query_id: UUID,
        user_id: UUID,
    ) -> SavedQuery:
        """Get a saved query by ID (must be owned by user)."""
        stmt = select(SavedQuery).where(
            SavedQuery.id == query_id,
            SavedQuery.user_id == user_id,
        )
        result = await db.execute(stmt)
        query = result.scalar_one_or_none()

        if not query:
            raise SavedQueryNotFoundError("Query not found")

        return query

    async def update_query(
        self,
        db: AsyncSession,
        query_id: UUID,
        user_id: UUID,
        request: UpdateSavedQueryRequest,
    ) -> SavedQuery:
        """Update a saved query."""
        query = await self.get_query(db, query_id, user_id)

        if request.name is not None:
            query.name = request.name
        if request.description is not None:
            query.description = request.description
        if request.tags is not None:
            query.tags = request.tags

        await db.flush()
        return query

    async def delete_query(
        self,
        db: AsyncSession,
        query_id: UUID,
        user_id: UUID,
    ) -> None:
        """Delete a saved query."""
        query = await self.get_query(db, query_id, user_id)
        await db.delete(query)
        await db.flush()

    async def share_query(
        self,
        db: AsyncSession,
        query_id: UUID,
        user_id: UUID,
    ) -> str:
        """Generate share link for a query."""
        query = await self.get_query(db, query_id, user_id)

        if not query.share_token:
            query.share_token = uuid4()
            query.is_public = True
            await db.flush()

        return f"{settings.frontend_url}/query/{query.share_token}"

    async def unshare_query(
        self,
        db: AsyncSession,
        query_id: UUID,
        user_id: UUID,
    ) -> None:
        """Revoke share link for a query."""
        query = await self.get_query(db, query_id, user_id)
        query.share_token = None
        query.is_public = False
        await db.flush()

    async def get_public_query(
        self,
        db: AsyncSession,
        share_token: UUID,
    ) -> SavedQuery:
        """Get a public query by share token."""
        stmt = (
            select(SavedQuery)
            .options(selectinload(SavedQuery.user))
            .where(
                SavedQuery.share_token == share_token,
                SavedQuery.is_public == True,  # noqa: E712
            )
        )
        result = await db.execute(stmt)
        query = result.scalar_one_or_none()

        if not query:
            raise SavedQueryNotFoundError("Shared query not found")

        return query

    async def get_public_queries(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        sort_by: str = "popular",  # popular, recent
    ) -> tuple[list[SavedQuery], int]:
        """Get public queries for gallery."""
        stmt = (
            select(SavedQuery)
            .options(selectinload(SavedQuery.user))
            .where(SavedQuery.is_public == True)  # noqa: E712
        )

        if search:
            search_pattern = f"%{search}%"
            stmt = stmt.where(
                SavedQuery.name.ilike(search_pattern)
                | SavedQuery.description.ilike(search_pattern)
                | SavedQuery.natural_query.ilike(search_pattern)
            )

        # Count total
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt) or 0

        # Sort
        if sort_by == "popular":
            stmt = stmt.order_by(SavedQuery.run_count.desc())
        else:
            stmt = stmt.order_by(SavedQuery.created_at.desc())

        # Paginate
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        result = await db.execute(stmt)
        return list(result.scalars().all()), total

    async def record_run(
        self,
        db: AsyncSession,
        query_id: UUID,
    ) -> None:
        """Record that a query was run."""
        stmt = (
            update(SavedQuery)
            .where(SavedQuery.id == query_id)
            .values(
                run_count=SavedQuery.run_count + 1,
                last_run_at=func.now(),
            )
        )
        await db.execute(stmt)

    async def record_view(
        self,
        db: AsyncSession,
        query_id: UUID,
        viewer_id: UUID | None,
    ) -> None:
        """Record a view of a public query."""
        view = SavedQueryView(
            query_id=query_id,
            viewer_id=viewer_id,
        )
        db.add(view)
        await db.flush()

    async def get_view_count(
        self,
        db: AsyncSession,
        query_id: UUID,
    ) -> int:
        """Get the view count for a query."""
        stmt = select(func.count()).where(SavedQueryView.query_id == query_id)
        return await db.scalar(stmt) or 0

    async def _get_user_query_count(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> int:
        """Get count of user's saved queries."""
        stmt = select(func.count()).where(SavedQuery.user_id == user_id)
        return await db.scalar(stmt) or 0

    async def duplicate_query(
        self,
        db: AsyncSession,
        query_id: UUID,
        user_id: UUID,
        new_name: str | None = None,
    ) -> SavedQuery:
        """Duplicate a saved query."""
        original = await self.get_query(db, query_id, user_id)

        # Check limit before duplicating
        count = await self._get_user_query_count(db, user_id)
        if count >= self.MAX_QUERIES_FREE:
            raise SavedQueryLimitError(
                f"Maximum {self.MAX_QUERIES_FREE} saved queries reached"
            )

        new_query = SavedQuery(
            user_id=user_id,
            name=new_name or f"{original.name} (copy)",
            description=original.description,
            natural_query=original.natural_query,
            query_intent=original.query_intent,
            tags=original.tags.copy() if original.tags else [],
        )
        db.add(new_query)
        await db.flush()
        return new_query


# Singleton
_saved_query_service: SavedQueryService | None = None


def get_saved_query_service() -> SavedQueryService:
    """Get saved query service singleton."""
    global _saved_query_service
    if _saved_query_service is None:
        _saved_query_service = SavedQueryService()
    return _saved_query_service
