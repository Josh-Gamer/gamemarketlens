"""SC27: audited controlled policy activation and restoration.

Installs the operator boundary; it does not activate any product or provider policy.
"""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
    admit_controlled_policy_catalog,
)
from game_market_intel.storage.postgresql.controlled_policy_migration import (
    install_successor,
)

revision: str = "r6cp0058"
down_revision: str | Sequence[str] | None = "r6am0057"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install_successor(connection)
    admit_controlled_policy_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Controlled policy history requires forward repair.")
