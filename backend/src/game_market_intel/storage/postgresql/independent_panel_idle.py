"""SC162 migration-only idle check after isolating one withdrawn R1 charge."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import intake_upgrade
from game_market_intel.storage.postgresql.administration_upgrade import QUIESCENT
from game_market_intel.storage.postgresql.lookup_history import idle_guard
from game_market_intel.storage.postgresql.lookup_upgrade import STUDY_GUARD as ORIGINAL
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

# Keep the closed source exceptions (including #47) unchanged. A fresh reader
# can repeat this predicate. False requires both the unresolved hold and its
# independently verifiable isolation, with no other unsettled operation.
STUDY_GUARD = replace_once(
    idle_guard(ORIGINAL),
    """OR EXISTS(SELECT FROM gmi.evaluation_holds h
              LEFT JOIN gmi.evaluation_results x USING(operation)
              WHERE x.operation IS NULL)""",
    """OR EXISTS(SELECT FROM gmi.evaluation_rosters WHERE stopped IS NULL)
    OR (SELECT count(*)<>1 OR count(*) FILTER (
            WHERE i.operation IS NOT NULL
              AND gmi.evaluation_panel_isolated(i.owner_id,i.study,i.ticket) IS TRUE
        )<>1
        FROM gmi.evaluation_holds h
        LEFT JOIN gmi.evaluation_results x USING(operation)
        LEFT JOIN gmi.evaluation_panel_isolations i ON i.operation=h.operation
        WHERE x.operation IS NULL)""",
)

# Never let an old isolation authorize a new upgrade.
_NOT_CURRENT = """
SELECT current_setting('transaction_isolation')<>'read committed'
    OR NOT EXISTS (SELECT FROM gmi.evaluation_panel_isolations i
                   WHERE i.xmin=pg_current_xact_id_if_assigned()::xid)
"""


def require_idle(c: Connection) -> None:
    """Only after isolate() in this transaction. Clean installs use the old guard."""
    if not c.in_transaction():
        raise ValueError("Panel isolation requires the migration transaction.")
    intake_upgrade.lock_controls(c)
    checks = (
        _NOT_CURRENT,
        STUDY_GUARD,
        ACTIVE,
        PENDING,
        intake_upgrade._ORPHAN,
        intake_upgrade._UNSETTLED,
    )
    c.exec_driver_sql(
        ";\n".join((QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT)),
        execution_options={"no_parameters": True},
    )
    query = "SELECT " + ", ".join(f"({check})" for check in checks)
    observed = c.exec_driver_sql(query, execution_options={"no_parameters": True}).one()
    if len(observed) != len(checks) or any(value is not False for value in observed):
        raise ValueError("Unverified panel isolation or outstanding work.")
