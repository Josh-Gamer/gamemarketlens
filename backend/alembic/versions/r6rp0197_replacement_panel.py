"""SC166. Bind the closed R5 panel without replaying prior ballots."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.replacement_panel_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.replacement_panel_upgrade import install

revision: str = "r6rp0197"
down_revision: str | Sequence[str] | None = "r6ct0196"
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
        "gmi_ordered_seal",
        "gmi_ordered_decision",
        "gmi_citation_seal",
        "gmi_citation_decision",
    )
    if any(key in attributes for key in prior):
        raise RuntimeError("Unexpected earlier panel authority.")
    keys = (
        "gmi_replacement_seal",
        "gmi_replacement_decision",
        "gmi_replacement_preview",
    )
    if any(key in attributes for key in keys) and any(
        attributes.get(key) is None for key in keys
    ):
        raise RuntimeError("Incomplete replacement authority.")
    install(
        connection,
        seal=attributes.pop("gmi_replacement_seal", None),
        decision=attributes.pop("gmi_replacement_decision", None),
        preview=attributes.pop("gmi_replacement_preview", None),
    )
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the replacement panel, reservations and audit.")
