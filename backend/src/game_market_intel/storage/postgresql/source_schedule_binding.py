"""Parent and dispatch fences for the SC23 candidate, never HTTP authority alone."""

from game_market_intel.storage.postgresql import source_schedule_schema
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Frozen SQL receives catalog and restricted PostgreSQL acceptance before adoption.
# ruff: noqa: E501
PARENT_SIGNATURE = "source_parent_deadline(uuid,uuid,text)"
DISPATCH_SIGNATURE = "source_dispatch_guard(uuid,uuid,text,text,text,boolean)"
PARENT = """
CREATE FUNCTION gmi.source_parent_deadline(p_owner uuid,p_operation uuid,p_purpose text)
RETURNS timestamptz LANGUAGE plpgsql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $source_parent$
DECLARE end_at timestamptz; session_value uuid; credential bytea;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RETURN NULL; END IF;
    session_value:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    credential:=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex');
    IF p_purpose='report' THEN
        SELECT least(r.deadline,r.admitted_at+interval '120 seconds') INTO end_at
            FROM gmi.joint_runs r WHERE r.run_id=p_operation AND r.owner_user_id=p_owner
            AND r.session_id=session_value AND r.credential_digest=credential AND NOT r.closed;
    ELSIF p_purpose IN ('search','prepare') THEN
        SELECT r.admitted_at+CASE p_purpose WHEN 'search' THEN interval '120 seconds'
            ELSE interval '300 seconds' END INTO end_at
            FROM gmi.research_trial_discovery_runs r
            WHERE r.operation_id=p_operation AND r.owner_user_id=p_owner
            AND r.session_id=session_value AND r.credential_digest=credential AND NOT r.closed;
    END IF;
    IF end_at IS NULL OR NULLIF(current_setting('app.password_deadline',true),'') IS NULL
    THEN RETURN NULL; END IF;
    RETURN least(end_at,NULLIF(current_setting('app.password_deadline',true),'')::timestamptz);
END;
$source_parent$;
"""

# This guard locks only the exact turn, after the existing policy/owner/parent
# order. It never takes the queue control lock, a foreign owner, or any quota.
DISPATCH = """
CREATE FUNCTION gmi.source_dispatch_guard(
    p_owner uuid,p_operation uuid,p_provider text,p_family text,p_step text,p_cleanup boolean
) RETURNS void LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $source_dispatch$
DECLARE item gmi.source_turns%ROWTYPE; parent_end timestamptz; end_at timestamptz;
BEGIN
    SELECT * INTO item FROM gmi.source_turns WHERE request_id=
        NULLIF(current_setting('app.source_turn_id',true),'')::uuid FOR SHARE;
    IF NOT FOUND OR p_owner IS NULL OR p_operation IS NULL OR p_provider IS NULL
       OR p_family IS NULL OR p_cleanup IS NULL
       OR item.owner_user_id IS DISTINCT FROM p_owner
       OR item.operation_id IS DISTINCT FROM p_operation
       OR item.provider IS DISTINCT FROM p_provider
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR item.state<>'running'
       OR NOT ((p_family='report' AND item.purpose='report')
           OR (p_family='discovery' AND item.purpose IN ('search','prepare')))
       OR NOT (item.step IS NOT DISTINCT FROM p_step
           OR (p_step IS NULL AND p_family='discovery' AND p_provider='wikidata'
               AND item.step IN ('primary','alias')))
       OR (p_cleanup AND p_provider<>'igdb')
    THEN RAISE EXCEPTION 'Source dispatch turn unavailable.'; END IF;
    parent_end:=gmi.source_parent_deadline(p_owner,p_operation,item.purpose);
    end_at:=least(item.lease_until,item.parent_deadline,parent_end);
    IF parent_end IS NULL OR clock_timestamp()>=end_at
       OR (p_provider='igdb' AND NOT p_cleanup
           AND clock_timestamp()>=item.lease_until-interval '4 seconds')
    THEN RAISE EXCEPTION 'Source dispatch turn expired.'; END IF;
END;
$source_dispatch$;
"""

BOUND_COMMAND = replace_once(
    source_schedule_schema.COMMAND,
    "duration integer; position_value bigint; rotated uuid; end_at timestamptz;",
    "duration integer; position_value bigint; rotated uuid; end_at timestamptz; parent_end timestamptz;",
)
BOUND_COMMAND = replace_once(
    BOUND_COMMAND,
    "    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;",
    """    IF p_action IN ('enter','claim') THEN
        parent_end:=gmi.source_parent_deadline(p_owner,p_operation,p_purpose);
        IF parent_end IS NULL THEN RAISE EXCEPTION 'Source parent unavailable.'; END IF;
    END IF;
    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;""",
)
BOUND_COMMAND = replace_once(
    BOUND_COMMAND,
    "        IF p_remaining_ms<duration*1000 THEN",
    """        end_at:=least(current_time_utc+make_interval(secs=>p_remaining_ms/1000.0),parent_end);
        IF end_at<=current_time_utc+make_interval(secs=>duration) THEN""",
)
BOUND_COMMAND = replace_once(
    BOUND_COMMAND,
    "        end_at:=current_time_utc+make_interval(secs=>p_remaining_ms/1000.0);\n",
    "",
)
BOUND_COMMAND = replace_once(
    BOUND_COMMAND,
    "CREATE FUNCTION gmi.source_turn_command(",
    "CREATE OR REPLACE FUNCTION gmi.source_turn_command(",
)
