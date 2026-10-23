"""Inactive C checkpoint columns and read validation, not execution proof.

A successor installer/catalog must adopt these definitions explicitly. No writer,
advance, pause, migration, trigger replacement or dispatch grant is installed.
Source/model/output custody remains a separate, unfinished C persistence owner.
"""

# Fixed PostgreSQL definitions; no caller-built identifiers.
# ruff: noqa: E501
INVENTORY_SIGNATURE = "product_job_phase_inventory(jsonb,boolean)"
VALIDATE_SIGNATURE = "validate_product_job_checkpoint(gmi.product_jobs,bytea)"
READ_SIGNATURE = "read_product_job_checkpoint(uuid,uuid)"
MAX_CHECKPOINT_BYTES = 16_384
FUNCTION_OWNER = "gmi_auth_function_owner"

DDL = """
ALTER TABLE gmi.product_jobs
 ADD COLUMN execution_checkpoint_content bytea,
 ADD COLUMN execution_checkpoint_sha256 text,
 ADD CONSTRAINT product_job_checkpoint_bytes CHECK(
    (execution_checkpoint_content IS NULL AND execution_checkpoint_sha256 IS NULL)
    OR (execution_checkpoint_content IS NOT NULL AND execution_checkpoint_sha256 IS NOT NULL
        AND octet_length(execution_checkpoint_content) BETWEEN 1 AND 16384
        AND execution_checkpoint_sha256 ~ '^[0-9a-f]{64}$'
        AND execution_checkpoint_sha256=encode(sha256(execution_checkpoint_content),'hex')));
"""

INVENTORY = """
CREATE FUNCTION gmi.product_job_phase_inventory(p_policy jsonb,p_translation boolean)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_phase_inventory$
DECLARE profiles integer; histories integer; subjects integer; collection_seconds integer;
    news_seconds integer; total_seconds integer; occupied integer; phases jsonb;
BEGIN
    -- Only timing fields are interpreted here. The frozen policy has its own
    -- admission validator; calling its live-expiry checks would break history.
    IF p_translation IS NULL OR jsonb_typeof(p_policy) IS DISTINCT FROM 'object'
       OR p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v7'
       OR NOT p_policy ?& ARRAY['profile_permission','history_permission','maximum_comparisons','news']
       OR jsonb_typeof(p_policy->'maximum_comparisons') IS DISTINCT FROM 'number'
       OR COALESCE(p_policy->>'maximum_comparisons','') !~ '^[0-5]$'
       OR COALESCE(jsonb_typeof(p_policy->'profile_permission'),'') NOT IN('null','object')
       OR COALESCE(jsonb_typeof(p_policy->'history_permission'),'') NOT IN('null','object')
       OR jsonb_typeof(p_policy->'news') IS DISTINCT FROM 'object'
       OR jsonb_typeof(p_policy#>'{news,maximum_subjects}') IS DISTINCT FROM 'number'
       OR COALESCE(p_policy#>>'{news,maximum_subjects}','') !~ '^[1-6]$'
    THEN RAISE EXCEPTION 'Product phase inventory unavailable.'; END IF;
    profiles:=CASE WHEN p_policy->'profile_permission'='null'::jsonb THEN 0
        ELSE 1+(p_policy->>'maximum_comparisons')::integer END;
    histories:=CASE WHEN p_policy->'history_permission'='null'::jsonb THEN 0 ELSE 1 END;
    subjects:=(p_policy#>>'{news,maximum_subjects}')::integer;
    IF (profiles=0 AND p_policy->'maximum_comparisons'<>'0'::jsonb)
       OR subjects>greatest(1,profiles)
    THEN RAISE EXCEPTION 'Product phase source inventory differs.'; END IF;
    collection_seconds:=CASE WHEN profiles+histories=0 THEN 0
        ELSE profiles*114+histories*102+30 END;
    news_seconds:=subjects*98+630;
    total_seconds:=CASE WHEN profiles+histories=0 THEN 1980
        ELSE ((profiles*114+histories*102+1980+59)/60)*60 END+news_seconds;
    phases:=jsonb_build_array(jsonb_build_object('phase','research','seconds',630));
    IF collection_seconds>0 THEN phases:=phases || jsonb_build_array(
        jsonb_build_object('phase','competition_collection','seconds',collection_seconds)); END IF;
    phases:=phases || jsonb_build_array(
        jsonb_build_object('phase','news','seconds',news_seconds),
        jsonb_build_object('phase','strategy','seconds',630));
    IF p_translation THEN phases:=phases || jsonb_build_array(
        jsonb_build_object('phase','translation','seconds',630)); END IF;
    occupied:=1260+collection_seconds+news_seconds+CASE WHEN p_translation THEN 630 ELSE 0 END;
    IF total_seconds NOT BETWEEN 1 AND 14400 OR total_seconds-occupied<60
    THEN RAISE EXCEPTION 'Product phase headroom unavailable.'; END IF;
    RETURN jsonb_build_object('version','product-phase-inventory-v1','phases',phases,
        'protected_headroom_seconds',total_seconds-occupied);
END;
$job_phase_inventory$;
"""

