"""
SSO State Storage Service.

Provides database-backed storage for SSO authentication state,
replacing the in-memory storage for production reliability.
"""
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sso import SSOAuthState

logger = logging.getLogger(__name__)

# Default state TTL (10 minutes)
DEFAULT_STATE_TTL_MINUTES = 10


class SSOStateService:
    """
    Service for managing SSO authentication state in the database.

    This replaces in-memory state storage for:
    - Multi-instance deployments
    - Server restart resilience
    - State expiration enforcement
    """

    async def store_state(
        self,
        db: AsyncSession,
        state_key: str,
        sso_config_id: UUID,
        state_data: dict[str, Any],
        ttl_minutes: int = DEFAULT_STATE_TTL_MINUTES,
    ) -> SSOAuthState:
        """
        Store SSO state in the database.

        Args:
            db: Database session
            state_key: The state/request_id token
            sso_config_id: Associated SSO configuration ID
            state_data: State data to store (nonce, code_verifier, etc.)
            ttl_minutes: Time-to-live in minutes

        Returns:
            Created SSOAuthState record
        """
        expires_at = datetime.now(UTC) + timedelta(minutes=ttl_minutes)

        auth_state = SSOAuthState(
            state_key=state_key,
            sso_config_id=sso_config_id,
            state_data=state_data,
            expires_at=expires_at,
        )

        db.add(auth_state)
        await db.flush()

        logger.debug(
            "Stored SSO auth state",
            extra={
                "state_key": state_key[:16] + "...",
                "sso_config_id": str(sso_config_id),
                "expires_at": expires_at.isoformat(),
            },
        )

        return auth_state

    async def get_and_delete_state(
        self,
        db: AsyncSession,
        state_key: str,
    ) -> dict[str, Any] | None:
        """
        Get and delete SSO state (one-time use).

        Args:
            db: Database session
            state_key: The state/request_id token

        Returns:
            State data if found and not expired, None otherwise
        """
        # Find the state record
        result = await db.execute(
            select(SSOAuthState).where(SSOAuthState.state_key == state_key)
        )
        auth_state = result.scalar_one_or_none()

        if not auth_state:
            logger.warning(
                "SSO state not found",
                extra={"state_key": state_key[:16] + "..."},
            )
            return None

        # Check if expired
        if auth_state.expires_at < datetime.now(UTC):
            logger.warning(
                "SSO state expired",
                extra={
                    "state_key": state_key[:16] + "...",
                    "expired_at": auth_state.expires_at.isoformat(),
                },
            )
            # Delete expired state
            await db.delete(auth_state)
            await db.flush()
            return None

        # Get data and delete (one-time use)
        state_data = auth_state.state_data

        await db.delete(auth_state)
        await db.flush()

        logger.debug(
            "Retrieved and deleted SSO auth state",
            extra={"state_key": state_key[:16] + "..."},
        )

        return state_data

    async def cleanup_expired_states(self, db: AsyncSession) -> int:
        """
        Delete all expired SSO states.

        Should be called periodically (e.g., every hour) to clean up
        expired states that were never retrieved.

        Args:
            db: Database session

        Returns:
            Number of expired states deleted
        """
        result = await db.execute(
            delete(SSOAuthState).where(
                SSOAuthState.expires_at < datetime.now(UTC)
            )
        )
        await db.flush()

        deleted_count = result.rowcount
        if deleted_count > 0:
            logger.info(
                "Cleaned up expired SSO states",
                extra={"deleted_count": deleted_count},
            )

        return deleted_count


# Singleton instance
_sso_state_service: SSOStateService | None = None


def get_sso_state_service() -> SSOStateService:
    """Get or create SSO state service singleton."""
    global _sso_state_service
    if _sso_state_service is None:
        _sso_state_service = SSOStateService()
    return _sso_state_service
