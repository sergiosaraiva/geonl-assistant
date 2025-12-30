"""create_sso_tables

Revision ID: 0016
Revises: 0015
Create Date: 2025-12-29 10:00:00.000000

Creates tables for SSO/SAML enterprise authentication:
- sso_configurations: SSO configuration per workspace
- saml_assertion_ids: Tracks consumed SAML assertions to prevent replay attacks
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0016'
down_revision: str | Sequence[str] | None = '0015'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create SSO tables."""

    # ==========================================================================
    # Create sso_configurations table
    # ==========================================================================
    op.create_table(
        'sso_configurations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), nullable=False),
        # Provider type: okta, azure_ad, google, custom_saml, custom_oidc
        sa.Column('provider', sa.String(50), nullable=False),
        # Protocol: saml or oidc
        sa.Column('protocol', sa.String(20), nullable=False),
        # Display name for UI
        sa.Column('display_name', sa.String(255), nullable=True),
        # Provider-specific configuration (encrypted sensitive fields)
        # For SAML: idp_entity_id, idp_sso_url, idp_slo_url, idp_cert, sp_entity_id
        # For OIDC: client_id, client_secret (encrypted), issuer_url, authorization_url, token_url, userinfo_url
        sa.Column('config', postgresql.JSONB(), nullable=False, server_default='{}'),
        # Encrypted secrets stored separately for better security
        sa.Column('encrypted_secrets', sa.Text(), nullable=True),
        # Domain restrictions (list of allowed email domains)
        sa.Column('allowed_domains', postgresql.ARRAY(sa.String(255)), nullable=True),
        # Whether SSO is required for this workspace (disables password login)
        sa.Column('sso_only', sa.Boolean(), nullable=False, server_default='false'),
        # JIT (Just-In-Time) provisioning settings
        sa.Column('jit_provisioning', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('default_role', sa.String(20), nullable=False, server_default='viewer'),
        # Status
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default='false'),
        # Metadata
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('login_count', sa.Integer(), nullable=False, server_default='0'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='CASCADE'),
    )

    # Indexes on sso_configurations
    op.create_index('idx_sso_config_workspace', 'sso_configurations', ['workspace_id'])
    op.create_index('idx_sso_config_provider', 'sso_configurations', ['provider'])
    op.create_index('idx_sso_config_active', 'sso_configurations', ['is_active'], postgresql_where=sa.text('is_active = true'))
    # Unique constraint: one active SSO config per workspace per provider
    op.create_index(
        'uq_sso_workspace_provider_active',
        'sso_configurations',
        ['workspace_id', 'provider'],
        unique=True,
        postgresql_where=sa.text('is_active = true')
    )

    # ==========================================================================
    # Create saml_assertion_ids table (for replay attack prevention)
    # ==========================================================================
    op.create_table(
        'saml_assertion_ids',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('assertion_id', sa.String(512), nullable=False),
        sa.Column('sso_config_id', postgresql.UUID(as_uuid=True), nullable=False),
        # When the assertion was received
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        # When the assertion expires (for cleanup)
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['sso_config_id'], ['sso_configurations.id'], ondelete='CASCADE'),
    )

    # Indexes for assertion ID lookups
    op.create_index('idx_saml_assertion_id', 'saml_assertion_ids', ['assertion_id'])
    op.create_index('idx_saml_assertion_config', 'saml_assertion_ids', ['sso_config_id'])
    op.create_index('idx_saml_assertion_expires', 'saml_assertion_ids', ['expires_at'])
    # Unique constraint: assertion ID must be unique per SSO config
    op.create_unique_constraint('uq_assertion_id_config', 'saml_assertion_ids', ['assertion_id', 'sso_config_id'])

    # ==========================================================================
    # Create sso_login_attempts table (for audit and rate limiting)
    # ==========================================================================
    op.create_table(
        'sso_login_attempts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('sso_config_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True),  # NULL if login failed before user lookup
        # Status: initiated, success, failed_validation, failed_user_not_found, failed_user_inactive, failed_domain_mismatch
        sa.Column('status', sa.String(50), nullable=False),
        # Error message if failed
        sa.Column('error_message', sa.Text(), nullable=True),
        # Request metadata
        sa.Column('ip_address', sa.String(45), nullable=True),  # IPv6 max length
        sa.Column('user_agent', sa.Text(), nullable=True),
        # Identity info from IdP (if available)
        sa.Column('idp_user_id', sa.String(255), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['sso_config_id'], ['sso_configurations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    )

    # Indexes for login attempts
    op.create_index('idx_sso_login_config', 'sso_login_attempts', ['sso_config_id'])
    op.create_index('idx_sso_login_user', 'sso_login_attempts', ['user_id'])
    op.create_index('idx_sso_login_created', 'sso_login_attempts', ['created_at'])
    op.create_index('idx_sso_login_ip', 'sso_login_attempts', ['ip_address'])
    op.create_index('idx_sso_login_status', 'sso_login_attempts', ['status'])

    # ==========================================================================
    # Add sso_user_id column to users table for IdP user mapping
    # ==========================================================================
    op.add_column('users', sa.Column('sso_provider', sa.String(50), nullable=True))
    op.add_column('users', sa.Column('sso_user_id', sa.String(255), nullable=True))
    op.add_column('users', sa.Column('sso_metadata', postgresql.JSONB(), nullable=True))

    # Index for SSO user lookups
    op.create_index('idx_user_sso_provider_id', 'users', ['sso_provider', 'sso_user_id'])


def downgrade() -> None:
    """Drop SSO tables."""
    # Remove SSO columns from users
    op.drop_index('idx_user_sso_provider_id', table_name='users')
    op.drop_column('users', 'sso_metadata')
    op.drop_column('users', 'sso_user_id')
    op.drop_column('users', 'sso_provider')

    # Drop SSO tables
    op.drop_table('sso_login_attempts')
    op.drop_table('saml_assertion_ids')
    op.drop_table('sso_configurations')
