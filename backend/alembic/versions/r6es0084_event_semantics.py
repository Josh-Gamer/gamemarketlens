"""SC53: exact event subject names and explicit independent semantic review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.event_semantic_catalog import (
    admit_event_semantic_catalog,
)
from game_market_intel.storage.postgresql.event_semantic_upgrade import install

revision: str = "r6es0084"
down_revision: str | Sequence[str] | None = "r6sd0083"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_event_semantic_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve named inputs, saved events and fees; "
        "disable new C admission using the compatible application."
    )