VALIDATE = """
CREATE FUNCTION gmi.validate_product_job_checkpoint(j gmi.product_jobs,p_content bytea)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $validate_job_checkpoint$
DECLARE value jsonb; execution gmi.automatic_research_plans%ROWTYPE;
    frozen gmi.uniform_research_policies%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    plan jsonb; quote jsonb; inventory jsonb; budget jsonb; names jsonb; expected_names jsonb;
    original jsonb; reference jsonb; row_value jsonb; phase_value jsonb; phases jsonb;
    completed integer; entered integer; index_value integer; remaining integer; total_seconds integer;
    began timestamptz; ends timestamptz; finished timestamptz; preceding timestamptz;
    stamp_text text; expected_kind text; stage_value jsonb; cost jsonb; cost_stage text;
    amount bigint; total_risk bigint := 0; expected_quote_stages jsonb := '[]'::jsonb;
    wanted text[]; allowed text[];
BEGIN
    IF j.owner_user_id IS NULL OR j.request_id IS NULL OR j.kind IS DISTINCT FROM 'report'
       OR j.execution_started_at IS NULL OR j.execution_deadline IS NULL
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 16384
    THEN RAISE EXCEPTION 'Product checkpoint binding unavailable.'; END IF;
    value:=convert_from(p_content,'UTF8')::jsonb;
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR NOT value ?& ARRAY['version','owner_user_id','request_id','request_sha256','quote_sha256',
            'plan_sha256','execution_started_at','execution_deadline','inventory','completed','current']
       OR value-ARRAY['version','owner_user_id','request_id','request_sha256','quote_sha256',
            'plan_sha256','execution_started_at','execution_deadline','inventory','completed','current']<>'{}'::jsonb
       OR value->>'version' IS DISTINCT FROM 'product-job-checkpoint-v1'
       OR value->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR value->>'request_id' IS DISTINCT FROM j.request_id::text
       OR value->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR value->>'quote_sha256' IS DISTINCT FROM j.quote_sha256
       OR jsonb_typeof(value->'request_sha256') IS DISTINCT FROM 'string'
       OR jsonb_typeof(value->'quote_sha256') IS DISTINCT FROM 'string'
       OR jsonb_typeof(value->'plan_sha256') IS DISTINCT FROM 'string'
       OR jsonb_typeof(value->'completed') IS DISTINCT FROM 'array'
       OR COALESCE(jsonb_typeof(value->'current'),'') NOT IN('null','object')
    THEN RAISE EXCEPTION 'Product checkpoint shape differs.'; END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT * INTO frozen FROM gmi.uniform_research_policies WHERE revision=execution.policy_revision;
    plan:=execution.plan;
    IF execution.attempt_id IS NULL OR attempt.attempt_id IS NULL OR frozen.revision IS NULL
       OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR frozen.sha256 IS DISTINCT FROM encode(sha256(frozen.content),'hex')
       OR frozen.policy IS DISTINCT FROM convert_from(frozen.content,'UTF8')::jsonb
       OR plan->'policy' IS DISTINCT FROM frozen.policy
       OR NOT plan ?& ARRAY['version','policy','owner_user_id','attempt_id','request_sha256',
            'selected_object_sha256','created_at','model_plan','root_cost','translation_cost']
       OR plan-ARRAY['version','policy','owner_user_id','attempt_id','request_sha256',
            'selected_object_sha256','created_at','model_plan','root_cost','translation_cost']<>'{}'::jsonb
       OR plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'
       OR plan->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR plan->>'attempt_id' IS DISTINCT FROM j.request_id::text
       OR plan->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR jsonb_typeof(plan->'request_sha256') IS DISTINCT FROM 'string'
       OR jsonb_typeof(plan->'selected_object_sha256') IS DISTINCT FROM 'string'
       OR jsonb_typeof(plan->'model_plan') IS DISTINCT FROM 'object'
       OR jsonb_typeof(plan->'root_cost') IS DISTINCT FROM 'object'
       OR COALESCE(jsonb_typeof(plan->'translation_cost'),'') NOT IN('null','object')
       OR plan->>'selected_object_sha256' IS DISTINCT FROM execution.selected_object_sha256
       OR plan#>>'{model_plan,version}' IS DISTINCT FROM 'strategic-plan-v3'
       OR plan#>'{model_plan,deadline_seconds}' IS DISTINCT FROM '270'::jsonb
       OR plan#>'{model_plan,cost}' IS DISTINCT FROM frozen.policy->'strategy_cost'
       OR value->>'plan_sha256' IS DISTINCT FROM execution.sha256
       OR execution.created_at IS DISTINCT FROM j.execution_started_at
       OR attempt.created_at IS DISTINCT FROM j.execution_started_at
       OR attempt.state->>'kind' IS DISTINCT FROM 'report'
       OR attempt.state->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR attempt.state->>'attempt_id' IS DISTINCT FROM j.request_id::text
       OR attempt.state->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR NOT plan ? 'translation_cost'
    THEN RAISE EXCEPTION 'Product checkpoint frozen plan differs.'; END IF;
    inventory:=gmi.product_job_phase_inventory(frozen.policy,plan->'translation_cost'<>'null'::jsonb);
    SELECT sum((item->>'seconds')::integer) INTO total_seconds
        FROM jsonb_array_elements(inventory->'phases') item;
    total_seconds:=total_seconds+(inventory->>'protected_headroom_seconds')::integer;
    IF j.execution_seconds<>total_seconds
       OR j.execution_deadline IS DISTINCT FROM j.execution_started_at+make_interval(secs=>total_seconds)
       OR value->'inventory' IS DISTINCT FROM inventory
       OR (plan->>'created_at')::timestamptz IS DISTINCT FROM j.execution_started_at
       OR (attempt.state->>'created_at')::timestamptz IS DISTINCT FROM j.execution_started_at
    THEN RAISE EXCEPTION 'Product checkpoint fixed clock differs.'; END IF;
    FOREACH stamp_text IN ARRAY ARRAY['execution_started_at','execution_deadline'] LOOP
        IF jsonb_typeof(value->stamp_text) IS DISTINCT FROM 'string'
           OR COALESCE(value->>stamp_text,'') !~ '(Z|[+]00:00)$'
           OR NOT isfinite((value->>stamp_text)::timestamptz)
           OR (value->>stamp_text)::timestamptz IS DISTINCT FROM
                (CASE stamp_text WHEN 'execution_started_at' THEN j.execution_started_at ELSE j.execution_deadline END)
        THEN RAISE EXCEPTION 'Product checkpoint timestamp differs.'; END IF;
    END LOOP;
    budget:=jsonb_build_object('version','automatic-product-v4','policy_revision',frozen.revision,
        'plan_sha256',execution.sha256,
        'profiles',CASE WHEN frozen.policy->'profile_permission'='null'::jsonb THEN 0
            ELSE 1+(frozen.policy->>'maximum_comparisons')::integer END,
        'histories',CASE WHEN frozen.policy->'history_permission'='null'::jsonb THEN 0 ELSE 1 END,
        'news_subjects',frozen.policy#>'{news,maximum_subjects}');
    expected_names:='["extraction","synthesis","news_research","news_review","strategic_synthesis","strategic_review"]'::jsonb;
    IF plan->'translation_cost'<>'null'::jsonb THEN expected_names:=expected_names || '["language"]'::jsonb; END IF;
    SELECT jsonb_agg(item->'stage' ORDER BY ordinal) INTO names
        FROM jsonb_array_elements(attempt.state->'stages') WITH ORDINALITY s(item,ordinal);
    IF attempt.state->'execution_budget' IS DISTINCT FROM budget OR names IS DISTINCT FROM expected_names
    THEN RAISE EXCEPTION 'Product checkpoint attempt inventory differs.'; END IF;
    FOR stage_value IN SELECT item FROM jsonb_array_elements(attempt.state->'stages') item LOOP
        cost:=CASE stage_value->>'stage'
            WHEN 'extraction' THEN plan->'root_cost' WHEN 'synthesis' THEN plan->'root_cost'
            WHEN 'news_research' THEN frozen.policy#>'{news,cost}'
            WHEN 'news_review' THEN frozen.policy#>'{news,cost}'
            WHEN 'language' THEN plan->'translation_cost' ELSE plan#>'{model_plan,cost}' END;
        cost_stage:=CASE stage_value->>'stage'
            WHEN 'extraction' THEN 'extraction' WHEN 'news_research' THEN 'extraction'
            WHEN 'strategic_synthesis' THEN 'extraction' WHEN 'language' THEN 'translation'
            ELSE 'synthesis' END;
        amount:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
            +(cost->>(cost_stage || '_output'))::bigint*(cost->>'output_rate')::bigint;
        IF amount IS NULL OR amount NOT BETWEEN 1 AND 9000000000000000
           OR stage_value->'cost_policy' IS DISTINCT FROM cost
           OR stage_value->'reserved_units' IS DISTINCT FROM to_jsonb(amount)
        THEN RAISE EXCEPTION 'Product checkpoint frozen fee inventory differs.'; END IF;
        total_risk:=total_risk+amount;
        expected_quote_stages:=expected_quote_stages || jsonb_build_array(jsonb_build_object(
            'native_language',NULL,'cost_policy',cost,'execution',NULL,'stage',stage_value->'stage',
            'reserved_units',amount,'state','planned','claimed_at',NULL,'dispatched_at',NULL,
            'settled_at',NULL,'actual_units',NULL,'reconciled_at',NULL,
            'late_invocation_observed_at',NULL,'abandonment',NULL));
    END LOOP;
    IF total_risk NOT BETWEEN 1 AND 9000000000000000 OR j.reserved_units IS DISTINCT FROM total_risk
    THEN RAISE EXCEPTION 'Product checkpoint accepted risk differs.'; END IF;
    IF j.quote_content IS NOT NULL THEN
        IF j.quote_sha256 IS DISTINCT FROM encode(sha256(j.quote_content),'hex')
        THEN RAISE EXCEPTION 'Product checkpoint quote digest differs.'; END IF;
        quote:=convert_from(j.quote_content,'UTF8')::jsonb;
        IF jsonb_typeof(quote) IS DISTINCT FROM 'object'
           OR NOT quote ?& ARRAY['version','phase_inventory','owner_user_id','request_id','request_sha256',
                'quoted_at','kind','stages','execution_seconds','policy_revision','policy_sha256',
                'selected_object_sha256','collection_budget']
           OR quote-ARRAY['version','phase_inventory','owner_user_id','request_id','request_sha256',
                'quoted_at','kind','stages','execution_seconds','policy_revision','policy_sha256',
                'selected_object_sha256','collection_budget']<>'{}'::jsonb
           OR jsonb_typeof(quote->'quoted_at') IS DISTINCT FROM 'string'
           OR COALESCE(quote->>'quoted_at','') !~ '(Z|[+]00:00)$'
           OR quote->>'version' IS DISTINCT FROM 'product-job-quote-v2'
           OR quote->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
           OR quote->>'request_id' IS DISTINCT FROM j.request_id::text
           OR quote->>'request_sha256' IS DISTINCT FROM j.request_sha256
           OR jsonb_typeof(quote->'request_sha256') IS DISTINCT FROM 'string'
           OR jsonb_typeof(quote->'policy_sha256') IS DISTINCT FROM 'string'
           OR jsonb_typeof(quote->'selected_object_sha256') IS DISTINCT FROM 'string'
           OR quote->>'kind' IS DISTINCT FROM 'report'
           OR quote->'policy_revision' IS DISTINCT FROM to_jsonb(frozen.revision)
           OR quote->>'policy_sha256' IS DISTINCT FROM frozen.sha256
           OR quote->>'selected_object_sha256' IS DISTINCT FROM execution.selected_object_sha256
           OR quote->'phase_inventory' IS DISTINCT FROM inventory
           OR quote->'execution_seconds' IS DISTINCT FROM to_jsonb(total_seconds)
           OR quote->'collection_budget' IS DISTINCT FROM 'null'::jsonb
           OR (quote->>'quoted_at')::timestamptz>j.execution_started_at
           OR (quote->>'quoted_at')::timestamptz>j.accepted_at
           OR NOT isfinite((quote->>'quoted_at')::timestamptz)
           OR quote->'stages' IS DISTINCT FROM expected_quote_stages
        THEN RAISE EXCEPTION 'Product checkpoint accepted quote differs.'; END IF;
    ELSIF j.closed_at IS NULL OR j.command_content IS NOT NULL OR j.credential_digest IS NOT NULL
       OR j.state NOT IN('completed','partial','failed','cancelled','expired') THEN
        RAISE EXCEPTION 'Live product checkpoint lost its accepted quote.';
    END IF;
    -- Terminal cleanup retains only the immutable accepted quote digest. This
    -- branch does not reconstruct or claim to have reread removed quote bytes.
    phases:=inventory->'phases'; completed:=jsonb_array_length(value->'completed');
    entered:=CASE WHEN value->'current'='null'::jsonb THEN 0 ELSE 1 END;
    IF completed+entered>jsonb_array_length(phases)
    THEN RAISE EXCEPTION 'Product checkpoint prefix exceeds its inventory.'; END IF;
    preceding:=j.execution_started_at; original:=attempt.state->'original';
    IF completed>0 AND (
        jsonb_typeof(original) IS DISTINCT FROM 'object'
        OR jsonb_typeof(original->'bound_at') IS DISTINCT FROM 'string'
        OR COALESCE(original->>'bound_at','') !~ '(Z|[+]00:00)$'
        OR NOT isfinite((original->>'bound_at')::timestamptz)
        OR j.report_id IS DISTINCT FROM original->>'report_id'
        OR NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r JOIN gmi.automatic_report_artifacts a
            USING(owner_user_id,report_id) WHERE r.owner_user_id=j.owner_user_id
            AND r.report_id=original->>'report_id' AND a.artifact_kind='json'
            AND a.sha256=original->>'content_sha256'
            AND a.sha256=encode(sha256(a.content),'hex') AND a.byte_count=octet_length(a.content)))
    THEN RAISE EXCEPTION 'Product checkpoint original bytes unavailable.'; END IF;
    FOR index_value IN 0..(completed+entered-1) LOOP
        row_value:=CASE WHEN index_value<completed THEN value->'completed'->index_value ELSE value->'current' END;
        phase_value:=phases->index_value;
        IF jsonb_typeof(row_value) IS DISTINCT FROM 'object'
           OR NOT row_value ?& ARRAY['phase','started_at','deadline_at']
           OR row_value-(CASE WHEN index_value<completed
                THEN ARRAY['phase','started_at','deadline_at','completed_at','reference']
                ELSE ARRAY['phase','started_at','deadline_at'] END)<>'{}'::jsonb
           OR row_value->'phase' IS DISTINCT FROM phase_value->'phase'
        THEN RAISE EXCEPTION 'Product checkpoint phase shape differs.'; END IF;
        FOREACH stamp_text IN ARRAY CASE WHEN index_value<completed
            THEN ARRAY['started_at','deadline_at','completed_at'] ELSE ARRAY['started_at','deadline_at'] END LOOP
            IF jsonb_typeof(row_value->stamp_text) IS DISTINCT FROM 'string'
               OR COALESCE(row_value->>stamp_text,'') !~ '(Z|[+]00:00)$'
               OR NOT isfinite((row_value->>stamp_text)::timestamptz)
            THEN RAISE EXCEPTION 'Product checkpoint phase timestamp unavailable.'; END IF;
        END LOOP;
        began:=(row_value->>'started_at')::timestamptz; ends:=(row_value->>'deadline_at')::timestamptz;
        SELECT sum((item->>'seconds')::integer) INTO remaining
            FROM jsonb_array_elements(phases) WITH ORDINALITY s(item,ordinal) WHERE ordinal>index_value;
        IF began<preceding OR (index_value=0 AND began<>j.execution_started_at)
           OR ends<>began+make_interval(secs=>(phase_value->>'seconds')::integer)
           OR began+make_interval(secs=>remaining+(inventory->>'protected_headroom_seconds')::integer)>j.execution_deadline
        THEN RAISE EXCEPTION 'Product checkpoint phase clock or headroom differs.'; END IF;
        IF index_value>=completed THEN CONTINUE; END IF;
        finished:=(row_value->>'completed_at')::timestamptz; reference:=row_value->'reference';
        expected_kind:=CASE row_value->>'phase' WHEN 'research' THEN 'original'
            WHEN 'competition_collection' THEN 'collection' ELSE row_value->>'phase' END;
        IF finished<began OR finished>=ends OR jsonb_typeof(reference) IS DISTINCT FROM 'object'
           OR NOT reference ?& ARRAY['kind','report_id','content_sha256']
           OR reference-ARRAY['kind','report_id','content_sha256','operation_id']<>'{}'::jsonb
           OR jsonb_typeof(reference->'kind') IS DISTINCT FROM 'string'
           OR jsonb_typeof(reference->'report_id') IS DISTINCT FROM 'string'
           OR jsonb_typeof(reference->'content_sha256') IS DISTINCT FROM 'string'
           OR NOT (COALESCE(reference->>'kind','')=expected_kind
                OR (expected_kind='news' AND reference->>'kind'='news_absence'))
           OR reference->>'report_id' IS DISTINCT FROM original->>'report_id'
           OR COALESCE(reference->>'report_id','') !~ '^report-[0-9a-f]{12}$'
           OR COALESCE(reference->>'content_sha256','') !~ '^[0-9a-f]{64}$'
           OR (reference->>'operation_id' IS NOT NULL AND (
                jsonb_typeof(reference->'operation_id')<>'string'
                OR (reference->>'operation_id') !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
                OR (reference->>'operation_id')::uuid='00000000-0000-0000-0000-000000000000'::uuid))
           OR (index_value=0 AND (
                reference->>'content_sha256' IS DISTINCT FROM original->>'content_sha256'
                OR (original->>'bound_at')::timestamptz>finished))
        THEN RAISE EXCEPTION 'Product checkpoint saved reference differs.'; END IF;
        wanted:=CASE row_value->>'phase'
            WHEN 'research' THEN ARRAY['extraction','synthesis']
            WHEN 'competition_collection' THEN ARRAY[]::text[]
            WHEN 'news' THEN ARRAY['news_research','news_review']
            WHEN 'strategy' THEN ARRAY['strategic_synthesis','strategic_review']
            ELSE ARRAY['language'] END;
        allowed:=CASE WHEN reference->>'kind'='news_absence' THEN ARRAY['no_evidence']
            WHEN row_value->>'phase'='translation' THEN ARRAY['settled','native_language']
            ELSE ARRAY['settled'] END;
        IF EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') stage
            WHERE stage->>'stage'=ANY(wanted) AND COALESCE(stage->>'state','')<>ALL(allowed))
        THEN RAISE EXCEPTION 'Product checkpoint completion contradicts its journal.'; END IF;
        -- Root bytes are checked above. Other references are structural only:
        -- source closure, C output/absence seals and model fee fencing remain
        -- the future persistence owner's responsibility, never inferred here.
        preceding:=finished;
    END LOOP;
    RETURN value;
END;
$validate_job_checkpoint$;
"""

