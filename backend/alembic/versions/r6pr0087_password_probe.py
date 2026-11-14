"""SC56: non-authorizing password freshness probes avoid business row locks."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.password_probe_catalog import (
    admit_password_probe_catalog,
)
from game_market_intel.storage.postgresql.password_probe_upgrade import install

revision: str = "r6pr0087"
down_revision: str | Sequence[str] | None = "r6rw0086"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_password_probe_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve sessions, password observations, reports and fees; "
        "stop admission and retain the compatible schema for recovery."
    )
