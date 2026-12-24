"""SC134. Enrol authenticated task intake without starting an interval."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import disposition_catalog as prior
from game_market_intel.storage.postgresql import standing_intake as ledger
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
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v134-provider-intake"
_ORPHAN = """
SELECT EXISTS (
    SELECT FROM (
        SELECT execution_permit,request FROM gmi.provider_search_claims
        UNION ALL SELECT execution_permit,request FROM gmi.provider_product_claims
    ) c LEFT JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
    WHERE r.request IS NULL)
"""

_UNSETTLED = """
SELECT EXISTS (
    SELECT FROM gmi.provider_intervals i
    WHERE NOT EXISTS (SELECT FROM gmi.provider_scope_stops s
                      WHERE s.execution_permit=i.execution_permit)
    UNION ALL
    SELECT FROM gmi.provider_draws d
    WHERE NOT EXISTS (SELECT FROM gmi.provider_turn_facts f
                      WHERE f.request=d.request AND f.stage='closed'))
"""


_CONTROL_LOCKS = (
    "SET LOCAL ROLE gmi_auth_function_owner",
    "SELECT pg_advisory_xact_lock(18417,1)",
    "SELECT pg_advisory_xact_lock(18413,14)",
    "SELECT pg_advisory_xact_lock(18413,15)",
)


def lock_controls(c: Connection) -> None:
    """Take the normal migration locks before the SC155 closeout posting."""
    c.exec_driver_sql(
        ";\n".join(_CONTROL_LOCKS), execution_options={"no_parameters": True}
    )


def require_idle(c: Connection, *, closed_lookup: bool = False) -> None:
    """Lock the shared controls and reject pending work before schema changes."""
    guard = STUDY_GUARD
    if closed_lookup:
        from game_market_intel.storage.postgresql.lookup_history import idle_guard

        guard = idle_guard(guard)
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        ";\n".join(
            (
                *_CONTROL_LOCKS,
                QUIESCENT,
                BOUND_WORK,
                PRODUCTS_QUIESCENT,
                QUEUE_QUIESCENT,
            )
        ),
        execution_options=options,
    )
    checks = (guard, ACTIVE, PENDING, _ORPHAN, _UNSETTLED)
    query = "SELECT " + ", ".join(f"({check})" for check in checks)
    observed = sql(query, execution_options=options).one()
    if len(observed) != len(checks) or any(value is not False for value in observed):
        raise ValueError("Unsettled study or provider handoff.")


def install(c: Connection) -> None:
    """Verify the predecessor and leave both fingerprint checks to the caller."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    prior.admit_catalog(c)
    require_idle(c)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                ledger.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                ledger.enable(),
                ledger.service(),
                ledger.pending(),
                ledger.observe(),
                ledger.claim(),
                ledger.receipt(),
                *(
                    replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
                    for sig in (*PASSWORD_HELPERS, "security_contract_version()")
                ),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
