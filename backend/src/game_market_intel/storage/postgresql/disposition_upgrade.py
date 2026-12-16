"""SC133. Bounded, independently revocable internal disposition authority."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import disposition_ledger as ledger
from game_market_intel.storage.postgresql import standing_catalog as prior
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

CONTRACT = "gml-security-v133-provider-disposition"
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
    WHERE NOT EXISTS (SELECT FROM gmi.provider_decision_stops s
                      WHERE s.decision=i.decision)
    UNION ALL
    SELECT FROM gmi.provider_draws d
    WHERE NOT EXISTS (SELECT FROM gmi.provider_turn_facts f
                      WHERE f.request=d.request AND f.stage='closed'))
"""


def install(c: Connection) -> None:
    """Verify the predecessor and leave both fingerprint checks to the caller."""
    sql = c.exec_driver_sql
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
    if any(
        sql(q).scalar_one() for q in (STUDY_GUARD, ACTIVE, PENDING, _ORPHAN, _UNSETTLED)
    ):
        raise ValueError("Unsettled study or provider handoff.")
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                ledger.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                ledger.verification(),
                ledger.protection(),
                ledger.control(),
                ledger.reporting(),
                ledger.scheduled(),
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
