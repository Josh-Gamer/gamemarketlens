"""SC155. One sealed comparison and a verified unconfirmed registration."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.dispatch_recovery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.dispatch_recovery_upgrade import install

revision: str = "r6dr0186"
down_revision: str | Sequence[str] | None = "r6cy0185"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    seal = op.get_context().config.attributes.pop("gmi_dispatch_closeout_seal", None)
    install(connection, closeout_seal=seal)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep source approvals and the pre-wire release ledger intact.")
