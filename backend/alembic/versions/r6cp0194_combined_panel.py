"""SC163. Retain both earlier attempts and admit one bound combined panel."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.combined_panel_catalog import verify_upgrade
from game_market_intel.storage.postgresql.combined_panel_upgrade import install

revision: str = "r6cp0194"
down_revision: str | Sequence[str] | None = "r6ip0193"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    attributes = op.get_context().config.attributes
    install(
        connection,
        seal=attributes.pop("gmi_combined_seal", None),
        decision=attributes.pop("gmi_combined_decision", None),
    )
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep earlier charges, risk and the combined panel audit.")
