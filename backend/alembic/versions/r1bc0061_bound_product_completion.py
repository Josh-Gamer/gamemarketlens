"""SC30: bound invocation/settlement survives password-check cache expiry."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.daily_product_completion_catalog import (
    admit_completion_catalog,
)
from game_market_intel.storage.postgresql.daily_product_completion_upgrade import (
    install,
)

revision: str = "r1bc0061"
down_revision: str | Sequence[str] | None = "r6an0060"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_completion_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Bound completion audit requires forward repair.")
