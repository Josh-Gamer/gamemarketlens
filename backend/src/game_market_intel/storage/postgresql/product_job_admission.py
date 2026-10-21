"""Atomic durable acceptance; no provider dispatch, plan issue or fee settlement.

These restricted definitions remain inactive until the complete successor is
frozen and adopted. A quote is a personal hold, never a global execution permit.
"""

# Fixed reviewed SQL. Caller values are bound, never identifiers.
# ruff: noqa: E501
QUOTE_SIGNATURE = "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)"
ALLOWANCE_SIGNATURE = "product_job_allowance(uuid,text,bigint,timestamptz,uuid)"
SIGNATURE = "admit_product_job(uuid,uuid,text,bytea,bytea)"
PREFLIGHT_SIGNATURE = "preflight_product_job(uuid,uuid,text)"

QUOTE = """
CREATE FUNCTION gmi.product_job_validate_quote(
    p_owner uuid,p_request uuid,p_hash text,p_command jsonb,p_quote jsonb)
RETURNS bigint LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $product_quote$
DECLARE policy jsonb; policy_hash text; model_plan jsonb; root_cost jsonb;
    language_cost jsonb; budget jsonb; quoted timestamptz; stamp timestamptz;
    kind text; names jsonb; expected jsonb; charge jsonb; cost jsonb;
    cost_stage text; amount bigint; risk numeric:=0; seconds integer; selected jsonb;
BEGIN
    stamp:=clock_timestamp();
    IF jsonb_typeof(p_command) IS DISTINCT FROM 'object'
       OR p_command->>'version' IS DISTINCT FROM 'product-command-v1'
       OR p_command-ARRAY['version','command','steam_projection']<>'{}'::jsonb
       OR jsonb_typeof(p_command->'command') IS DISTINCT FROM 'object'
       OR jsonb_typeof(p_quote) IS DISTINCT FROM 'object'
       OR p_quote-ARRAY['owner_user_id','request_id','request_sha256','quoted_at','kind',
            'stages','execution_seconds','policy_revision','policy_sha256',
            'selected_object_sha256','collection_budget']<>'{}'::jsonb
       OR p_quote->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR p_quote->>'request_id' IS DISTINCT FROM p_request::text
       OR p_quote->>'request_sha256' IS DISTINCT FROM p_hash
       OR p_quote->>'kind' IS DISTINCT FROM p_command#>>'{command,kind}'
       OR COALESCE(p_quote->>'kind','') NOT IN ('report','translation','strategy')
       OR jsonb_typeof(p_quote->'stages') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_quote->'stages') NOT BETWEEN 1 AND 7
    THEN RAISE EXCEPTION 'Product quote binding unavailable.'; END IF;
    quoted:=(p_quote->>'quoted_at')::timestamptz;
    IF quoted IS NULL OR NOT isfinite(quoted) OR quoted>stamp OR quoted<stamp-interval '30 seconds'
    THEN RAISE EXCEPTION 'Product quote is not current.'; END IF;
    kind:=p_quote->>'kind';
    SELECT c.policy INTO root_cost FROM gmi.research_cost_control c WHERE c.singleton=1 AND c.enabled;
    IF root_cost IS NULL OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE owner_user_id=p_owner AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
            WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
    THEN RAISE EXCEPTION 'Product research authority unavailable.'; END IF;
    SELECT c.policy INTO language_cost FROM gmi.report_translation_control c WHERE c.singleton=1 AND c.enabled;
    SELECT jsonb_agg(value->'stage' ORDER BY ord) INTO names
        FROM jsonb_array_elements(p_quote->'stages') WITH ORDINALITY s(value,ord);
    IF kind='report' THEN
        IF p_command#>'{command,identity,revoked}' IS DISTINCT FROM 'false'::jsonb
           OR COALESCE((p_command#>>'{command,identity,verified_at}')::timestamptz>stamp,true)
           OR COALESCE((p_command#>>'{command,identity,expires_at}')::timestamptz<=stamp,true)
        THEN RAISE EXCEPTION 'Product identity is not current.'; END IF;
        IF p_command#>>'{command,parent}' IS NOT NULL THEN
            IF jsonb_typeof(p_command#>'{command,parent}') IS DISTINCT FROM 'object'
               OR (p_command#>'{command,parent}')-ARRAY['report_id','original_sha256']<>'{}'::jsonb
               OR COALESCE(p_command#>>'{command,parent,report_id}','') !~ '^report-[0-9a-f]{12}$'
               OR COALESCE(p_command#>>'{command,parent,original_sha256}','') !~ '^[0-9a-f]{64}$'
               OR p_command->>'steam_projection' IS NOT NULL
               OR NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
                    JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
                    WHERE r.owner_user_id=p_owner
                      AND r.report_id=p_command#>>'{command,parent,report_id}'
                      AND r.lifecycle_state='active' AND r.report_family='joint_game_evidence'
                      AND r.regeneration_descriptor->'scope'=p_command#>'{command,identity,scope}'
                      AND r.regeneration_descriptor->>'report_language'
                          IS NOT DISTINCT FROM p_command#>>'{command,report_language}'
                      AND r.regeneration_descriptor->>'steam_supplement' IS NULL
                      AND a.artifact_kind='json'
                      AND a.sha256=p_command#>>'{command,parent,original_sha256}'
                      AND a.sha256=encode(sha256(a.content),'hex') AND a.byte_count=octet_length(a.content)
                      AND EXISTS(SELECT 1 FROM gmi.automatic_report_artifacts m
                          WHERE m.owner_user_id=r.owner_user_id AND m.report_id=r.report_id
                            AND m.artifact_kind='markdown' AND m.sha256=encode(sha256(m.content),'hex')
                            AND m.byte_count=octet_length(m.content)))
            THEN RAISE EXCEPTION 'Regeneration original differs from accepted input.'; END IF;
        END IF;
        SELECT p.policy,p.sha256 INTO policy,policy_hash FROM gmi.uniform_research_control c
            JOIN gmi.uniform_research_policies p USING(revision) WHERE c.singleton=1 AND c.enabled;
        IF policy IS NULL OR p_quote->'policy_revision' IS DISTINCT FROM policy->'revision'
           OR p_quote->>'policy_sha256' IS DISTINCT FROM policy_hash
           OR COALESCE(p_quote->>'selected_object_sha256','') !~ '^[0-9a-f]{64}$'
           OR (policy->>'audience'='acceptance'
                AND NOT policy->'acceptance_owners' @> to_jsonb(ARRAY[p_owner::text]))
           OR p_quote->>'collection_budget' IS NOT NULL
        THEN RAISE EXCEPTION 'Product uniform policy differs.'; END IF;
        PERFORM gmi.validate_uniform_research_policy(policy);
        model_plan:=gmi.automatic_strategy_plan(p_owner,policy,quoted);
        expected:='["extraction","synthesis","strategic_synthesis","strategic_review"]'::jsonb;
        IF p_command#>>'{command,report_language}' IN ('en','zh-CN','zh-TW') THEN
            expected:=expected || '["language"]'::jsonb;
        ELSIF p_command#>'{command,report_language}' IS DISTINCT FROM 'null'::jsonb THEN
            RAISE EXCEPTION 'Product language unavailable.';
        END IF;
        budget:=jsonb_build_object('version',CASE WHEN policy->>'version' IN
            ('uniform-research-policy-v5','uniform-research-policy-v6')
            THEN 'automatic-product-v3' ELSE 'automatic-product-v1' END,
            'policy_revision',policy->'revision','plan_sha256',p_hash,
            'profiles',CASE WHEN policy->'profile_permission'='null'::jsonb THEN 0
                ELSE 1+(policy->>'maximum_comparisons')::integer END,
            'histories',CASE WHEN policy->'history_permission'='null'::jsonb THEN 0 ELSE 1 END);
        -- SC38 does not enable the preparatory news successor. Its later adoption
        -- must deliberately update the same validator, never fall back to A/B.
        seconds:=gmi.automatic_product_seconds(budget);
    ELSE
        IF p_quote->>'policy_revision' IS NOT NULL OR p_quote->>'policy_sha256' IS NOT NULL
           OR p_quote->>'selected_object_sha256' IS NOT NULL
           OR p_command->>'steam_projection' IS NOT NULL
        THEN RAISE EXCEPTION 'Saved product quote binding differs.'; END IF;
        IF kind='translation' THEN
            expected:='["language"]'::jsonb;
            selected:=jsonb_build_array(p_command->'command');
            IF p_quote->>'collection_budget' IS NOT NULL
               OR COALESCE(p_command#>>'{command,language}','') NOT IN('en','zh-CN','zh-TW')
            THEN RAISE EXCEPTION 'Translation source budget or language unavailable.'; END IF;
            seconds:=1800;
        ELSE
            expected:='["strategic_synthesis","strategic_review"]'::jsonb;
            selected:=p_command#>'{command,request,selections}';
            SELECT plan INTO model_plan FROM gmi.strategy_control WHERE owner_user_id=p_owner AND enabled;
            IF model_plan IS NULL OR (model_plan->>'expires_at')::timestamptz<=stamp
               OR EXISTS(SELECT 1 FROM jsonb_array_elements(model_plan->'source_grants') g
                    WHERE (g->>'expires_at')::timestamptz<=stamp)
            THEN RAISE EXCEPTION 'Strategic authority unavailable.'; END IF;
            budget:=p_quote->'collection_budget';
            IF budget IS NOT NULL AND budget<>'null'::jsonb AND NOT EXISTS(
                SELECT 1 FROM gmi.competition_collection_control c WHERE c.owner_user_id=p_owner
                    AND c.enabled AND c.revision=(budget->>'authority_revision')::integer
                    AND c.plan->'model_plan'=model_plan
                    AND jsonb_array_length(c.plan->'profiles')=(budget->>'profiles')::integer
                    AND jsonb_array_length(c.plan->'histories')=(budget->>'histories')::integer)
            THEN RAISE EXCEPTION 'Product collection authority differs.'; END IF;
            seconds:=extract(epoch FROM (gmi.daily_product_deadline(jsonb_build_object(
                'created_at',stamp,'kind',kind,'stages',p_quote->'stages',
                'execution_budget',budget))-stamp))::integer;
        END IF;
        IF jsonb_typeof(selected) IS DISTINCT FROM 'array' OR jsonb_array_length(selected) NOT BETWEEN 1 AND 6
           OR (SELECT count(DISTINCT s->>'report_id') FROM jsonb_array_elements(selected) s)
                <>jsonb_array_length(selected)
           OR (kind='strategy' AND (selected#>>'{0,role}' IS DISTINCT FROM 'target'
                OR EXISTS(SELECT 1 FROM jsonb_array_elements(selected) WITH ORDINALITY s(value,ord)
                    WHERE ord>1 AND value->>'role'='target')))
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(selected) s WHERE NOT EXISTS(
                SELECT 1 FROM gmi.automatic_reports r JOIN gmi.automatic_report_artifacts a
                    USING(owner_user_id,report_id)
                WHERE r.owner_user_id=p_owner AND r.report_id=s->>'report_id' AND r.lifecycle_state='active'
                    AND r.report_family='joint_game_evidence'
                    AND a.artifact_kind='json' AND a.sha256=s->>'original_sha256'
                    AND a.sha256=encode(sha256(a.content),'hex') AND a.byte_count=octet_length(a.content)
                    AND EXISTS(SELECT 1 FROM gmi.automatic_report_artifacts m
                        WHERE m.owner_user_id=r.owner_user_id AND m.report_id=r.report_id
                            AND m.artifact_kind='markdown' AND m.sha256=encode(sha256(m.content),'hex')
                            AND m.byte_count=octet_length(m.content))))
        THEN RAISE EXCEPTION 'Saved product original unavailable.'; END IF;
    END IF;
    IF names IS DISTINCT FROM expected OR p_quote->'execution_seconds' IS DISTINCT FROM to_jsonb(seconds)
    THEN RAISE EXCEPTION 'Product execution inventory differs.'; END IF;
    FOR charge IN SELECT value FROM jsonb_array_elements(p_quote->'stages') LOOP
        cost:=CASE charge->>'stage' WHEN 'extraction' THEN root_cost WHEN 'synthesis' THEN root_cost
            WHEN 'language' THEN language_cost ELSE model_plan->'cost' END;
        cost_stage:=CASE charge->>'stage' WHEN 'strategic_synthesis' THEN 'extraction'
            WHEN 'strategic_review' THEN 'synthesis' WHEN 'language' THEN 'translation' ELSE charge->>'stage' END;
        amount:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
            +(cost->>(cost_stage||'_output'))::bigint*(cost->>'output_rate')::bigint;
        IF cost IS NULL OR amount IS NULL OR amount NOT BETWEEN 1 AND 9000000000000000
           OR charge->'cost_policy' IS DISTINCT FROM cost
           OR charge->'reserved_units' IS DISTINCT FROM to_jsonb(amount)
           OR charge->>'state' IS DISTINCT FROM 'planned'
           OR EXISTS(SELECT 1 FROM jsonb_each(charge-ARRAY['stage','state','cost_policy','reserved_units']) e
                WHERE e.value<>'null'::jsonb)
        THEN RAISE EXCEPTION 'Product cost quote differs.'; END IF;
        risk:=risk+amount;
    END LOOP;
    IF risk NOT BETWEEN 1 AND 9000000000000000 THEN RAISE EXCEPTION 'Product risk bound exceeded.'; END IF;
    RETURN risk::bigint;
END;
$product_quote$;
"""

