"""create gmi schema

Revision ID: g16b0001
Revises: None
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16b0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the empty application schema."""

    op.execute('CREATE SCHEMA "gmi"')


def downgrade() -> None:
    """Drop the application schema only while it remains empty."""

    op.execute('DROP SCHEMA "gmi"')
