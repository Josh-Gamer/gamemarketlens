"""SC102. Resume three excluded Steam translations on their own fixed ledger."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.valley_returned_catalog import admit_catalog
from game_market_intel.storage.postgresql.valley_returned_upgrade import install

revision: str = "r6vr0133"
down_revision: str | Sequence[str] | None = "r6vq0132"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the settled wording reviews in a forward migration.")