ALLOWANCE = """
CREATE FUNCTION gmi.product_job_allowance(
    p_owner uuid,p_kind text,p_risk bigint,p_stamp timestamptz,p_exclude uuid)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $product_allowance$
DECLARE policy text; limits jsonb; usage jsonb; usage_day date;
    held numeric; attempts bigint; reports bigint;
BEGIN
    -- The caller holds the shared execution and owner lock. Exemptions are the
    -- existing exact membership, never inferred from administrator or storage role.
    IF gmi.designated_test_account(p_owner) THEN RETURN NULL; END IF;
    usage_day:=(p_stamp AT TIME ZONE 'UTC')::date;
    SELECT active_version INTO policy FROM gmi.daily_product_control WHERE singleton=1;
    IF policy IS NULL THEN RETURN 'daily_unconfigured'; END IF;
    limits:=gmi.read_owned_daily_product_allowance(p_owner,usage_day,policy)->'limits';
    SELECT d.usage INTO usage FROM gmi.daily_product_days d WHERE d.owner_user_id=p_owner AND d.day=usage_day;
    SELECT COALESCE(sum(reserved_units),0),count(*),count(*) FILTER(WHERE kind='report')
        INTO held,attempts,reports FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND reservation_pending AND closed_at IS NULL
            AND reservation_day=usage_day AND request_id IS DISTINCT FROM p_exclude;
    IF p_kind='report' AND (
        COALESCE((usage->>'successful_reports')::bigint,0)+COALESCE((usage->>'reserved_reports')::bigint,0)
            +reports >= (limits->>'successful_reports')::bigint)
    THEN RETURN 'daily_reports'; END IF;
    IF COALESCE((usage->>'paid_attempts')::bigint,0)+COALESCE((usage->>'reserved_attempts')::bigint,0)
        +attempts >= (limits->>'paid_attempts')::bigint THEN RETURN 'daily_attempts'; END IF;
    IF COALESCE((usage->>'spent_units')::numeric,0)+COALESCE((usage->>'held_units')::numeric,0)
        +held+p_risk > (limits->>'risk_units')::numeric THEN RETURN 'daily_risk'; END IF;
    IF p_kind='report' AND (SELECT count(*) FROM gmi.automatic_reports
        WHERE owner_user_id=p_owner AND lifecycle_state='active')>=5 THEN RETURN 'saved_capacity'; END IF;
    RETURN NULL;
END;
$product_allowance$;
"""

