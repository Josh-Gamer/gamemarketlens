"""Committed manual leases, sharing the existing automatic-verification flight.

The lease contains private binding metadata and is server-only. No transaction is
held across the single provider GET. Existing automatic deadlines never advance.
"""

from game_market_intel.storage.postgresql.automatic_recovery_claims import (
    CLAIM as AUTOMATIC_CLAIM,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# Exact SQL definitions belong to the enclosing successor catalog.
# ruff: noqa: E501

AUTHORITY = """
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Manual review accounting unavailable.'; END IF;
    SELECT * INTO request FROM gmi.administration_recovery_requests WHERE request_id=p_request;
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,request.owner_user_id)
        ORDER BY user_id FOR UPDATE;
    grant_record:=gmi.administration_guard(p_actor,'manual_recovery');
    IF request.request_id IS NULL OR request.actor_user_id IS DISTINCT FROM p_actor
       OR request.session_id IS DISTINCT FROM
            NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR request.grant_revision IS DISTINCT FROM grant_record.revision
    THEN RAISE EXCEPTION 'Manual review authority unavailable.' USING ERRCODE='42501'; END IF;
"""

BINDING = """
        encode(sha256(convert_to(jsonb_build_object('binding',execution.binding,
            'response_id',execution.response_id)::text,'UTF8')),'hex')
"""

CLAIM_SIGNATURE = "claim_administration_recovery(uuid,uuid,uuid)"
CLAIM = replace_once(
    replace_once(
        """
CREATE FUNCTION gmi.claim_administration_recovery(p_actor uuid,p_request uuid,p_lease uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $manual_claim$
DECLARE request gmi.administration_recovery_requests%ROWTYPE;
    grant_record gmi.administration_grants%ROWTYPE;
    claim gmi.administration_recovery_checks%ROWTYPE;
    execution gmi.model_executions%ROWTYPE; state jsonb; item jsonb; policy jsonb;
    stamp timestamptz; expiry timestamptz;
BEGIN
__AUTHORITY__
    SELECT * INTO claim FROM gmi.administration_recovery_checks
        WHERE request_id=p_request FOR UPDATE;
    stamp:=clock_timestamp();
    IF claim.request_id IS NULL THEN RAISE EXCEPTION 'Manual review unavailable.'; END IF;
    -- An unknown commit or a repeated POST can never receive this lease twice.
    IF claim.lease_id IS NOT NULL OR request.expires_at<=stamp THEN RETURN NULL; END IF;
    IF p_lease IS NULL OR p_lease='00000000-0000-0000-0000-000000000000'
       OR EXISTS(SELECT 1 FROM gmi.administration_recovery_checks WHERE lease_id=p_lease)
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_checks WHERE lease_id=p_lease)
    THEN RAISE EXCEPTION 'Manual review lease unavailable.'; END IF;
    state:=gmi.read_administration_recovery(p_actor,request.incident_id,
        request.kind,request.operation_id,request.stage);
    IF state->>'enabled' IS DISTINCT FROM 'true'
       OR state->>'slot_released' IS DISTINCT FROM 'true'
       OR state->>'held_units' IS DISTINCT FROM request.receipt->>'held_units'
       OR state->>'response_available' IS DISTINCT FROM 'true'
       OR state->>'automatic_active' IS DISTINCT FROM 'false'
    THEN RAISE EXCEPTION 'Manual review state changed.'; END IF;
    SELECT * INTO execution FROM gmi.model_executions WHERE kind=request.kind
        AND operation_id=request.operation_id AND stage=request.stage
        AND owner_user_id=request.owner_user_id;
    IF execution.operation_id IS NULL OR request.binding_sha256 IS DISTINCT FROM
__BINDING__
    THEN RAISE EXCEPTION 'Manual review binding changed.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_recovery_jobs j
            WHERE j.state='leased' AND j.lease_expires>stamp)
       OR EXISTS(SELECT 1 FROM gmi.administration_recovery_checks
            WHERE expires_at>stamp AND result IS NULL)
    THEN RETURN NULL; END IF;
    item:=gmi.inspect_model_cost_recovery(request.kind,request.operation_id)->'state';
    IF item->>'slot_released' IS DISTINCT FROM 'true'
       OR item->>'owner_user_id' IS DISTINCT FROM request.owner_user_id::text
    THEN RAISE EXCEPTION 'Manual review execution fence unavailable.'; END IF;
    policy:=CASE WHEN request.kind='strategy' THEN item->'plan'->'cost' ELSE item->'policy' END;
    IF execution.binding->>'model' IS DISTINCT FROM policy->>'model'
    THEN RAISE EXCEPTION 'Manual review policy unavailable.'; END IF;
    expiry:=least(stamp+interval '60 seconds',request.expires_at);
    UPDATE gmi.administration_recovery_checks SET lease_id=p_lease,issued_at=stamp,expires_at=expiry
        WHERE request_id=p_request;
    RETURN jsonb_build_object('lease_id',p_lease,'kind',request.kind,
        'binding',execution.binding,'policy',policy,'response_id',execution.response_id,
        'attempt',request.attempt,'expires_at',expiry,'deadline',request.expires_at);
END $manual_claim$;
""",
        "__AUTHORITY__",
        AUTHORITY,
    ),
    "__BINDING__",
    BINDING,
)

# The same global row serializes both claims. Do not change four automatic checks,
# their 24-hour horizon, or either model execution slot.
AUTOMATIC_CLAIM_WITH_MANUAL = successor(
    AUTOMATIC_CLAIM,
    (
        (
            "    PERFORM gmi.reap_model_queue();",
            """    IF EXISTS(SELECT 1 FROM gmi.administration_recovery_checks
        WHERE expires_at>clock_timestamp() AND result IS NULL)
    THEN RETURN NULL; END IF;
    PERFORM gmi.reap_model_queue();""",
        ),
    ),
)
