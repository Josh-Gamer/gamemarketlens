"""Bind the three source-attribution language finals to their closed report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.attribution_finals_upgrade import install

revision: str = "r6ar0138"
down_revision: str | Sequence[str] | None = "r6fe0137"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve settled fees, language decisions and reading claims.")
