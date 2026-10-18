"""SC38: semantic wording versions without changing old reports or fees."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.semantic_validation_catalog import (
    admit_semantic_validation_catalog,
)
from game_market_intel.storage.postgresql.semantic_validation_upgrade import install

revision: str = "r6sv0069"
down_revision: str | Sequence[str] | None = "r6st0068"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_semantic_validation_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Saved semantic reports and fees require forward repair.")
