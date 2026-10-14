"""Candidate global policy authority, reusing the installed strategic validator.

Only explicit component/migration installers consume these definitions. Runtime
imports never install them or modify a policy. Account eligibility stays separate.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

STRATEGY_SIGNATURE = "automatic_strategy_plan(uuid,jsonb)"
VALIDATE_SIGNATURE = "validate_uniform_research_policy(jsonb)"
CONFIGURE_SIGNATURE = "configure_uniform_research_policy(bytea,boolean)"
READ_SIGNATURE = "read_uniform_research_policy(uuid)"

STRATEGY = """
CREATE FUNCTION gmi.automatic_strategy_plan(p_owner uuid,p_policy jsonb)
RETURNS jsonb LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_strategy$
SELECT jsonb_build_object(
    'version','strategic-plan-v1','owner_user_id',p_owner::text,
    'authorization_reference',p_policy->'authorization_reference',
    'expires_at',p_policy->'expires_at','cost',p_policy->'strategy_cost',
    'source_grants',p_policy->'source_grants','maximum_subjects',6,'model_calls',2,
    'source_calls',0,'role_concurrency',1,'correction_calls',0,'deadline_seconds',120,
    'synthesis_input_bytes',262144,'review_input_bytes',524288);
$automatic_strategy$;
"""


def strategy_validator(previous: str) -> str:
    """Reuse only the exact admitted predecessor's read-only validation segment.

    The caller first admits the complete predecessor catalog. No operator lock,
    configuration INSERT/UPDATE or per-owner row survives this transformation.
    """
    start = "    cost:=p_plan->'cost';"
    end = (
        "    IF EXISTS(SELECT 1 FROM gmi.strategy_attempts WHERE owner_user_id=p_owner"
    )
    if previous.count(start) != 1 or previous.count(end) != 1:
        raise ValueError("Installed strategic validator boundary differs.")
    checks = previous[previous.index(start) : previous.index(end)]
    checks = replace_once(
        checks, "p_owner IS NULL OR p_enabled IS NULL", "p_owner IS NULL"
    )
    if any(
        word in checks.upper() for word in ("INSERT INTO", "UPDATE GMI.", "DELETE FROM")
    ):
        raise ValueError("Strategic validator is not read-only.")
    return (
        "CREATE FUNCTION gmi.validate_automatic_strategy(p_owner uuid,p_plan jsonb) "
        "RETURNS void LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog,gmi,pg_temp AS $automatic_strategy_check$\n"
        "DECLARE control gmi.research_cost_control%ROWTYPE; cost jsonb; grant_row jsonb;\n"
        "BEGIN\nSELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1;\n"
        + checks
        + "END;\n$automatic_strategy_check$;"
    )


VALIDATE = """
CREATE FUNCTION gmi.validate_uniform_research_policy(p_policy jsonb)
RETURNS void LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $uniform_validate$
DECLARE source_use jsonb; member jsonb; field text; starts timestamptz; ends timestamptz;
BEGIN
    IF jsonb_typeof(p_policy) IS DISTINCT FROM 'object'
       OR octet_length(p_policy::text)>32768
       OR (SELECT count(*) FROM jsonb_object_keys(p_policy))<>15
       OR p_policy-ARRAY['version','revision','authorization_reference','audience',
            'acceptance_owners','starts_at','expires_at','strategy_cost','source_grants',
            'profile_permission','history_permission','source_charge',
            'maximum_comparisons','history_days','baseline_lookback_days']<>'{}'::jsonb
       OR p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v1'
       OR jsonb_typeof(p_policy->'revision') IS DISTINCT FROM 'number'
       OR COALESCE(p_policy->>'revision','') !~ '^[1-9][0-9]{0,9}$'
       OR (p_policy->>'revision')::bigint>2147483647
       OR COALESCE(char_length(p_policy->>'authorization_reference'),0) NOT BETWEEN 1 AND 160
       OR COALESCE(p_policy->>'audience','') NOT IN ('acceptance','all_admitted')
       OR jsonb_typeof(p_policy->'acceptance_owners') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_policy->'acceptance_owners')>8
       OR ((p_policy->>'audience'='acceptance') IS DISTINCT FROM
            (jsonb_array_length(p_policy->'acceptance_owners')>0))
       OR jsonb_typeof(p_policy->'maximum_comparisons') IS DISTINCT FROM 'number'
       OR COALESCE(p_policy->>'maximum_comparisons','') !~ '^[0-5]$'
       OR jsonb_typeof(p_policy->'history_days') IS DISTINCT FROM 'number'
       OR COALESCE(p_policy->>'history_days','') !~ '^[1-9][0-9]{0,2}$'
       OR (p_policy->>'history_days')::integer>730
       OR jsonb_typeof(p_policy->'baseline_lookback_days') IS DISTINCT FROM 'number'
       OR COALESCE(p_policy->>'baseline_lookback_days','') !~ '^(0|[1-9][0-9]?)$'
       OR (p_policy->>'baseline_lookback_days')::integer>30
    THEN RAISE EXCEPTION 'Uniform research policy unavailable.'; END IF;
    starts:=(p_policy->>'starts_at')::timestamptz;
    ends:=(p_policy->>'expires_at')::timestamptz;
    IF starts IS NULL OR ends IS NULL OR NOT isfinite(starts) OR NOT isfinite(ends)
       OR starts>=ends OR ends<=statement_timestamp()
    THEN RAISE EXCEPTION 'Uniform research policy window unavailable.'; END IF;
    FOR member IN SELECT value FROM jsonb_array_elements(p_policy->'acceptance_owners') LOOP
        IF jsonb_typeof(member) IS DISTINCT FROM 'string'
           OR (member#>>'{}') !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
           OR (member#>>'{}')::uuid='00000000-0000-0000-0000-000000000000'
        THEN RAISE EXCEPTION 'Acceptance audience unavailable.'; END IF;
    END LOOP;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_policy->'acceptance_owners') AS v
        GROUP BY v HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Duplicate acceptance audience.'; END IF;
    PERFORM gmi.validate_automatic_strategy('00000000-0000-0000-0000-000000000001',
        gmi.automatic_strategy_plan('00000000-0000-0000-0000-000000000001',p_policy));
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_policy->'source_grants')
        WHERE (value->>'expires_at')::timestamptz<=starts)
       OR (p_policy->'profile_permission'='null'::jsonb
            AND p_policy->'maximum_comparisons'<>'0'::jsonb)
       OR p_policy->'source_charge' IS DISTINCT FROM (CASE
            WHEN p_policy->'profile_permission'<>'null'::jsonb
                OR p_policy->'history_permission'<>'null'::jsonb
            THEN to_jsonb('explicitly-included-no-incremental-charge'::text)
            ELSE 'null'::jsonb END)
    THEN RAISE EXCEPTION 'Uniform source inventory unavailable.'; END IF;
    FOREACH field IN ARRAY ARRAY['profile_permission','history_permission'] LOOP
        source_use:=p_policy->field;
        IF source_use='null'::jsonb THEN CONTINUE; END IF;
        IF jsonb_typeof(source_use) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(source_use))<>10
           OR source_use-ARRAY['authorization_reference','expires_at','retention_until',
                'collection','storage','model_text','model_metrics','display','export','synthetic']<>'{}'::jsonb
           OR COALESCE(char_length(source_use->>'authorization_reference'),0) NOT BETWEEN 1 AND 160
           OR source_use->'collection' IS DISTINCT FROM 'true'::jsonb
           OR source_use->'storage' IS DISTINCT FROM 'true'::jsonb
           OR source_use->'synthetic' IS DISTINCT FROM p_policy#>'{strategy_cost,synthetic}'
           OR EXISTS(SELECT 1 FROM unnest(ARRAY['model_text','model_metrics','display','export','synthetic']) AS k
                WHERE jsonb_typeof(source_use->k) IS DISTINCT FROM 'boolean')
           OR source_use->>'expires_at' IS NULL OR source_use->>'retention_until' IS NULL
           OR NOT isfinite((source_use->>'expires_at')::timestamptz)
           OR NOT isfinite((source_use->>'retention_until')::timestamptz)
           OR (source_use->>'expires_at')::timestamptz<=starts
           OR (source_use->>'expires_at')::timestamptz>ends
           OR (source_use->>'retention_until')::timestamptz<=(source_use->>'expires_at')::timestamptz
        THEN RAISE EXCEPTION 'Uniform source permission unavailable.'; END IF;
    END LOOP;