_CAPACITY_REASON = """
    IF NOT control.accepting THEN reason:='closed';
    ELSIF EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=p_owner AND closed_at IS NULL)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND state->>'closed_at' IS NULL)
       THEN reason:='owner_busy';
    ELSIF (SELECT count(*) FROM gmi.product_jobs WHERE closed_at IS NULL)>=control.maximum_nonterminal
       THEN reason:='queue_full';
    ELSIF (SELECT count(*) FROM gmi.product_jobs WHERE accepted_at>stamp-interval '1 minute')>=control.accepted_per_minute
       THEN reason:='acceptance_rate';
    ELSIF (SELECT count(*) FROM gmi.product_jobs WHERE owner_user_id=p_owner
        AND accepted_at>stamp-interval '1 minute')>=control.accepted_per_owner_minute
       THEN reason:='owner_rate';
    END IF;
"""

PREFLIGHT = """
CREATE FUNCTION gmi.preflight_product_job(p_owner uuid,p_request uuid,p_hash text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_preflight$
DECLARE replay jsonb; control gmi.product_queue_control%ROWTYPE;
    stamp timestamptz; reason text;
BEGIN
    -- Reuses the fresh owner/session guard and immutable request-hash check.
    replay:=gmi.replay_product_job(p_owner,p_request,p_hash);
    IF replay IS NOT NULL THEN RETURN replay; END IF;
    SELECT * INTO control FROM gmi.product_queue_control WHERE singleton=1;
    IF NOT FOUND THEN RAISE EXCEPTION 'Product queue control unavailable.'; END IF;
    stamp:=clock_timestamp();
__CAPACITY_REASON__
    IF reason IS NOT NULL THEN RETURN jsonb_build_object('accepted',false,'reason',reason); END IF;
    -- NULL is neither acceptance nor a reservation. The final locked admission
    -- repeats every current capacity, quote, permission and accounting check.
    RETURN NULL;
END;
$product_preflight$;
""".replace("__CAPACITY_REASON__", _CAPACITY_REASON.strip("\n"))

