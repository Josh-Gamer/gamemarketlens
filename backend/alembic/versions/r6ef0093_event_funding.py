"""SC62. Permit reviewed event work against original, fully held source funds."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.event_funding_catalog import (
    admit_event_funding_catalog,
)
from game_market_intel.storage.postgresql.event_funding_upgrade import install

revision: str = "r6ef0093"
down_revision: str | Sequence[str] | None = "r6oa0092"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_event_funding_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the previous event policy. Retain saved source and fee evidence."
    )
