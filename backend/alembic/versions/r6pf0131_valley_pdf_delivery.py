"""SC100. Bind one PDF to its original authenticated delivery."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_upgrade import install

revision: str = "r6pf0131"
down_revision: str | Sequence[str] | None = "r6rd0130"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve all previous claims and the PDF receipt in a forward migration."
    )
