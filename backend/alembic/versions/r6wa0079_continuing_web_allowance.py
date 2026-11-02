"""SC48: continuing PAYGO allowance without renewing historical finite grants."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
    admit_continuing_web_catalog,
)
from game_market_intel.storage.postgresql.continuing_web_allowance_upgrade import (
    install,
)

revision: str = "r6wa0079"
down_revision: str | Sequence[str] | None = "r6ew0078"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_continuing_web_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve finite grants, continuing revisions, usage and money audit; "
        "disable new source use through the compatible application."
    )
