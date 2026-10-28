"""SC45: persist bounded evidence refusals and clarify saved product outcomes."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.product_outcome_catalog import (
    admit_product_outcome_catalog,
)
from game_market_intel.storage.postgresql.product_outcome_upgrade import install

revision: str = "r6po0076"
down_revision: str | Sequence[str] | None = "r6af0075"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_product_outcome_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve reports, refusal receipts, fees and audit. Use compatible code "
        "and stop new admission/claims while safely finishing accepted work."
    )
