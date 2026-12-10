"""add password_hash and unique email for simple auth

Revision ID: 0002_simple_auth
Revises: 0001_initial
Create Date: 2026-12-09
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_simple_auth"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ALTER COLUMN clerk_user_id DROP NOT NULL")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash TEXT")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_email_unique_idx ON users (email)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS users_email_unique_idx")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS password_hash")
