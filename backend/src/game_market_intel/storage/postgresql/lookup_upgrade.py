"""SC128. Add a dormant one-order register without settling prior exposure."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    lookup_access,
    lookup_custody,  # Single-operation cell only.
    lookup_dispatch,
    lookup_fence,
    lookup_gateway,
    lookup_ledger,
)
from game_market_intel.storage.postgresql import source_checkpoint_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v128-application-lookup"

# Preserve all source rows. An unanswered first authentication permit on a
# withdrawn, stopped comparison can be carried as one outstanding liability.
# It is not accepted by installing this schema or by passing this guard.
STUDY_GUARD = """
WITH pending AS (
    SELECT c.sample,c.slot,c.issued,w.activated_at,w.stopped_at,p.withdrawn
    FROM gmi.evaluation_source_calls c
    JOIN gmi.evaluation_source_windows w USING(sample)
    JOIN gmi.evaluation_plans p USING(study)
    LEFT JOIN gmi.evaluation_source_results x USING(permit)
    WHERE x.permit IS NULL
)
SELECT EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL)
    OR EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
    OR EXISTS(SELECT FROM gmi.evaluation_source_windows WHERE stopped_at IS NULL)
    OR EXISTS(SELECT FROM gmi.evaluation_source_results
           WHERE NOT complete OR cost_nano<>0)
    OR (SELECT count(*) FROM pending)>1
    OR EXISTS(SELECT FROM pending q WHERE q.slot NOT IN (17,21,25,29,33,37)
        OR q.activated_at IS NULL
           OR q.issued NOT BETWEEN q.activated_at AND q.stopped_at
        OR q.withdrawn<q.issued
        OR EXISTS(SELECT FROM gmi.evaluation_source_calls c
                  WHERE c.sample=q.sample AND c.slot>q.slot))
    OR EXISTS(SELECT FROM gmi.evaluation_holds h
              LEFT JOIN gmi.evaluation_results x USING(operation)
              WHERE x.operation IS NULL)
"""


def install(c: Connection) -> None:
    """The caller verifies both catalog fingerprints before committing."""
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    sql("SELECT pg_advisory_xact_lock(18413,15)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        c.execute(text(guard))
    if sql(STUDY_GUARD).scalar_one():
        raise ValueError("Open study, unexpected source history or unsettled charge.")
    functions = (
        lookup_gateway.private(c),
        lookup_gateway.operator(),
        lookup_fence.BINDING,
        lookup_fence.inspection(),
        lookup_dispatch.dispatch(),
        lookup_custody.custody(),  # No credential is installed at upgrade.
        lookup_access.finish(),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(lookup_ledger.storage(), execution_options={"no_parameters": True})
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in functions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
