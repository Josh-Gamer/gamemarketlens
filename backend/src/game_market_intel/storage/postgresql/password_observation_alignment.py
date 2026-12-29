"""Reject conflicting live password observations before any refresh or handoff.

Only transform the pinned predecessor. Preserve the read-only probe, the claim's
exclusive mutex, and both business guards. A retired observation can have an
earlier cutoff after an issuer change. It cannot confirm a request or be reused.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.password_probe_read import PROBE
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CLAIM = "claim_password_revalidation(uuid,uuid,text,uuid,bytea)"
CONFIRM = "confirm_password_revalidation(uuid)"
SIGNATURES = (PROBE, CLAIM, CONFIRM)

# The two functions use different session checks and lock modes. Insert the
# same contradiction check before the lead-time decision. Confirmation may
# commit between the read-only probe's sampling of checked and this query.
# A later legitimate confirmation falls back to the locked claim. Only a
# confirmation beyond the current clock is contradictory in this snapshot.
_CONFLICT = """
    IF EXISTS (
        SELECT 1 FROM gmi.password_revalidation_observations o
        JOIN gmi.password_revalidation_requests r USING(request_id)
        WHERE o.external_identity_id=i.external_identity_id
          AND o.valid_until>checked
          AND (o.valid_until IS DISTINCT FROM r.valid_until
            OR r.started_at>checked OR r.confirmed_at>clock_timestamp()
            OR r.external_identity_id IS DISTINCT FROM o.external_identity_id
            OR r.owner_user_id IS DISTINCT FROM p_owner
            OR r.outcome IS DISTINCT FROM 'observed'
            OR r.observation_kind IS DISTINCT FROM o.observation_kind
            OR r.reset_value IS DISTINCT FROM o.reset_value)
    ) THEN
        RAISE EXCEPTION 'Inconsistent password observation.' USING ERRCODE='GM412';
    END IF;
"""
_FRESH = """    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_observations o
        JOIN gmi.password_revalidation_requests r USING(request_id)
        WHERE o.external_identity_id=i.external_identity_id \
AND o.valid_until>checked+interval '10 seconds'
            AND r.confirmed_at IS NOT NULL AND r.confirmed_at<=checked"""
_CONFIRM = """        OR NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_observations
            WHERE request_id=p_request AND valid_until>stamp)"""


def aligned(signature: str, source: str) -> str:
    """Tighten a single historical definition. No new owner or grants."""
    name = signature.partition("(")[0]
    if (
        signature not in SIGNATURES
        or not source.startswith(f"CREATE OR REPLACE FUNCTION gmi.{name}(")
        or "SECURITY DEFINER" not in source
        or "GM412" in source
    ):
        raise ValueError("Unexpected password observation predecessor.")
    if signature == CONFIRM:
        return replace_once(
            source,
            _CONFIRM,
            """        OR r.started_at>stamp OR r.confirmed_at>stamp
        OR NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_observations o
            WHERE o.request_id=p_request AND o.valid_until>stamp
                AND o.valid_until=r.valid_until
                AND o.external_identity_id=r.external_identity_id
                AND o.observation_kind=r.observation_kind
                AND o.reset_value IS NOT DISTINCT FROM r.reset_value)""",
        )
    if signature == PROBE:
        lock = "pg_advisory_xact_lock_shared(18417,22)"
    else:
        lock = "pg_advisory_xact_lock(18417,22)"
    if source.count(lock) != 1 or source.count("checked:=clock_timestamp();") != 1:
        raise ValueError("Unexpected password observation locking.")
    return replace_once(source, _FRESH, _CONFLICT + _FRESH)


def definitions(connection: Connection) -> tuple[str, ...]:
    return tuple(aligned(sig, body(connection, sig)) for sig in SIGNATURES)
