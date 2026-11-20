"""SC58. Record single-use recovery checks, escalation and late cost settlement."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.model_followup_catalog import (
    admit_followup_catalog,
)
from game_market_intel.storage.postgresql.model_followup_install import install

revision: str = "r4mf0089"
down_revision: str | Sequence[str] | None = "r6sr0088"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_followup_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Disable follow-up verification and retain the schema, fee records and audit."
    )
