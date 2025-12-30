"""Create audit logging tables.

Revision ID: 0018
Revises: 0017
Create Date: 2024-12-29

Creates tables for:
- audit_logs: Main audit log entries with tamper-evident checksums
- audit_retention_policies: Per-workspace retention configuration
- audit_exports: Audit log export metadata
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers
revision = '0018'
down_revision = '0017'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create audit_logs table
    op.create_table(
        'audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=True, index=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('action', sa.String(100), nullable=False, index=True),
        sa.Column('resource_type', sa.String(50), nullable=False, index=True),
        sa.Column('resource_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('details', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.String(500), nullable=True),
        sa.Column('request_id', sa.String(100), nullable=True, index=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()'), index=True),
        sa.Column('success', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('checksum', sa.String(64), nullable=False),
        sa.Column('previous_checksum', sa.String(64), nullable=True),
        sa.Column('sequence_number', sa.BigInteger, nullable=False),
        sa.Column('retention_days', sa.Integer, nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True, index=True),
        sa.Column('data_subject_id', postgresql.UUID(as_uuid=True), nullable=True, index=True),
    )

    # Create indexes for common queries
    op.create_index(
        'ix_audit_logs_workspace_timestamp',
        'audit_logs',
        ['workspace_id', 'timestamp'],
    )
    op.create_index(
        'ix_audit_logs_workspace_action',
        'audit_logs',
        ['workspace_id', 'action'],
    )
    op.create_index(
        'ix_audit_logs_workspace_sequence',
        'audit_logs',
        ['workspace_id', 'sequence_number'],
        unique=True,
    )

    # Create audit_retention_policies table
    op.create_table(
        'audit_retention_policies',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('default_retention_days', sa.Integer, nullable=False, server_default='365'),
        sa.Column('auth_retention_days', sa.Integer, nullable=False, server_default='365'),
        sa.Column('query_retention_days', sa.Integer, nullable=False, server_default='90'),
        sa.Column('export_retention_days', sa.Integer, nullable=False, server_default='365'),
        sa.Column('soc2_compliance', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('gdpr_compliance', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('hipaa_compliance', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()'), onupdate=sa.text('NOW()')),
    )

    # Create audit_exports table
    op.create_table(
        'audit_exports',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('requested_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('format', sa.String(10), nullable=False),
        sa.Column('filters', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('row_count', sa.Integer, nullable=False, server_default='0'),
        sa.Column('file_size_bytes', sa.BigInteger, nullable=True),
        sa.Column('file_hash', sa.String(100), nullable=True),
        sa.Column('data_subject_request', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('data_subject_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table('audit_exports')
    op.drop_table('audit_retention_policies')
    op.drop_index('ix_audit_logs_workspace_sequence', table_name='audit_logs')
    op.drop_index('ix_audit_logs_workspace_action', table_name='audit_logs')
    op.drop_index('ix_audit_logs_workspace_timestamp', table_name='audit_logs')
    op.drop_table('audit_logs')
