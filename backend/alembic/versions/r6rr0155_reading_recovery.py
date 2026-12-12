"""SC124. Recover only the unused verified reading with two new operation IDs."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.reading_recovery_catalog import admit_catalog
from game_market_intel.storage.postgresql.reading_recovery_upgrade import install

revision: str = "r6rr0155"
down_revision: str | Sequence[str] | None = "r6vr0154"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Retain all closed windows and their original accounting.")
