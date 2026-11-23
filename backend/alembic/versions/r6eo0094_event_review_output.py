"""SC63. Accept the separately funded event review on new report plans."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.event_review_output_catalog import (
    admit_event_review_output_catalog,
)
from game_market_intel.storage.postgresql.event_review_output_upgrade import install

revision: str = "r6eo0094"
down_revision: str | Sequence[str] | None = "r6ef0093"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_event_review_output_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Restore the previous output policy. Retain reports and fees.")
