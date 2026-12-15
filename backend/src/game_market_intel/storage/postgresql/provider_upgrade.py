"""SC129. Separate reviewed turns. No business approval at installation."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import lookup_catalog as prior
from game_market_intel.storage.postgresql import provider_summary, provider_turn
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.lookup_upgrade import STUDY_GUARD
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v129-provider-turns"

ACTIVE = """
SELECT EXISTS (SELECT FROM gmi.lookup_cells WHERE envelope IS NOT NULL)
    OR EXISTS (SELECT FROM gmi.source_turns WHERE provider='igdb'
               AND state IN ('waiting','running'))
    OR EXISTS (SELECT FROM gmi.lookup_orders o
        WHERE (SELECT count(*) FROM gmi.lookup_facts f WHERE f.request=o.request
               AND stage IN ('revoked','destroyed','closed'))<>3
           OR NOT EXISTS (SELECT FROM gmi.research_trial_discovery_runs d
               WHERE d.operation_id=o.request AND d.closed AND NOT d.failed))
"""


def install(c: Connection) -> None:
    """The caller verifies both catalog fingerprints before committing."""
    sql = c.exec_driver_sql
    # Keep PostgreSQL's per-statement timeouts and lock order. Only fixed,
    # parameter-free SQL shares a simple-query message across the remote link.
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    prior.admit_catalog(c)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_auth_function_owner",
                "SELECT pg_advisory_xact_lock(18417,1)",
                "SELECT pg_advisory_xact_lock(18413,14)",
                "SELECT pg_advisory_xact_lock(18413,15)",
                QUIESCENT,
                BOUND_WORK,
                PRODUCTS_QUIESCENT,
                QUEUE_QUIESCENT,
            )
        ),
        execution_options=options,
    )
    if sql(STUDY_GUARD).scalar_one():
        raise ValueError("Open study, unexpected source history or unsettled charge.")
    if sql(ACTIVE).scalar_one():
        raise ValueError("Prior application operation is unresolved.")
    functions = (
        *provider_turn.functions(c),
        provider_summary.health(),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    )
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                provider_turn.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *functions,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
