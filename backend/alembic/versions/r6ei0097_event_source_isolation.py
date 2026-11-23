"""SC66. Preserve independent event review after an unusable web response."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.event_source_isolation_catalog import (
    admit_event_source_isolation_catalog,
)
from game_market_intel.storage.postgresql.event_source_isolation_upgrade import install

revision: str = "r6ei0097"
down_revision: str | Sequence[str] | None = "r6sb0096"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_event_source_isolation_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Keep the source journals, original holds and published events.")
