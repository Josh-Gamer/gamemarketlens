"""SC29: observed notification batches; no cost, account or execution mutation."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    admit_notification_catalog,
)
from game_market_intel.storage.postgresql.administration_notification_upgrade import (
    install,
)

revision: str = "r6an0060"
down_revision: str | Sequence[str] | None = "r4ar0059"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_notification_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Administration notification audit requires forward repair.")