READ = """
CREATE FUNCTION gmi.read_product_job_checkpoint(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $read_job_checkpoint$
DECLARE job gmi.product_jobs%ROWTYPE; worker uuid; fence_value bigint;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Product checkpoint owner unavailable.'; END IF;
    worker:=NULLIF(current_setting('app.product_job_worker',true),'')::uuid;
    fence_value:=NULLIF(current_setting('app.product_job_fence',true),'')::bigint;
    IF (worker IS NULL)<>(fence_value IS NULL)
       OR worker='00000000-0000-0000-0000-000000000000'::uuid OR fence_value<1
    THEN RAISE EXCEPTION 'Product checkpoint worker context incomplete.'; END IF;
    IF worker IS NOT NULL THEN
        -- Read context only: policy -> owner -> job, with no global fee lock.
        PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product checkpoint authentication unavailable.'; END IF;
    IF worker IS NULL THEN
        SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    ELSE
        SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
        IF job.request_id IS NULL OR job.worker_id IS DISTINCT FROM worker OR job.fence IS DISTINCT FROM fence_value
        THEN RAISE EXCEPTION 'Product checkpoint worker differs.'; END IF;
    END IF;
    IF job.request_id IS NULL THEN RETURN NULL; END IF;
    IF job.execution_checkpoint_content IS NULL AND job.execution_checkpoint_sha256 IS NULL THEN RETURN NULL; END IF;
    IF job.execution_checkpoint_content IS NULL OR job.execution_checkpoint_sha256 IS NULL
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Product checkpoint retained digest differs.'; END IF;
    PERFORM gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    -- Historical expiry is not a read prohibition. This receipt never grants
    -- dispatch or bypasses a future current lease/session/permission check.
    RETURN job.execution_checkpoint_content;
END;
$read_job_checkpoint$;
"""


def security_statements() -> tuple[str, ...]:
    """Pending installer ACL metadata, never executed by importing this module."""
    return (
        f"REVOKE ALL ON FUNCTION gmi.{INVENTORY_SIGNATURE} FROM PUBLIC",
        f"REVOKE ALL ON FUNCTION gmi.{VALIDATE_SIGNATURE} FROM PUBLIC",
        f"REVOKE ALL ON FUNCTION gmi.{READ_SIGNATURE} FROM PUBLIC",
        f"GRANT EXECUTE ON FUNCTION gmi.{READ_SIGNATURE} TO gmi_authenticated_runtime",
    )
