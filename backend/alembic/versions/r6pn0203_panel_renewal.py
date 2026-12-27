"""SC172. Isolate SC171 and preserve the five original liabilities."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.panel_renewal_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.panel_renewal_upgrade import install

revision: str = "r6pn0203"
down_revision: str | Sequence[str] | None = "r6pb0202"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    config = op.get_context().config
    if config is None:
        raise RuntimeError("Missing panel migration configuration.")
    attributes = config.attributes
    prior = (
        "gmi_panel_seal",
        "gmi_panel_decision",
        "gmi_combined_seal",
        "gmi_combined_decision",
        "gmi_ordered_seal",
        "gmi_ordered_decision",
        "gmi_citation_seal",
        "gmi_citation_decision",
        "gmi_replacement_seal",
        "gmi_replacement_decision",
        "gmi_replacement_preview",
        "gmi_choice_seal",
        "gmi_choice_decision",
        "gmi_choice_preview",
        "gmi_execution_seal",
        "gmi_execution_decision",
        "gmi_execution_preview",
        "gmi_panel_recovery_seal",
        "gmi_panel_recovery_decision",
        "gmi_panel_recovery_preview",
        "gmi_panel_inline_seal",
        "gmi_panel_inline_decision",
        "gmi_panel_inline_preview",
        "gmi_panel_blocks_seal",
        "gmi_panel_blocks_decision",
        "gmi_panel_blocks_preview",
    )
    if any(key in attributes for key in prior):
        raise RuntimeError("Unexpected earlier panel authority.")
    keys = (
        "gmi_panel_renewal_seal",
        "gmi_panel_renewal_decision",
        "gmi_panel_renewal_preview",
    )
    if any(key in attributes for key in keys) and any(
        attributes.get(key) is None for key in keys
    ):
        raise RuntimeError("Incomplete renewal authority.")
    install(
        connection,
        seal=attributes.pop("gmi_panel_renewal_seal", None),
        decision=attributes.pop("gmi_panel_renewal_decision", None),
        preview=attributes.pop("gmi_panel_renewal_preview", None),
    )
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the panel executions, reservations and audit.")
