"""SC162. Preserve historical exposure and admit a separate review only."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.independent_panel_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.independent_panel_upgrade import install

revision: str = "r6ip0193"
down_revision: str | Sequence[str] | None = "r6fs0192"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    attributes = op.get_context().config.attributes
    install(
        connection,
        seal=attributes.pop("gmi_panel_seal", None),
        decision=attributes.pop("gmi_panel_decision", None),
    )
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the historical hold, panel receipts and audit.")
