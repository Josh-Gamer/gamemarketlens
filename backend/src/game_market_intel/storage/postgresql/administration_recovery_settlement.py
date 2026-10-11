"""Manual settlement reuses the exact bound automatic-result validator.

Only authority, custody and lease timing differ. Unknown checks never alter fees,
and a manual review never restarts the automatic retry schedule.
"""

from game_market_intel.storage.postgresql.administration_recovery_claims import (
    AUTHORITY,
    BINDING,
)
from game_market_intel.storage.postgresql.automatic_recovery_settlement import (
    FINISH as AUTOMATIC_FINISH,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# ruff: noqa: E501
FINISH_SIGNATURE = "finish_administration_recovery(uuid,uuid,uuid,jsonb)"
FINISH = successor(
    AUTOMATIC_FINISH,
    (
        (
            "CREATE OR REPLACE FUNCTION gmi.finish_model_recovery(p_lease uuid,p_check jsonb)",
            "CREATE OR REPLACE FUNCTION gmi.finish_administration_recovery("
            "p_actor uuid,p_request uuid,p_lease uuid,p_check jsonb)",
        ),
        (
            "DECLARE claim gmi.model_recovery_checks%ROWTYPE; job gmi.model_recovery_jobs%ROWTYPE;",
            """DECLARE claim gmi.administration_recovery_checks%ROWTYPE;
    request gmi.administration_recovery_requests%ROWTYPE;
    grant_record gmi.administration_grants%ROWTYPE; job gmi.model_recovery_jobs%ROWTYPE;""",
        ),
        (
            """    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO claim FROM gmi.model_recovery_checks WHERE lease_id=p_lease FOR UPDATE;""",
            AUTHORITY
            + """    SELECT * INTO claim FROM gmi.administration_recovery_checks
        WHERE request_id=p_request AND lease_id=p_lease FOR UPDATE;""",
        ),
        (
            """        WHERE kind=claim.kind AND operation_id=claim.operation_id AND stage=claim.stage FOR UPDATE;""",
            """        WHERE kind=request.kind AND operation_id=request.operation_id
            AND stage=request.stage FOR UPDATE;""",
        ),
        (
            """    IF job.state<>'leased' OR job.lease_id IS DISTINCT FROM p_lease
       OR stamp>=job.lease_expires OR stamp>=job.deadline
       OR NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled)
    THEN RETURN false; END IF;""",
            """    IF job.operation_id IS NULL OR job.owner_user_id IS DISTINCT FROM request.owner_user_id
       OR job.state IN ('leased','settled')
       OR (job.state='waiting' AND job.attempts<4 AND job.deadline>stamp)
       OR stamp>=claim.expires_at OR stamp>=request.expires_at
       OR NOT EXISTS(SELECT 1 FROM gmi.administration_recovery_control WHERE singleton=1 AND enabled)
    THEN RETURN false; END IF;
    SELECT * INTO execution FROM gmi.model_executions WHERE kind=request.kind
        AND operation_id=request.operation_id AND stage=request.stage;
    IF execution.operation_id IS NULL OR execution.owner_user_id IS DISTINCT FROM request.owner_user_id
       OR request.binding_sha256 IS DISTINCT FROM
"""
            + BINDING
            + """    THEN RAISE EXCEPTION 'Manual review binding changed.'; END IF;""",
        ),
        (
            """    UPDATE gmi.model_recovery_checks SET result=p_check,finished_at=stamp WHERE lease_id=p_lease;
    IF outcome<>'terminal_usage' THEN
        UPDATE gmi.model_recovery_jobs SET state='waiting',lease_id=NULL,lease_expires=NULL,
            next_at=CASE WHEN outcome='binding_mismatch' THEN deadline ELSE next_at END
            WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
    END IF;""",
            """    UPDATE gmi.administration_recovery_checks SET result=p_check,finished_at=stamp
        WHERE request_id=p_request AND lease_id=p_lease;""",
        ),
    ),
)
# This is a new function; it must not silently replace an unrelated installation.
FINISH = replace_once(FINISH, "CREATE OR REPLACE FUNCTION ", "CREATE FUNCTION ")

STATUS_SIGNATURE = "read_administration_recovery_request(uuid,uuid)"
STATUS = """
CREATE FUNCTION gmi.read_administration_recovery_request(p_actor uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $manual_status$
DECLARE result jsonb; stamp timestamptz;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    stamp:=clock_timestamp();
    SELECT jsonb_build_object('receipt',r.receipt,'observed_at',stamp,
        'state',CASE WHEN c.result IS NOT NULL THEN 'finished'
            WHEN least(r.expires_at,c.expires_at)<=stamp THEN 'ended'
            WHEN c.lease_id IS NOT NULL THEN 'checking' ELSE 'requested' END,
        'outcome',c.result->>'result')
    INTO result FROM gmi.administration_recovery_requests r
        JOIN gmi.administration_recovery_checks c USING(request_id)
        WHERE r.request_id=p_request;
    IF result IS NULL THEN RAISE EXCEPTION 'Manual review request unavailable.'; END IF;
    RETURN result;
END $manual_status$;
"""
