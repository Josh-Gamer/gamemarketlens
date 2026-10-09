"""Install provider-scoped source turns without changing quotas or model slots."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_queue_budget_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import install

revision: str = "r6ss0054"
down_revision: str | Sequence[str] | None = "r4qw0053"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_queue_budget_catalog(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(
        text("""
DO $quiescent$ BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs WHERE NOT closed
            AND admitted_at+interval '300 seconds'>clock_timestamp())
       OR EXISTS(SELECT 1 FROM gmi.joint_runs WHERE NOT closed
            AND deadline>clock_timestamp())
    THEN RAISE EXCEPTION 'Close and drain before source schedule migration.'; END IF;
END $quiescent$;
""")
    )
    install(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve source turns, unknown requests and usage; "
        "use reviewed forward recovery."
    )
