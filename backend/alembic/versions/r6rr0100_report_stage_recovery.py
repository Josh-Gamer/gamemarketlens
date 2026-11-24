"""SC69. Recover the original report and its selected language within its deadline."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.interrupted_language_components import (
    install_components,
)
from game_market_intel.storage.postgresql.report_stage_recovery_catalog import (
    admit_catalog,
)

revision: str = "r6rr0100"
down_revision: str | Sequence[str] | None = "r6hs0099"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install_components(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve report inputs, active reservations and audit.")
