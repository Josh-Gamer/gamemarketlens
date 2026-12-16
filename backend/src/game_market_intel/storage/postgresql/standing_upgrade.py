"""SC132. Revocable zero-cost intervals on the existing application ledger."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    lookup_dispatch,
    product_observation,
    provider_turn,
    standing_draw,
    standing_observation,
    standing_receipt,
    standing_scope,
)
from game_market_intel.storage.postgresql import product_observation_catalog as prior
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

CONTRACT = "gml-security-v132-provider-intervals"
_ORPHAN = """
SELECT EXISTS (
    SELECT FROM (
        SELECT execution_permit,request FROM gmi.provider_search_claims
        UNION ALL SELECT execution_permit,request FROM gmi.provider_product_claims
    ) c LEFT JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
    WHERE r.request IS NULL)
"""
_NO_INTERVAL = """
        AND NOT EXISTS (SELECT FROM gmi.provider_intervals
                        WHERE execution_permit=p_scope)"""


def functions(c: Connection) -> tuple[str, ...]:
    def prior_body(sig: str) -> str:
        return body(c, sig.replace("timestamptz", "timestamp with time zone"))

    old_offer = "WHERE s.execution_permit=p_scope AND s.purpose LIKE 'product:%'"
    old_claim = "WHERE x.execution_permit=p_scope AND x.purpose=p_use"
    record = lookup_dispatch.RECORD.replace("lookup_", "provider_turn_")
    return (
        standing_scope.control(),
        standing_observation.pair(),
        standing_observation.offer(),
        standing_draw.claim(),
        standing_receipt.companion(),
        standing_receipt.receipt(),
        replace_once(
            prior_body(product_observation.OFFER), old_offer, old_offer + _NO_INTERVAL
        ),
        replace_once(
            prior_body(product_observation.CLAIM),
            old_claim,
            old_claim
            + _NO_INTERVAL
            + """
        AND NOT EXISTS(SELECT FROM gmi.provider_draws standing
                       WHERE standing.request=p_request OR standing.parent=p_parent)""",
        ),
        standing_draw.fence(prior_body(provider_turn.AUTHORIZE)),
        standing_draw.enabled(body(c, "provider_turn_enabled(uuid)")),
        standing_draw.live(prior_body(record)),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    )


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
    if any(sql(q).scalar_one() for q in (STUDY_GUARD, ACTIVE, PENDING, _ORPHAN)):
        raise ValueError("Unsettled study or provider handoff.")
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                standing_scope.storage(),
                standing_observation.storage(),
                standing_draw.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *functions(c),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
