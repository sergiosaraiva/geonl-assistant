"""
SSO Configuration Service.

Manages SSO configurations for workspaces, including CRUD operations
and secret encryption/decryption.
"""
import base64
import json
import logging
import os
import secrets
from functools import lru_cache
from typing import Any
from uuid import UUID

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.sso import SAMLAssertionID, SSOConfiguration, SSOLoginAttempt, SSOLoginStatus, SSOProtocol
from app.schemas.sso import (
    OIDCConfigCreate,
    OIDCConfigUpdate,
    SAMLConfigCreate,
    SAMLConfigUpdate,
    SSOConfigResponse,
    SSOProvider,
    WorkspaceRole,
)

logger = logging.getLogger(__name__)


class SSOConfigService:
    """
    Service for managing SSO configurations.

    Handles:
    - CRUD operations for SSO configurations
    - Secret encryption/decryption
    - Configuration validation
    - Assertion ID tracking (SAML replay prevention)
    - Login attempt logging
    """

    def __init__(self):
        """Initialize service with encryption key."""
        self._fernet = self._create_fernet()

    def _create_fernet(self) -> Fernet:
        """Create Fernet instance for secret encryption."""
        # Get salt - use configured value or derive from secret_key
        if settings.sso_encryption_salt:
            # Use explicitly configured salt
            salt = settings.sso_encryption_salt.encode()
        else:
            # Derive salt from secret_key for per-installation uniqueness
            # This ensures each installation has a unique salt without extra config
            import hashlib
            salt = hashlib.sha256(
                f"geonl_sso_{settings.secret_key}".encode()
            ).digest()[:16]

        # Derive encryption key from secret_key using PBKDF2
        # This ensures consistent key derivation across restarts
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(settings.secret_key.encode()))
        return Fernet(key)

    def encrypt_secrets(self, secrets_dict: dict[str, Any]) -> str:
        """Encrypt sensitive configuration values."""
        json_str = json.dumps(secrets_dict)
        encrypted = self._fernet.encrypt(json_str.encode())
        return encrypted.decode()

    def decrypt_secrets(self, encrypted_str: str) -> dict[str, Any]:
        """Decrypt sensitive configuration values."""
        try:
            decrypted = self._fernet.decrypt(encrypted_str.encode())
            return json.loads(decrypted.decode())
        except Exception as e:
            logger.error(f"Failed to decrypt secrets: {e}")
            return {}

    # =========================================================================
    # SAML Configuration
    # =========================================================================

    async def create_saml_config(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        config: SAMLConfigCreate,
    ) -> SSOConfiguration:
        """
        Create a new SAML SSO configuration.

        Args:
            db: Database session
            workspace_id: Workspace ID
            user_id: ID of user creating the config
            config: SAML configuration data

        Returns:
            Created SSO configuration

        Raises:
            ValueError: If configuration is invalid
        """
        # Build non-sensitive config
        saml_config = {
            "idp_entity_id": config.idp_entity_id,
            "idp_sso_url": config.idp_sso_url,
            "idp_slo_url": config.idp_slo_url,
            "name_id_format": config.name_id_format,
        }

        # Encrypt sensitive data (certificate)
        encrypted_secrets = self.encrypt_secrets({
            "idp_certificate": config.idp_certificate,
        })

        sso_config = SSOConfiguration(
            workspace_id=workspace_id,
            provider=config.provider.value,
            protocol=SSOProtocol.SAML.value,
            display_name=config.display_name,
            config=saml_config,
            encrypted_secrets=encrypted_secrets,
            allowed_domains=config.allowed_domains,
            sso_only=config.sso_only,
            jit_provisioning=config.jit_provisioning,
            default_role=config.default_role.value,
            created_by=user_id,
        )

        db.add(sso_config)
        await db.flush()
        await db.refresh(sso_config)

        logger.info(f"Created SAML SSO config for workspace {workspace_id}, provider {config.provider}")
        return sso_config

    async def update_saml_config(
        self,
        db: AsyncSession,
        config_id: UUID,
        update: SAMLConfigUpdate,
    ) -> SSOConfiguration | None:
        """Update an existing SAML SSO configuration."""
        result = await db.execute(
            select(SSOConfiguration).where(SSOConfiguration.id == config_id)
        )
        sso_config = result.scalar_one_or_none()

        if not sso_config:
            return None

        # Update non-sensitive config
        if update.idp_entity_id is not None:
            sso_config.config["idp_entity_id"] = update.idp_entity_id
        if update.idp_sso_url is not None:
            sso_config.config["idp_sso_url"] = update.idp_sso_url
        if update.idp_slo_url is not None:
            sso_config.config["idp_slo_url"] = update.idp_slo_url
        if update.name_id_format is not None:
            sso_config.config["name_id_format"] = update.name_id_format

        # Update encrypted secrets if certificate changed
        if update.idp_certificate is not None:
            existing_secrets = {}
            if sso_config.encrypted_secrets:
                existing_secrets = self.decrypt_secrets(sso_config.encrypted_secrets)
            existing_secrets["idp_certificate"] = update.idp_certificate
            sso_config.encrypted_secrets = self.encrypt_secrets(existing_secrets)

        # Update other fields
        if update.display_name is not None:
            sso_config.display_name = update.display_name
        if update.allowed_domains is not None:
            sso_config.allowed_domains = update.allowed_domains
        if update.sso_only is not None:
            sso_config.sso_only = update.sso_only
        if update.jit_provisioning is not None:
            sso_config.jit_provisioning = update.jit_provisioning
        if update.default_role is not None:
            sso_config.default_role = update.default_role.value
        if update.is_active is not None:
            sso_config.is_active = update.is_active

        await db.flush()
        await db.refresh(sso_config)

        logger.info(f"Updated SAML SSO config {config_id}")
        return sso_config

    # =========================================================================
    # OIDC Configuration
    # =========================================================================

    async def create_oidc_config(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        config: OIDCConfigCreate,
    ) -> SSOConfiguration:
        """
        Create a new OIDC SSO configuration.

        Args:
            db: Database session
            workspace_id: Workspace ID
            user_id: ID of user creating the config
            config: OIDC configuration data

        Returns:
            Created SSO configuration
        """
        # Build non-sensitive config
        oidc_config = {
            "client_id": config.client_id,
            "issuer_url": config.issuer_url,
            "authorization_url": config.authorization_url,
            "token_url": config.token_url,
            "userinfo_url": config.userinfo_url,
            "jwks_url": config.jwks_url,
            "scopes": config.scopes,
        }

        # Encrypt sensitive data (client_secret)
        encrypted_secrets = self.encrypt_secrets({
            "client_secret": config.client_secret,
        })

        sso_config = SSOConfiguration(
            workspace_id=workspace_id,
            provider=config.provider.value,
            protocol=SSOProtocol.OIDC.value,
            display_name=config.display_name,
            config=oidc_config,
            encrypted_secrets=encrypted_secrets,
            allowed_domains=config.allowed_domains,
            sso_only=config.sso_only,
            jit_provisioning=config.jit_provisioning,
            default_role=config.default_role.value,
            created_by=user_id,
        )

        db.add(sso_config)
        await db.flush()
        await db.refresh(sso_config)

        logger.info(f"Created OIDC SSO config for workspace {workspace_id}, provider {config.provider}")
        return sso_config

    async def update_oidc_config(
        self,
        db: AsyncSession,
        config_id: UUID,
        update: OIDCConfigUpdate,
    ) -> SSOConfiguration | None:
        """Update an existing OIDC SSO configuration."""
        result = await db.execute(
            select(SSOConfiguration).where(SSOConfiguration.id == config_id)
        )
        sso_config = result.scalar_one_or_none()

        if not sso_config:
            return None

        # Update non-sensitive config
        if update.client_id is not None:
            sso_config.config["client_id"] = update.client_id
        if update.issuer_url is not None:
            sso_config.config["issuer_url"] = update.issuer_url
        if update.authorization_url is not None:
            sso_config.config["authorization_url"] = update.authorization_url
        if update.token_url is not None:
            sso_config.config["token_url"] = update.token_url
        if update.userinfo_url is not None:
            sso_config.config["userinfo_url"] = update.userinfo_url
        if update.jwks_url is not None:
            sso_config.config["jwks_url"] = update.jwks_url
        if update.scopes is not None:
            sso_config.config["scopes"] = update.scopes

        # Update encrypted secrets if client_secret changed
        if update.client_secret is not None:
            existing_secrets = {}
            if sso_config.encrypted_secrets:
                existing_secrets = self.decrypt_secrets(sso_config.encrypted_secrets)
            existing_secrets["client_secret"] = update.client_secret
            sso_config.encrypted_secrets = self.encrypt_secrets(existing_secrets)

        # Update other fields
        if update.display_name is not None:
            sso_config.display_name = update.display_name
        if update.allowed_domains is not None:
            sso_config.allowed_domains = update.allowed_domains
        if update.sso_only is not None:
            sso_config.sso_only = update.sso_only
        if update.jit_provisioning is not None:
            sso_config.jit_provisioning = update.jit_provisioning
        if update.default_role is not None:
            sso_config.default_role = update.default_role.value
        if update.is_active is not None:
            sso_config.is_active = update.is_active

        await db.flush()
        await db.refresh(sso_config)

        logger.info(f"Updated OIDC SSO config {config_id}")
        return sso_config

    # =========================================================================
    # Generic Operations
    # =========================================================================

    async def get_config(
        self,
        db: AsyncSession,
        config_id: UUID,
    ) -> SSOConfiguration | None:
        """Get an SSO configuration by ID."""
        result = await db.execute(
            select(SSOConfiguration).where(SSOConfiguration.id == config_id)
        )
        return result.scalar_one_or_none()

    async def get_workspace_configs(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        active_only: bool = True,
    ) -> list[SSOConfiguration]:
        """Get all SSO configurations for a workspace."""
        query = select(SSOConfiguration).where(
            SSOConfiguration.workspace_id == workspace_id
        )
        if active_only:
            query = query.where(SSOConfiguration.is_active == True)

        result = await db.execute(query.order_by(SSOConfiguration.created_at.desc()))
        return list(result.scalars().all())

    async def get_active_config_by_provider(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        provider: str,
    ) -> SSOConfiguration | None:
        """Get active SSO configuration for a workspace and provider."""
        result = await db.execute(
            select(SSOConfiguration).where(
                and_(
                    SSOConfiguration.workspace_id == workspace_id,
                    SSOConfiguration.provider == provider,
                    SSOConfiguration.is_active == True,
                )
            )
        )
        return result.scalar_one_or_none()

    async def delete_config(
        self,
        db: AsyncSession,
        config_id: UUID,
    ) -> bool:
        """Delete an SSO configuration."""
        result = await db.execute(
            select(SSOConfiguration).where(SSOConfiguration.id == config_id)
        )
        sso_config = result.scalar_one_or_none()

        if not sso_config:
            return False

        await db.delete(sso_config)
        await db.flush()

        logger.info(f"Deleted SSO config {config_id}")
        return True

    async def verify_config(
        self,
        db: AsyncSession,
        config_id: UUID,
    ) -> bool:
        """Mark an SSO configuration as verified after successful test login."""
        result = await db.execute(
            select(SSOConfiguration).where(SSOConfiguration.id == config_id)
        )
        sso_config = result.scalar_one_or_none()

        if not sso_config:
            return False

        sso_config.is_verified = True
        await db.flush()

        logger.info(f"Verified SSO config {config_id}")
        return True

    def get_decrypted_config(self, sso_config: SSOConfiguration) -> dict[str, Any]:
        """Get full configuration including decrypted secrets."""
        config = dict(sso_config.config)
        if sso_config.encrypted_secrets:
            secrets = self.decrypt_secrets(sso_config.encrypted_secrets)
            config.update(secrets)
        return config

    # =========================================================================
    # SAML Assertion Tracking (Replay Prevention)
    # =========================================================================

    async def is_assertion_consumed(
        self,
        db: AsyncSession,
        sso_config_id: UUID,
        assertion_id: str,
    ) -> bool:
        """Check if a SAML assertion ID has already been consumed."""
        result = await db.execute(
            select(SAMLAssertionID).where(
                and_(
                    SAMLAssertionID.sso_config_id == sso_config_id,
                    SAMLAssertionID.assertion_id == assertion_id,
                )
            )
        )
        return result.scalar_one_or_none() is not None

    async def record_assertion(
        self,
        db: AsyncSession,
        sso_config_id: UUID,
        assertion_id: str,
        expires_at,
    ) -> SAMLAssertionID:
        """Record a consumed SAML assertion ID."""
        from datetime import UTC, datetime

        assertion = SAMLAssertionID(
            assertion_id=assertion_id,
            sso_config_id=sso_config_id,
            received_at=datetime.now(UTC),
            expires_at=expires_at,
        )
        db.add(assertion)
        await db.flush()
        return assertion

    async def cleanup_expired_assertions(
        self,
        db: AsyncSession,
    ) -> int:
        """Remove expired assertion IDs."""
        from datetime import UTC, datetime
        from sqlalchemy import delete

        result = await db.execute(
            delete(SAMLAssertionID).where(
                SAMLAssertionID.expires_at < datetime.now(UTC)
            )
        )
        await db.flush()
        return result.rowcount

    # =========================================================================
    # Login Attempt Logging
    # =========================================================================

    async def log_login_attempt(
        self,
        db: AsyncSession,
        sso_config_id: UUID,
        status: SSOLoginStatus,
        user_id: UUID | None = None,
        error_message: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        idp_user_id: str | None = None,
        email: str | None = None,
    ) -> SSOLoginAttempt:
        """Log an SSO login attempt."""
        from datetime import UTC, datetime

        attempt = SSOLoginAttempt(
            sso_config_id=sso_config_id,
            user_id=user_id,
            status=status.value,
            error_message=error_message,
            ip_address=ip_address,
            user_agent=user_agent,
            idp_user_id=idp_user_id,
            email=email,
            created_at=datetime.now(UTC),
        )
        db.add(attempt)
        await db.flush()

        # Update login count on success
        if status == SSOLoginStatus.SUCCESS:
            result = await db.execute(
                select(SSOConfiguration).where(SSOConfiguration.id == sso_config_id)
            )
            sso_config = result.scalar_one_or_none()
            if sso_config:
                sso_config.login_count += 1
                sso_config.last_login_at = datetime.now(UTC)
                await db.flush()

        return attempt

    async def get_login_attempts(
        self,
        db: AsyncSession,
        sso_config_id: UUID,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[SSOLoginAttempt], int]:
        """Get paginated login attempts for an SSO configuration."""
        from sqlalchemy import func

        # Get total count
        count_result = await db.execute(
            select(func.count()).select_from(SSOLoginAttempt).where(
                SSOLoginAttempt.sso_config_id == sso_config_id
            )
        )
        total = count_result.scalar() or 0

        # Get paginated results
        offset = (page - 1) * page_size
        result = await db.execute(
            select(SSOLoginAttempt)
            .where(SSOLoginAttempt.sso_config_id == sso_config_id)
            .order_by(SSOLoginAttempt.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        attempts = list(result.scalars().all())

        return attempts, total


# Singleton accessor
@lru_cache(maxsize=1)
def get_sso_config_service() -> SSOConfigService:
    """Get or create the SSO config service singleton."""
    return SSOConfigService()
