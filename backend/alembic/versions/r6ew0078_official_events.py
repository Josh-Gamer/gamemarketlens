"""SC47: official-web custody and mixed-event publication with exact admission."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.event_product_catalog import (
    admit_event_catalog,
)
from game_market_intel.storage.postgresql.event_product_upgrade import install

revision: str = "r6ew0078"
down_revision: str | Sequence[str] | None = "r6gc0077"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_event_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve saved events, source custody, fees and audit; "
        "disable new official-web plans using the compatible application."
    )
