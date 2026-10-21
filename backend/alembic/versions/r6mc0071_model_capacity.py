"""SC40: permit a bounded model-capacity candidate, without changing controls."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_model_capacity_catalog,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import install

revision: str = "r6mc0071"
down_revision: str | Sequence[str] | None = "r6pq0070"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_model_capacity_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve queued work and retained fees; restore controls after draining."
    )
