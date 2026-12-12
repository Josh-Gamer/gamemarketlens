"""SC123. Bind the two unused previews to one independently reconstructed request."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.verified_reading_catalog import admit_catalog
from game_market_intel.storage.postgresql.verified_reading_upgrade import install

revision: str = "r6vr0154"
down_revision: str | Sequence[str] | None = "r6rc0153"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the original previews and independent review records.")
