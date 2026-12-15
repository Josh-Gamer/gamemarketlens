"""SC131. Restrict product turns to independently offered observations."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    lookup_dispatch,
    product_observation,
    provider_turn,
)
from game_market_intel.storage.postgresql import search_catalog as prior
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

CONTRACT = "gml-security-v131-product-observation"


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
    signature = provider_turn.AUTHORIZE.replace(
        "timestamptz", "timestamp with time zone"
    )
    record = lookup_dispatch.RECORD.replace("lookup_", "provider_turn_").replace(
        "timestamptz", "timestamp with time zone"
    )
    functions = (
        product_observation.enabled(body(c, "provider_turn_enabled(uuid)")),
        product_observation.dispatch(body(c, record)),
        product_observation.offer(),
        product_observation.claim(),
        product_observation.fence(body(c, signature)),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    )
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                product_observation.storage(),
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
