"""SC119. Read settled reviews for the original timed publication."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.prepublication_history_upgrade import install

revision: str = "r6rh0150"
down_revision: str | Sequence[str] | None = "r6pd0149"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the registered readings and independent billing receipts."
    )
