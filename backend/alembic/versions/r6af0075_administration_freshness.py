"""SC44: independently observed expiry for existing sensitive management actions."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    admit_freshness_catalog,
)
from game_market_intel.storage.postgresql.administration_freshness_upgrade import (
    install,
)

revision: str = "r6af0075"
down_revision: str | Sequence[str] | None = "r6np0074"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_freshness_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve evidence, sessions, fees and audit; use the compatible "
        "application and disable sensitive management actions if required."
    )
