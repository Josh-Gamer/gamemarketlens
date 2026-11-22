"""SC61. Replay the frozen site selection when sealing the source accounting wait."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.official_site_accounting_upgrade import (
    install,
)
from game_market_intel.storage.postgresql.site_accounting_catalog import (
    admit_site_accounting_catalog,
)

revision: str = "r6oa0092"
down_revision: str | Sequence[str] | None = "r6os0091"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_site_accounting_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the previous discovery policy. Retain saved source and fee evidence."
    )
