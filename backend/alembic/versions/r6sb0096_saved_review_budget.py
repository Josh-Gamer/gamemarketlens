"""SC65. Align the saved review with the existing shared spending limit."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.saved_review_budget_catalog import (
    admit_saved_review_budget_catalog,
)
from game_market_intel.storage.postgresql.saved_review_budget_upgrade import install

revision: str = "r6sb0096"
down_revision: str | Sequence[str] | None = "r6sr0095"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_saved_review_budget_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Close saved review admission and retain the event ledger.")
