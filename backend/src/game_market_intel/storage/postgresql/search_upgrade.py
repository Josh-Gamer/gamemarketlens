"""SC130. Bind separately observed name claims without activating a scope."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    provider_authority,
    provider_turn,
    search_observation,
)
from game_market_intel.storage.postgresql import provider_catalog as prior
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
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v130-search-observation"

PENDING = """
SELECT EXISTS (SELECT FROM gmi.provider_scopes s
    WHERE s.deadline>clock_timestamp()
      AND NOT EXISTS (SELECT FROM gmi.provider_scope_stops x
                      WHERE x.execution_permit=s.execution_permit))
    OR EXISTS (SELECT FROM gmi.provider_turn_cells WHERE envelope IS NOT NULL)
    OR EXISTS (SELECT FROM gmi.provider_turn_orders o WHERE NOT EXISTS (
        SELECT FROM gmi.provider_turn_facts f WHERE f.request=o.request
          AND f.stage IN ('closed','withdrawn')))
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
    if sql(ACTIVE).scalar_one() or sql(PENDING).scalar_one():
        raise ValueError("Prior application operation is unresolved.")
    functions = (
        search_observation.offer(),
        search_observation.claim(),
        search_observation.withdrawal(body(c, provider_authority.REVOKE)),
        search_observation.withdrawal(
            body(c, "provider_turn_withdraw(uuid,text,text)")
        ),
        search_observation.fence(
            body(
                c,
                provider_turn.AUTHORIZE.replace(
                    "timestamptz", "timestamp with time zone"
                ),
            )
        ),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    )
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                search_observation.storage(),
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