ADMIT = """
CREATE FUNCTION gmi.admit_product_job(
    p_owner uuid,p_request uuid,p_hash text,p_command bytea,p_quote bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_admit$
DECLARE control gmi.product_queue_control%ROWTYPE; job gmi.product_jobs%ROWTYPE;
    quote jsonb; stamp timestamptz; reason text; risk bigint;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR p_hash IS NULL OR p_hash !~ '^[0-9a-f]{64}$'
       OR p_command IS NULL OR octet_length(p_command) NOT BETWEEN 1 AND 295936
       OR p_quote IS NULL OR octet_length(p_quote) NOT BETWEEN 1 AND 32768
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product acceptance access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    IF job.request_id IS NOT NULL THEN
        IF job.request_sha256 IS DISTINCT FROM p_hash
           OR job.command_sha256 IS DISTINCT FROM encode(sha256(p_command),'hex')
        THEN RAISE EXCEPTION 'Product replay differs.'; END IF;
        -- Recompiling a timestamp or changed policy never replaces the original
        -- quote, renews its wait, consumes a rate slot or repeats a terminal task.
        RETURN jsonb_build_object('accepted',true,'replayed',true,'job',gmi.product_job_public(job));
    END IF;
    SELECT * INTO control FROM gmi.product_queue_control WHERE singleton=1 FOR UPDATE;
    stamp:=clock_timestamp();
__CAPACITY_REASON__
    IF reason IS NOT NULL THEN RETURN jsonb_build_object('accepted',false,'reason',reason); END IF;
    IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=p_request)
    THEN RAISE EXCEPTION 'Product request identifier already used.'; END IF;
    quote:=convert_from(p_quote,'UTF8')::jsonb;
    risk:=gmi.product_job_validate_quote(p_owner,p_request,p_hash,convert_from(p_command,'UTF8')::jsonb,quote);
    reason:=gmi.product_job_allowance(p_owner,quote->>'kind',risk,stamp,NULL);
    IF reason IS NOT NULL THEN RETURN jsonb_build_object('accepted',false,'reason',reason); END IF;
    INSERT INTO gmi.product_jobs(owner_user_id,request_id,request_sha256,command_sha256,quote_sha256,
        command_content,quote_content,kind,state,revision,fence,accepted_at,wait_deadline,execution_seconds,
        session_id,credential_digest,session_policy,session_deadline,reservation_day,reservation_pending,reserved_units)
    VALUES(p_owner,p_request,p_hash,encode(sha256(p_command),'hex'),encode(sha256(p_quote),'hex'),
        p_command,p_quote,quote->>'kind','queued',1,0,stamp,stamp+make_interval(secs=>control.wait_seconds),
        (quote->>'execution_seconds')::integer,
        NULLIF(current_setting('app.password_session_id',true),'')::uuid,
        decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
        NULLIF(current_setting('app.password_policy_version',true),''),
        NULLIF(current_setting('app.password_deadline',true),'')::timestamptz,
        (stamp AT TIME ZONE 'UTC')::date,true,risk) RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,1,stamp,'accepted','queued','accepted');
    RETURN jsonb_build_object('accepted',true,'replayed',false,'job',gmi.product_job_public(job));
END;
$product_admit$;
""".replace("__CAPACITY_REASON__", _CAPACITY_REASON.strip("\n"))
