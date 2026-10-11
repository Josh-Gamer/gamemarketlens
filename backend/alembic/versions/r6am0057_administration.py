"""Protected administration and public policy; activation remains separate."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.administration_catalog import (
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import install

revision: str = "r6am0057"
down_revision: str | Sequence[str] | None = "r5si0056"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_administration_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve administration and risk history; use forward repair.")
