"""SC164. Bind the closed combined panel and preserve all prior charges."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.ordered_panel_catalog import verify_upgrade
from game_market_intel.storage.postgresql.ordered_panel_upgrade import install

revision: str = "r6op0195"
down_revision: str | Sequence[str] | None = "r6cp0194"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    attributes = op.get_context().config.attributes
    prior = (
        "gmi_panel_seal",
        "gmi_panel_decision",
        "gmi_combined_seal",
        "gmi_combined_decision",
    )
    if any(key in attributes for key in prior):
        raise RuntimeError("Unexpected earlier panel authority.")
    install(
        connection,
        seal=attributes.pop("gmi_ordered_seal", None),
        decision=attributes.pop("gmi_ordered_decision", None),
    )
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep the ordered panel, original reservations and audit.")
