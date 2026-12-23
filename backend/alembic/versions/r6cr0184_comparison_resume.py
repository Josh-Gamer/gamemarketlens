"""SC153. Bind one continuation after interrupted comparison collection."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.comparison_resume_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.comparison_resume_upgrade import install

revision: str = "r6cr0184"
down_revision: str | Sequence[str] | None = "r6or0183"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep historical comparison claims and charges intact.")
