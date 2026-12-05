"""Bind three independent Factorio synthesis finals and their saved library editions."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.factorio_synthesis_upgrade import install

revision: str = "r6fs0142"
down_revision: str | Sequence[str] | None = "r6vp0141"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the original report, paid receipts and delivery records."
    )
