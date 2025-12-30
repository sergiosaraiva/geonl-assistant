"""
Service for managing API keys.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import APIKey, APIKeyUsage
from app.schemas.api_key import (
    AVAILABLE_SCOPES,
    CreateAPIKeyRequest,
    UpdateAPIKeyRequest,
    UsageSummary,
)


class APIKeyLimitError(Exception):
    """User has reached API key limit."""
    pass


class APIKeyNotFoundError(Exception):
    """API key not found."""
    pass


class APIKeyInvalidError(Exception):
    """API key is invalid, expired, or inactive."""
    pass


class APIKeyInvalidScopesError(Exception):
    """API key has invalid scopes."""
    pass


class APIKeyService:
    """Service for managing API keys."""

    MAX_KEYS_FREE = 0   # Free tier cannot use API
    MAX_KEYS_PRO = 5
    MAX_KEYS_TEAM = 20
    MAX_KEYS_ENTERPRISE = 100

    KEY_PREFIX = "geonl_"
    KEY_LENGTH = 32  # Characters after prefix
    PREFIX_DISPLAY_LENGTH = 12  # Characters from random part to include in prefix (was 8)

    def generate_key(self) -> tuple[str, str, str]:
        """
        Generate a new API key.

        Returns:
            tuple: (full_key, key_prefix, key_hash)
        """
        # Generate random key: geonl_<32 random chars>
        random_part = secrets.token_urlsafe(self.KEY_LENGTH)[:self.KEY_LENGTH]
        full_key = f"{self.KEY_PREFIX}{random_part}"

        # Prefix for identification (first N chars after geonl_ for collision resistance)
        key_prefix = f"{self.KEY_PREFIX}{random_part[:self.PREFIX_DISPLAY_LENGTH]}"

        # SHA-256 hash for storage
        key_hash = hashlib.sha256(full_key.encode()).hexdigest()

        return full_key, key_prefix, key_hash

    def verify_key(self, key: str, stored_hash: str) -> bool:
        """Verify an API key against its stored hash."""
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        return secrets.compare_digest(key_hash, stored_hash)

    async def create_key(
        self,
        db: AsyncSession,
        user_id: UUID,
        request: CreateAPIKeyRequest,
        user_tier: str = "pro",
    ) -> tuple[APIKey, str]:
        """
        Create a new API key.

        Returns:
            tuple: (APIKey model, full_key string)

        Raises:
            APIKeyInvalidScopesError: If any requested scopes are invalid
            APIKeyLimitError: If user has reached key limit or tier doesn't allow API access
        """
        # Validate scopes - must have at least one valid scope
        if not request.scopes:
            raise APIKeyInvalidScopesError("At least one scope is required")

        invalid_scopes = set(request.scopes) - set(AVAILABLE_SCOPES.keys())
        if invalid_scopes:
            raise APIKeyInvalidScopesError(f"Invalid scopes: {invalid_scopes}")

        # Check tier allows API access
        max_keys = self._get_max_keys(user_tier)
        if max_keys == 0:
            raise APIKeyLimitError("API access requires Pro tier or higher")

        # Use advisory lock to prevent TOCTOU race condition
        # This ensures only one key creation happens at a time per user
        # The lock is automatically released when the transaction commits/rollbacks
        lock_key = hash(str(user_id)) % (2**31 - 1)  # PostgreSQL advisory locks use int4
        await db.execute(text(f"SELECT pg_advisory_xact_lock({lock_key})"))

        # Check key limit - now safe under advisory lock
        # Only count ACTIVE keys toward the limit
        current_count = await self._get_active_key_count(db, user_id)
        if current_count >= max_keys:
            raise APIKeyLimitError(f"Maximum {max_keys} API keys allowed")

        # Generate key
        full_key, key_prefix, key_hash = self.generate_key()

        # Calculate expiration
        expires_at = None
        if request.expires_in_days:
            expires_at = datetime.now(UTC) + timedelta(days=request.expires_in_days)

        # Create model
        api_key = APIKey(
            user_id=user_id,
            name=request.name,
            key_prefix=key_prefix,
            key_hash=key_hash,
            scopes=request.scopes,
            expires_at=expires_at,
        )

        db.add(api_key)
        await db.flush()

        return api_key, full_key

    async def get_key_by_token(
        self,
        db: AsyncSession,
        token: str,
    ) -> APIKey | None:
        """
        Get an API key by its token value.
        Validates the key and checks if it's active/not expired.
        """
        if not token.startswith(self.KEY_PREFIX):
            return None

        # Extract prefix for lookup (use PREFIX_DISPLAY_LENGTH for new keys)
        key_prefix = f"{self.KEY_PREFIX}{token[len(self.KEY_PREFIX):len(self.KEY_PREFIX)+self.PREFIX_DISPLAY_LENGTH]}"

        # Find potential matches by prefix, filtering inactive and expired at DB level
        now = datetime.now(UTC)
        stmt = select(APIKey).where(
            APIKey.key_prefix == key_prefix,
            APIKey.is_active == True,  # noqa: E712
            # Filter expired keys at database level for efficiency
            # Include keys with NULL expires_at (never expire) OR not yet expired
            (APIKey.expires_at.is_(None)) | (APIKey.expires_at > now),
        )
        result = await db.execute(stmt)
        candidates = result.scalars().all()

        # Verify hash for each candidate
        for candidate in candidates:
            if self.verify_key(token, candidate.key_hash):
                return candidate

        return None

    async def list_keys(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> list[APIKey]:
        """List all API keys for a user."""
        stmt = (
            select(APIKey)
            .where(APIKey.user_id == user_id)
            .order_by(APIKey.created_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_key(
        self,
        db: AsyncSession,
        key_id: UUID,
        user_id: UUID,
    ) -> APIKey:
        """Get a specific API key by ID."""
        stmt = select(APIKey).where(
            APIKey.id == key_id,
            APIKey.user_id == user_id,
        )
        result = await db.execute(stmt)
        key = result.scalar_one_or_none()

        if not key:
            raise APIKeyNotFoundError("API key not found")

        return key

    async def update_key(
        self,
        db: AsyncSession,
        key_id: UUID,
        user_id: UUID,
        request: UpdateAPIKeyRequest,
    ) -> APIKey:
        """Update an API key."""
        key = await self.get_key(db, key_id, user_id)

        if request.name is not None:
            key.name = request.name
        if request.is_active is not None:
            key.is_active = request.is_active

        await db.flush()
        return key

    async def delete_key(
        self,
        db: AsyncSession,
        key_id: UUID,
        user_id: UUID,
    ) -> None:
        """Delete an API key."""
        key = await self.get_key(db, key_id, user_id)
        await db.delete(key)
        await db.flush()

    async def record_usage(
        self,
        db: AsyncSession,
        api_key_id: UUID,
        endpoint: str,
        tokens_used: int = 0,
        is_error: bool = False,
    ) -> None:
        """Record API usage for a key using upsert to avoid race conditions."""
        today = datetime.now(UTC).date()

        # Use PostgreSQL upsert (INSERT ... ON CONFLICT DO UPDATE)
        # This is atomic and avoids race conditions between concurrent requests
        stmt = insert(APIKeyUsage).values(
            api_key_id=api_key_id,
            date=today,
            endpoint=endpoint,
            request_count=1,
            total_tokens_used=tokens_used,
            error_count=1 if is_error else 0,
        )

        # On conflict with unique constraint, increment counters
        stmt = stmt.on_conflict_do_update(
            constraint="uq_usage_key_date_endpoint",
            set_={
                "request_count": APIKeyUsage.request_count + 1,
                "total_tokens_used": APIKeyUsage.total_tokens_used + tokens_used,
                "error_count": APIKeyUsage.error_count + (1 if is_error else 0),
            },
        )
        await db.execute(stmt)

        # Update last_used_at on the key
        await db.execute(
            update(APIKey)
            .where(APIKey.id == api_key_id)
            .values(last_used_at=datetime.now(UTC))
        )

    async def get_usage(
        self,
        db: AsyncSession,
        api_key_id: UUID,
        user_id: UUID,
        days: int = 30,
    ) -> UsageSummary:
        """Get usage statistics for an API key."""
        # Verify ownership
        await self.get_key(db, api_key_id, user_id)

        start_date = datetime.now(UTC).date() - timedelta(days=days)

        stmt = select(APIKeyUsage).where(
            APIKeyUsage.api_key_id == api_key_id,
            APIKeyUsage.date >= start_date,
        )
        result = await db.execute(stmt)
        records = result.scalars().all()

        # Aggregate
        total_requests = sum(r.request_count for r in records)
        total_errors = sum(r.error_count for r in records)
        total_tokens = sum(r.total_tokens_used for r in records)

        # By endpoint
        by_endpoint: dict[str, int] = {}
        for r in records:
            by_endpoint[r.endpoint] = by_endpoint.get(r.endpoint, 0) + r.request_count

        # By day
        by_day: dict[str, int] = {}
        for r in records:
            day_str = r.date.isoformat()
            by_day[day_str] = by_day.get(day_str, 0) + r.request_count

        requests_by_day = [
            {"date": d, "count": c}
            for d, c in sorted(by_day.items())
        ]

        return UsageSummary(
            total_requests=total_requests,
            total_errors=total_errors,
            total_tokens=total_tokens,
            requests_by_endpoint=by_endpoint,
            requests_by_day=requests_by_day,
        )

    async def get_all_usage(
        self,
        db: AsyncSession,
        user_id: UUID,
        days: int = 30,
    ) -> UsageSummary:
        """Get aggregated usage for all of a user's API keys."""
        keys = await self.list_keys(db, user_id)
        key_ids = [k.id for k in keys]

        if not key_ids:
            return UsageSummary(
                total_requests=0,
                total_errors=0,
                total_tokens=0,
                requests_by_endpoint={},
                requests_by_day=[],
            )

        start_date = datetime.now(UTC).date() - timedelta(days=days)

        stmt = select(APIKeyUsage).where(
            APIKeyUsage.api_key_id.in_(key_ids),
            APIKeyUsage.date >= start_date,
        )
        result = await db.execute(stmt)
        records = result.scalars().all()

        # Aggregate (same as above)
        total_requests = sum(r.request_count for r in records)
        total_errors = sum(r.error_count for r in records)
        total_tokens = sum(r.total_tokens_used for r in records)

        by_endpoint: dict[str, int] = {}
        for r in records:
            by_endpoint[r.endpoint] = by_endpoint.get(r.endpoint, 0) + r.request_count

        by_day: dict[str, int] = {}
        for r in records:
            day_str = r.date.isoformat()
            by_day[day_str] = by_day.get(day_str, 0) + r.request_count

        requests_by_day = [
            {"date": d, "count": c}
            for d, c in sorted(by_day.items())
        ]

        return UsageSummary(
            total_requests=total_requests,
            total_errors=total_errors,
            total_tokens=total_tokens,
            requests_by_endpoint=by_endpoint,
            requests_by_day=requests_by_day,
        )

    def _get_max_keys(self, tier: str) -> int:
        """Get max API keys for tier."""
        return {
            "free": self.MAX_KEYS_FREE,
            "pro": self.MAX_KEYS_PRO,
            "team": self.MAX_KEYS_TEAM,
            "enterprise": self.MAX_KEYS_ENTERPRISE,
        }.get(tier, self.MAX_KEYS_FREE)

    async def _get_key_count(self, db: AsyncSession, user_id: UUID) -> int:
        """Get count of ALL user's API keys (active and inactive)."""
        stmt = select(func.count()).where(APIKey.user_id == user_id).select_from(APIKey)
        return await db.scalar(stmt) or 0

    async def _get_active_key_count(self, db: AsyncSession, user_id: UUID) -> int:
        """Get count of user's ACTIVE API keys only (for limit enforcement)."""
        stmt = select(func.count()).where(
            APIKey.user_id == user_id,
            APIKey.is_active == True,  # noqa: E712
        ).select_from(APIKey)
        return await db.scalar(stmt) or 0


# Singleton
_api_key_service: APIKeyService | None = None


def get_api_key_service() -> APIKeyService:
    """Get API key service singleton."""
    global _api_key_service
    if _api_key_service is None:
        _api_key_service = APIKeyService()
    return _api_key_service
