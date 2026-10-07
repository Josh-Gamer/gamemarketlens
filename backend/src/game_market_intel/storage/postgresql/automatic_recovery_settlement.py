"""Bound terminal usage may settle without closing admission for other owners."""

from game_market_intel.storage.postgresql.model_risk_successors import (
    RECONCILE_WITH_ISOLATION,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# ruff: noqa: E501
RECONCILE = successor(
    replace_once(
        RECONCILE_WITH_ISOLATION, "CREATE OR REPLACE FUNCTION ", "CREATE FUNCTION "
    ),
    (
        (
            "CREATE OR REPLACE FUNCTION gmi.reconcile_model_cost(",
            "CREATE OR REPLACE FUNCTION gmi.reconcile_bound_model_cost(",
        ),
        (
            "IF control.singleton IS NULL OR control.enabled",
            "IF control.singleton IS NULL",
        ),
        (
            """    IF review->>'sha256' IS DISTINCT FROM p_expected_sha256
    THEN RAISE EXCEPTION 'Model recovery review changed.'; END IF;""",
            """    IF review->>'sha256' IS DISTINCT FROM p_expected_sha256
       OR item->>'slot_released' IS DISTINCT FROM 'true'
    THEN RAISE EXCEPTION 'Model recovery review changed.'; END IF;""",
        ),
        (
            """
           OR EXISTS(SELECT 1 FROM gmi.report_translation_control WHERE enabled)""",
            "",
        ),
        (
            """
           OR EXISTS(SELECT 1 FROM gmi.strategy_control WHERE owner_user_id=owner_id AND enabled)""",
            "",
        ),
    ),
)

FINISH = """
CREATE FUNCTION gmi.finish_model_recovery(p_lease uuid,p_check jsonb)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $auto_finish$
DECLARE claim gmi.model_recovery_checks%ROWTYPE; job gmi.model_recovery_jobs%ROWTYPE;
    execution gmi.model_executions%ROWTYPE; observation jsonb; evidence jsonb;
    outcome text; status text; review jsonb; stamp timestamptz;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO claim FROM gmi.model_recovery_checks WHERE lease_id=p_lease FOR UPDATE;
    IF claim.lease_id IS NULL THEN RETURN false; END IF;
    IF claim.result IS NOT NULL THEN
        IF claim.result IS DISTINCT FROM p_check
        THEN RAISE EXCEPTION 'Model recovery result changed.'; END IF;
        RETURN true;
    END IF;
    SELECT * INTO job FROM gmi.model_recovery_jobs
        WHERE kind=claim.kind AND operation_id=claim.operation_id AND stage=claim.stage FOR UPDATE;
    stamp:=clock_timestamp();
    IF job.state<>'leased' OR job.lease_id IS DISTINCT FROM p_lease
       OR stamp>=job.lease_expires OR stamp>=job.deadline
       OR NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled)
    THEN RETURN false; END IF;
    IF jsonb_typeof(p_check) IS DISTINCT FROM 'object'
       OR p_check-ARRAY['version','result','observation','evidence']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_check))<>4
       OR octet_length(p_check::text)>16384
       OR p_check->>'version' IS DISTINCT FROM 'bound-model-recovery-v1'
    THEN RAISE EXCEPTION 'Model recovery result unavailable.'; END IF;
    outcome:=p_check->>'result';
    observation:=p_check->'observation'; evidence:=p_check->'evidence';
    IF outcome IS NULL OR outcome NOT IN ('terminal_usage','terminal_usage_missing','pending',
        'binding_mismatch','not_found','transport_unavailable','invalid_response','local_deadline')
       OR (outcome='terminal_usage') IS DISTINCT FROM (jsonb_typeof(evidence)='object')
    THEN RAISE EXCEPTION 'Model recovery result unavailable.'; END IF;
    IF outcome IN ('terminal_usage','terminal_usage_missing','pending') THEN
        SELECT * INTO execution FROM gmi.model_executions
            WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage FOR UPDATE;
        status:=observation->>'status';
        IF execution.operation_id IS NULL OR execution.owner_user_id<>job.owner_user_id
           OR jsonb_typeof(observation) IS DISTINCT FROM 'object'
           OR observation-ARRAY['binding','response_id','status','response_sha256']<>'{}'::jsonb
           OR (SELECT count(*) FROM jsonb_object_keys(observation))<>4
           OR octet_length(observation::text)>2048
           OR observation->'binding' IS DISTINCT FROM execution.binding
           OR observation->>'response_id' IS DISTINCT FROM execution.response_id
           OR observation->>'response_sha256' IS NULL
           OR observation->>'response_sha256' !~ '^[0-9a-f]{64}$'
           OR status IS NULL OR status NOT IN
                ('completed','failed','incomplete','cancelled','queued','in_progress')
           OR (outcome='pending') IS DISTINCT FROM (status IN ('queued','in_progress'))
           OR (execution.remote_status IN ('completed','failed','incomplete','cancelled')
               AND execution.remote_status IS DISTINCT FROM status)
           OR (execution.remote_status='in_progress' AND status='queued')
        THEN RAISE EXCEPTION 'Model recovery binding unavailable.'; END IF;
        IF outcome='terminal_usage' AND (
            evidence->>'response_id' IS DISTINCT FROM execution.response_id
            OR evidence->>'request_sha256' IS DISTINCT FROM execution.binding->>'request_sha256'
            OR evidence->>'response_sha256' IS DISTINCT FROM observation->>'response_sha256'
            OR evidence->>'status' IS DISTINCT FROM status)
        THEN RAISE EXCEPTION 'Model recovery evidence binding unavailable.'; END IF;
        UPDATE gmi.model_executions SET observation=p_check->'observation',
            remote_status=status,updated_at=greatest(stamp,updated_at)
            WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
        IF outcome='terminal_usage' THEN
            review:=gmi.inspect_model_cost_recovery(job.kind,job.operation_id);
            PERFORM gmi.reconcile_bound_model_cost(job.kind,job.operation_id,job.stage,
                review->>'sha256',evidence);
            UPDATE gmi.model_recovery_jobs SET state='settled',settled_at=stamp,
                lease_id=NULL,lease_expires=NULL
                WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
        END IF;
        PERFORM gmi.refresh_model_risk(job.kind,job.operation_id);
    ELSIF observation IS DISTINCT FROM 'null'::jsonb OR evidence IS DISTINCT FROM 'null'::jsonb
    THEN RAISE EXCEPTION 'Unverified model recovery observation.'; END IF;
    UPDATE gmi.model_recovery_checks SET result=p_check,finished_at=stamp WHERE lease_id=p_lease;
    IF outcome<>'terminal_usage' THEN
        UPDATE gmi.model_recovery_jobs SET state='waiting',lease_id=NULL,lease_expires=NULL,
            next_at=CASE WHEN outcome='binding_mismatch' THEN deadline ELSE next_at END
            WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
    END IF;
    RETURN true;
END;
$auto_finish$;
"""