END;
$uniform_validate$;
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_uniform_research_policy(p_content bytea,p_enabled boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $uniform_configure$
DECLARE policy jsonb; revision_value integer; prior gmi.uniform_research_control%ROWTYPE;
    old_content bytea; event_value integer;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 32768 OR p_enabled IS NULL
    THEN RAISE EXCEPTION 'Uniform policy input unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18417,1);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO prior FROM gmi.uniform_research_control WHERE singleton=1 FOR UPDATE;
    policy:=convert_from(p_content,'UTF8')::jsonb;
    IF jsonb_typeof(policy->'revision') IS DISTINCT FROM 'number'
       OR COALESCE(policy->>'revision','') !~ '^[1-9][0-9]{0,9}$'
       OR (policy->>'revision')::bigint>2147483647
    THEN RAISE EXCEPTION 'Uniform policy revision unavailable.'; END IF;
    revision_value:=(policy->>'revision')::integer;
    SELECT content INTO old_content FROM gmi.uniform_research_policies WHERE revision=revision_value;
    IF old_content IS NOT NULL AND old_content IS DISTINCT FROM p_content
    THEN RAISE EXCEPTION 'Uniform policy revision is immutable.'; END IF;
    IF NOT p_enabled AND prior.revision=revision_value AND old_content=p_content THEN
        IF NOT prior.enabled THEN RETURN true; END IF;
    ELSE
        PERFORM gmi.validate_uniform_research_policy(policy);
        IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
           OR EXISTS(SELECT 1 FROM gmi.automatic_research_plans p
                JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
                WHERE a.state->>'closed_at' IS NULL)
           OR (prior.revision IS NOT NULL AND revision_value<prior.revision)
        THEN RAISE EXCEPTION 'Close admission and finish bound work before configuration.'; END IF;
        IF prior.revision=revision_value AND prior.enabled=p_enabled THEN RETURN true; END IF;
    END IF;
    IF old_content IS NULL THEN
        INSERT INTO gmi.uniform_research_policies(revision,content,sha256,policy)
            VALUES(revision_value,p_content,encode(sha256(p_content),'hex'),policy);
    END IF;
    event_value:=COALESCE(prior.event_revision,0)+1;
    INSERT INTO gmi.uniform_research_events(event_revision,policy_revision,enabled)
        VALUES(event_value,revision_value,p_enabled);
    INSERT INTO gmi.uniform_research_control(singleton,revision,enabled,event_revision)
        VALUES(1,revision_value,p_enabled,event_value)
        ON CONFLICT(singleton) DO UPDATE SET revision=excluded.revision,
            enabled=excluded.enabled,event_revision=excluded.event_revision;
    RETURN true;
END;
$uniform_configure$;
"""

READ = """
CREATE FUNCTION gmi.read_uniform_research_policy(p_owner uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $uniform_read$
BEGIN
    IF p_owner IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    RETURN (SELECT p.content FROM gmi.uniform_research_control c
        JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.singleton=1 AND c.enabled);
END;
$uniform_read$;
"""
