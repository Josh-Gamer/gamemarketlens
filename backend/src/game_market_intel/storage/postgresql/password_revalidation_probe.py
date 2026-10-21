"""Read-only fresh-observation probe; stale checks retain the original claim path."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.authentication.password_revalidation import CHECK_SECONDS
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

SIGNATURE = "check_password_revalidation(uuid,uuid,text,uuid,bytea)"
BOUNDARY = (
    "    -- An uncertain completion can be reconciled without another provider request."
)


def handoff_claim_source(claim: str) -> str:
    """Refresh before the last bounded check window, never extend an observation.

    A fresh decision is handed to a separate business transaction. The existing
    ten-second security-check budget is the refresh lead, not a new validity TTL
    or permission to use expired evidence. Every business guard stays strict.
    Unconfirmed observations retain reconciliation without new provider I/O.
    """
    fresh = (
        "WHERE o.external_identity_id=i.external_identity_id "
        "AND o.valid_until>checked\n"
        "            AND r.confirmed_at IS NOT NULL"
    )
    return replace_once(
        claim,
        fresh,
        "WHERE o.external_identity_id=i.external_identity_id "
        f"AND o.valid_until>checked+interval '{CHECK_SECONDS} seconds'\n"
        "            AND r.confirmed_at IS NOT NULL",
    )


def probe_source(claim: str) -> str:
    """Keep every predecessor guard through the fresh decision, without writes."""
    if claim.count(BOUNDARY) != 1:
        raise ValueError("Password claim predecessor is ambiguous.")
    prefix = claim.split(BOUNDARY)[0]
    prefix = replace_once(
        prefix,
        "-- Serialize short admission decisions; no lock crosses supplier I/O.",
        "-- Fresh observations share the mutex; writers still exclude this probe.",
    )
    prefix = replace_once(
        prefix,
        "pg_advisory_xact_lock(18417,22)",
        "pg_advisory_xact_lock_shared(18417,22)",
    )
    return prefix + "    RETURN jsonb_build_object('outcome','claim_required');\nEND "


def install(connection: Connection) -> None:
    """Candidate migration only; no policy/data change or additional login role."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    source = connection.scalar(
        text(
            "SELECT prosrc FROM pg_proc WHERE oid="
            "'gmi.claim_password_revalidation(uuid,uuid,text,uuid,bytea)'::regprocedure"
        )
    )
    if not isinstance(source, str):
        raise ValueError("Password claim predecessor unavailable.")
    claim_definition = connection.scalar(
        text(
            "SELECT pg_get_functiondef("
            "'gmi.claim_password_revalidation(uuid,uuid,text,uuid,bytea)'::regprocedure)"
        )
    )
    if not isinstance(claim_definition, str):
        raise ValueError("Password claim definition unavailable.")
    replacement = handoff_claim_source(source)
    claim_definition = replace_once(claim_definition, source, replacement)
    source = replacement
    definition = (
        "CREATE FUNCTION gmi.check_password_revalidation("
        "p_owner uuid,p_request uuid,p_client text,p_session uuid,p_digest bytea) "
        "RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER "
        "SET search_path=pg_catalog,gmi,pg_temp AS $probe$"
        + probe_source(source)
        + "$probe$;"
    )
    connection.exec_driver_sql(
        "GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_password_function_owner")
    connection.execute(text(claim_definition))
    connection.execute(text(definition))
    connection.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{SIGNATURE} FROM PUBLIC")
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{SIGNATURE} "
        "TO gmi_password_revalidation_runtime"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
