"""SC67. Issue opt-in device sessions and bound management assurances."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.device_session_catalog import (
    admit_device_session_catalog,
)
from game_market_intel.storage.postgresql.device_session_upgrade import install

revision: str = "r6ds0098"
down_revision: str | Sequence[str] | None = "r6ei0097"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_device_session_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve issued sessions, password evidence and management audits."
    )
