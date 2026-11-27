"""SC81. Check the event phase in the selected input reader during reservation."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.event_reservation_catalog import admit_catalog
from game_market_intel.storage.postgresql.event_reservation_upgrade import install

revision: str = "r6er0112"
down_revision: str | Sequence[str] | None = "r6cf0111"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Restore the reservation through a verified migration.")
