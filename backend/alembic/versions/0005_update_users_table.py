"""Update users table to match model.

Revision ID: 0005
Revises: 0004
Create Date: 2024-12-24

Changes:
- Rename 'name' column to 'username'
- Add 'is_active' and 'is_superuser' columns
- Drop 'provider' column
- Make hashed_password NOT NULL
- Add index on username
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Rename 'name' to 'username'
    op.alter_column('users', 'name', new_column_name='username')

    # Make username NOT NULL (set default for existing rows)
    op.execute("UPDATE users SET username = SPLIT_PART(email, '@', 1) WHERE username IS NULL")
    op.alter_column('users', 'username', nullable=False)

    # Add unique constraint and index on username
    op.create_index('idx_users_username', 'users', ['username'], unique=True)

    # Add is_active column with default True
    op.add_column('users', sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'))

    # Add is_superuser column with default False
    op.add_column('users', sa.Column('is_superuser', sa.Boolean(), nullable=False, server_default='false'))

    # Make hashed_password NOT NULL (set default for existing rows)
    op.execute("UPDATE users SET hashed_password = 'NEEDS_RESET' WHERE hashed_password IS NULL")
    op.alter_column('users', 'hashed_password', nullable=False)

    # Drop provider column (not used in model)
    op.drop_column('users', 'provider')

    # Update timestamp columns to include timezone
    op.alter_column('users', 'created_at', type_=sa.DateTime(timezone=True))
    op.alter_column('users', 'updated_at', type_=sa.DateTime(timezone=True))


def downgrade() -> None:
    # Revert timestamp columns
    op.alter_column('users', 'created_at', type_=sa.DateTime(timezone=False))
    op.alter_column('users', 'updated_at', type_=sa.DateTime(timezone=False))

    # Add provider column back
    op.add_column('users', sa.Column('provider', sa.String(50), server_default='credentials'))

    # Make hashed_password nullable
    op.alter_column('users', 'hashed_password', nullable=True)

    # Drop is_superuser and is_active
    op.drop_column('users', 'is_superuser')
    op.drop_column('users', 'is_active')

    # Drop username index
    op.drop_index('idx_users_username', 'users')

    # Make username nullable
    op.alter_column('users', 'username', nullable=True)

    # Rename back to 'name'
    op.alter_column('users', 'username', new_column_name='name')
