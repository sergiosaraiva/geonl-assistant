"""
Query history service - manages user query history.
"""
import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.query_history import QueryHistory
from app.schemas.query import QueryHistoryItem, QueryHistoryResponse, QueryIntent

logger = logging.getLogger(__name__)


class QueryHistoryService:
    """Service for managing query history."""

    async def save_query(
        self,
        db: AsyncSession,
        user_id: uuid.UUID,
        natural_query: str,
        generated_sql: str | None = None,
        result_count: int = 0,
        execution_time_ms: int = 0,
        success: bool = True,
        error_message: str | None = None,
        query_intent: QueryIntent | None = None,
        session_id: str | None = None,
    ) -> QueryHistory:
        """
        Save a query to history.

        Args:
            db: Database session
            user_id: User who executed the query
            natural_query: The natural language query text
            generated_sql: The generated SQL (if any)
            result_count: Number of results returned
            execution_time_ms: Query execution time in milliseconds
            success: Whether the query succeeded
            error_message: Error message if failed
            query_intent: Parsed query intent (stored as JSON)
            session_id: Optional session ID for grouping queries

        Returns:
            The created QueryHistory record
        """
        history = QueryHistory(
            user_id=user_id,
            session_id=session_id,
            natural_query=natural_query,
            generated_sql=generated_sql,
            result_count=result_count,
            execution_time_ms=execution_time_ms,
            success=success,
            error_message=error_message,
            query_intent=query_intent.model_dump() if query_intent else None,
        )

        db.add(history)
        await db.flush()  # Get the ID without committing

        logger.info(
            f"Saved query history: user={user_id}, query='{natural_query[:50]}...', "
            f"success={success}, results={result_count}"
        )

        return history

    async def get_user_history(
        self,
        db: AsyncSession,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        session_id: str | None = None,
        success_only: bool = False,
    ) -> QueryHistoryResponse:
        """
        Get paginated query history for a user.

        Args:
            db: Database session
            user_id: User ID to get history for
            page: Page number (1-indexed)
            page_size: Number of items per page
            session_id: Optional filter by session ID
            success_only: Only return successful queries

        Returns:
            QueryHistoryResponse with paginated results
        """
        # Build base query
        base_query = select(QueryHistory).where(QueryHistory.user_id == user_id)

        # Apply filters
        if session_id:
            base_query = base_query.where(QueryHistory.session_id == session_id)
        if success_only:
            base_query = base_query.where(QueryHistory.success.is_(True))

        # Get total count
        count_query = select(func.count()).select_from(base_query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0

        # Get paginated results (most recent first)
        offset = (page - 1) * page_size
        items_query = (
            base_query
            .order_by(QueryHistory.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )

        result = await db.execute(items_query)
        history_items = result.scalars().all()

        # Convert to response models
        items = [
            QueryHistoryItem(
                id=item.id,
                natural_query=item.natural_query,
                generated_sql=item.generated_sql,
                result_count=item.result_count,
                execution_time_ms=item.execution_time_ms,
                success=item.success,
                error_message=item.error_message,
                created_at=item.created_at.isoformat(),
            )
            for item in history_items
        ]

        has_more = (offset + len(items)) < total

        return QueryHistoryResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            has_more=has_more,
        )

    async def get_query_by_id(
        self,
        db: AsyncSession,
        query_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> QueryHistory | None:
        """
        Get a specific query by ID (must belong to user).

        Args:
            db: Database session
            query_id: Query history ID
            user_id: User ID (for authorization)

        Returns:
            QueryHistory if found and belongs to user, None otherwise
        """
        query = select(QueryHistory).where(
            QueryHistory.id == query_id,
            QueryHistory.user_id == user_id,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def delete_query(
        self,
        db: AsyncSession,
        query_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        """
        Delete a query from history (must belong to user).

        Args:
            db: Database session
            query_id: Query history ID to delete
            user_id: User ID (for authorization)

        Returns:
            True if deleted, False if not found
        """
        history = await self.get_query_by_id(db, query_id, user_id)
        if not history:
            return False

        await db.delete(history)
        await db.flush()

        logger.info(f"Deleted query history: id={query_id}, user={user_id}")
        return True

    async def clear_user_history(
        self,
        db: AsyncSession,
        user_id: uuid.UUID,
    ) -> int:
        """
        Clear all query history for a user.

        Args:
            db: Database session
            user_id: User ID

        Returns:
            Number of records deleted
        """
        from sqlalchemy import delete

        stmt = delete(QueryHistory).where(QueryHistory.user_id == user_id)
        result = await db.execute(stmt)
        await db.flush()

        count = result.rowcount
        logger.info(f"Cleared query history: user={user_id}, deleted={count}")
        return count


# Singleton instance
_query_history_service: QueryHistoryService | None = None


def get_query_history_service() -> QueryHistoryService:
    """Get the query history service singleton."""
    global _query_history_service
    if _query_history_service is None:
        _query_history_service = QueryHistoryService()
    return _query_history_service
