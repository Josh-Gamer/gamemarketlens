"""SC32: frozen B product timing and caller-only source authority."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.competition_product_catalog import (
    admit_competition_product_catalog,
)
from game_market_intel.storage.postgresql.competition_product_upgrade import install

revision: str = "r6bp0063"
down_revision: str | Sequence[str] | None = "r6bc0062"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_competition_product_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Retained product budgets require forward repair.")
