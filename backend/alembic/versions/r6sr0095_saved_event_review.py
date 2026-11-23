"""SC64. Prepare one separately granted saved event review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.saved_event_review_catalog import (
    admit_saved_event_review_catalog,
)
from game_market_intel.storage.postgresql.saved_event_review_upgrade import install

revision: str = "r6sr0095"
down_revision: str | Sequence[str] | None = "r6eo0094"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_saved_event_review_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Revoke the supplemental grant. Retain its receipts and fees.")
