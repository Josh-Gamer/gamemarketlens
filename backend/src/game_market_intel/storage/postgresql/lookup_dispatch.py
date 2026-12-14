"""SQL handoff. The existing discovery permit is the only quota mutation."""

from game_market_intel.storage.postgresql.lookup_gateway import FENCE

# Freeze this migration's directed edges. Service changes must never change
# historical DDL. The runtime transition contract is checked in regression.
EDGES = {
    "reserved": ("issuing", "cancelled"),
    "issuing": ("granted", "rejected", "unknown"),
    "granted": ("validating", "cleanup", "unknown"),
    "validating": ("validated", "cleanup", "unknown"),
    "validated": ("querying", "cleanup", "unknown"),
    "querying": ("observed", "cleanup", "unknown"),
    "observed": ("revoking", "unknown"),
    "cleanup": ("revoking", "unknown"),
    "revoking": ("closed", "unknown"),
}

RECORD = (
    "lookup_record(uuid,text,text,integer,text,text,"
    "timestamptz,timestamptz,uuid,integer)"
)


def dispatch() -> str:
    edges = ",\n".join(
        f"('{old}','{new}')" for old, following in EDGES.items() for new in following
    )
    return f"""
CREATE FUNCTION gmi.lookup_record(
    p_request uuid,p_assignment text,p_clearance text,p_expected integer,
    p_stage text,p_proof text,p_stamp timestamptz,p_until timestamptz,
    p_permit uuid,p_received integer)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $record$
DECLARE
    a gmi.lookup_orders%ROWTYPE; last_auth gmi.lookup_facts%ROWTYPE;
    trial uuid; prior_count integer; latest timestamptz; until_at timestamptz;
    moment timestamptz; action_key text; max_bytes integer; reply jsonb;
    custody text; left_count integer; left_bytes bigint; provider_end timestamptz;
BEGIN
{FENCE}
    a:=gmi.lookup_bound(p_request,p_assignment,p_clearance);
    SELECT count(*),max(stamp),least(a.deadline,min(expires),
        min(stamp) FILTER (WHERE stage='issuing')+interval '5 minutes'),
        min(expires) FILTER (WHERE stage IN ('granted','validated'))
      INTO prior_count,latest,until_at,provider_end
      FROM gmi.lookup_facts WHERE request=p_request;
    SELECT * INTO last_auth FROM gmi.lookup_facts WHERE request=p_request
        AND worker IS NULL AND stage<>'withdrawn' ORDER BY ordinal DESC LIMIT 1;
    SELECT stage INTO custody FROM gmi.lookup_facts WHERE request=p_request
        AND worker IS NOT NULL ORDER BY ordinal DESC LIMIT 1;
    SELECT trial_id INTO STRICT trial FROM gmi.research_trial_discovery_runs
      WHERE operation_id=p_request AND NOT closed;
    moment:=clock_timestamp();
    IF p_expected IS DISTINCT FROM prior_count
       OR p_stamp<greatest(latest,a.authorized) OR p_stamp>moment
       OR p_until<=p_stamp OR p_until>provider_end
       OR NOT EXISTS(SELECT FROM (VALUES
          ('initial','reserved'),{edges}
       ) e(before_stage,after_stage)
       WHERE before_stage=coalesce(last_auth.stage,'initial') AND after_stage=p_stage)
    THEN RAISE EXCEPTION 'Invalid lookup successor'; END IF;
    IF p_stage IN ('reserved','issuing','validating','querying') THEN
        IF gmi.lookup_enabled(p_request) IS DISTINCT FROM true
           OR (p_stage IN ('validating','querying')
           AND custody IS DISTINCT FROM 'sealed')
        THEN RAISE EXCEPTION 'Lookup held'; END IF;
    END IF;
    IF p_stage IN ('reserved','issuing') THEN
        PERFORM gmi.password_policy_lock();
        PERFORM user_id FROM gmi.users WHERE user_id=a.owner_id FOR UPDATE;
        PERFORM trial_id FROM gmi.research_trials WHERE trial_id=trial FOR UPDATE;
        SELECT request_limit-requests_occupied, byte_limit-bytes_occupied
            INTO STRICT left_count,left_bytes FROM gmi.research_trial_sources
            WHERE trial_id=trial AND provider='igdb' FOR UPDATE;
        IF left_count<4 OR left_bytes<541696
           OR EXISTS(SELECT FROM gmi.research_trial_discovery
           WHERE operation_id=p_request)
           OR gmi.lookup_other_unknown(trial,'igdb',p_request) IS DISTINCT FROM false
        THEN RAISE EXCEPTION 'No whole lookup allowance'; END IF;
    END IF;
    IF p_stage IN ('issuing','validating','querying','revoking') THEN
        IF moment>=until_at OR p_received IS NOT NULL OR p_permit IS NULL
           OR (p_stage='revoking' AND custody IS NOT NULL
               AND custody<>'claim')
        THEN RAISE EXCEPTION 'No lookup dispatch'; END IF;
        SELECT k,b INTO STRICT action_key,max_bytes FROM (VALUES
            ('issuing','token',8192),('validating','validate',8192),
            ('querying','games',524288),('revoking','revoke',1024)
        ) m(s,k,b) WHERE s=p_stage;
        reply:=gmi.lookup_discovery(a.owner_id,trial,p_request,
            'permit',p_permit,action_key,max_bytes,NULL);
        IF reply->>'outcome' IS DISTINCT FROM 'permitted' OR clock_timestamp()>=until_at
        THEN RAISE EXCEPTION 'No confirmed discovery permit'; END IF;
    ELSIF last_auth.permit IS NOT NULL THEN
        IF (p_received IS NULL AND p_stage NOT IN ('cleanup','unknown'))
           OR (p_stage='closed' AND custody IS NOT NULL
               AND NOT EXISTS(SELECT FROM gmi.lookup_facts
                   WHERE request=p_request AND stage='revoked'))
        THEN RAISE EXCEPTION 'Missing lookup observation'; END IF;
        reply:=gmi.lookup_discovery(a.owner_id,trial,p_request,
            CASE WHEN p_received IS NULL OR p_stage='unknown'
                 THEN 'finish' ELSE 'observe' END,
            last_auth.permit,NULL,
            CASE WHEN p_stage<>'unknown' THEN p_received END,NULL);
        IF reply->>'outcome' IS DISTINCT FROM 'completed'
        THEN RAISE EXCEPTION 'No confirmed discovery observation'; END IF;
    ELSIF p_received IS NOT NULL THEN
        RAISE EXCEPTION 'Unexpected lookup observation';
    END IF;
    INSERT INTO gmi.lookup_facts(request,ordinal,stage,proof,permit,bound,stamp,
        expires,recorded)
      VALUES(p_request,prior_count+1,p_stage,p_proof,p_permit,a.mandate,p_stamp,
          p_until,clock_timestamp());
    RETURN true;
END
$record$;
REVOKE ALL ON FUNCTION gmi.{RECORD} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{RECORD} TO gmi_authenticated_runtime;
"""
