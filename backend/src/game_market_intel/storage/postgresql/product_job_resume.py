"""Conservative continuation from a saved original under the same product plan.

No new attempt, execution clock, cost reservation or source/model retry is issued.
An unresolved operation or missing saved stage stays with bounded recovery.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed fixed SQL, never request-built identifiers.
# ruff: noqa: E501
PLAN_SESSION_SIGNATURE = "product_job_plan_session(gmi.automatic_research_plans)"
PLAN_SESSION = """
CREATE FUNCTION gmi.product_job_plan_session(execution gmi.automatic_research_plans)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_plan_session$
DECLARE job gmi.product_jobs%ROWTYPE;
BEGIN
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=execution.owner_user_id AND request_id=execution.attempt_id;
    IF job.request_id IS NULL THEN
        -- Non-queue execution retains its original exact session proof.
        RETURN execution.session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
            AND execution.credential_digest=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
            AND execution.session_policy=NULLIF(current_setting('app.password_policy_version',true),'');
    END IF;
    -- Explicit reauthorization changes only the task proof, never the historical
    -- plan/session, paid operation, source receipt, clock or invocation budget.
    IF job.kind<>'report' OR job.request_sha256 IS DISTINCT FROM execution.request_sha256
       OR job.execution_started_at IS DISTINCT FROM execution.created_at
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_attempts a
            WHERE a.owner_user_id=job.owner_user_id AND a.attempt_id=job.request_id
                AND a.state->>'closed_at' IS NULL
                AND a.state->>'request_sha256'=job.request_sha256
                AND a.created_at=job.execution_started_at
                AND gmi.daily_product_deadline(a.state)=job.execution_deadline)
    THEN RETURN false; END IF;
    RETURN gmi.require_product_job_lease(job,true);
END;
$job_plan_session$;
"""

PLAN_SESSION_HOOKS = (
    ("automatic_strategy_allowed(uuid,text,uuid,jsonb)", "execution", False, 8),
    ("automatic_original_allowed(uuid,text,uuid,jsonb)", "e", False, 12),
    (
        "register_automatic_collection(uuid,uuid,uuid,bytea,jsonb,bytea,bytea)",
        "execution",
        True,
        7,
    ),
    (
        "register_automatic_original(uuid,uuid,uuid,bytea,bytea,jsonb)",
        "execution",
        True,
        7,
    ),
)


def plan_session_body(previous: str, alias: str, negative: bool, indent: int) -> str:
    """Replace only an exact session triple; all other plan/fee guards remain."""
    lead = " " * indent
    join = "OR" if negative else "AND"
    compare = " IS DISTINCT FROM " if negative else "="
    names = ("session_id", "credential_digest", "session_policy")
    values = (
        "NULLIF(current_setting('app.password_session_id',true),'')::uuid",
        "decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')",
        "NULLIF(current_setting('app.password_policy_version',true),'')",
    )
    old = "\n".join(
        f"{lead}{join} {alias}.{name}{compare}{value}"
        for name, value in zip(names, values, strict=True)
    )
    predicate = f"gmi.product_job_plan_session({alias})"
    if negative:
        predicate += " IS DISTINCT FROM true"
    return replace_once(previous, old, f"{lead}{join} {predicate}")


COLLECTION_SIGNATURE = "product_job_collection_checkpoint(gmi.product_jobs)"
EXTENSION_SIGNATURE = "product_job_extension_resumable(gmi.product_jobs)"
ELIGIBLE_SIGNATURE = "product_job_resumable(gmi.product_jobs)"
SIGNATURE = "resume_product_job(uuid,uuid,uuid,bigint)"
INSPECTION_SIGNATURE = (
    "competition_collection_command(uuid,text,uuid,text,text,text,jsonb,bytea)"
)

COLLECTION = """
CREATE FUNCTION gmi.product_job_collection_checkpoint(j gmi.product_jobs)
RETURNS uuid LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_collection_checkpoint$
DECLARE result uuid;
BEGIN
    -- A saved, closed collection can feed the still-unused model stages. No
    -- collecting/unknown call is retried and no old session metadata is changed.
    IF j.kind NOT IN('report','strategy') OR j.closed_at IS NOT NULL OR j.execution_deadline<=clock_timestamp()
       OR j.cancellation_requested_at IS NOT NULL
       OR (SELECT count(*) FROM gmi.daily_product_operations
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='strategy')<>1
       OR (SELECT count(*) FROM gmi.competition_collection_runs
            WHERE owner_user_id=j.owner_user_id AND product_attempt_id=j.request_id)<>1
    THEN RETURN NULL; END IF;
    IF j.kind='strategy' THEN
        SELECT r.run_id INTO result FROM gmi.competition_collection_runs r
            JOIN gmi.daily_product_operations o ON o.owner_user_id=r.owner_user_id
                AND o.attempt_id=r.product_attempt_id AND o.operation_id=r.run_id AND o.kind='strategy'
            JOIN gmi.daily_product_attempts a ON a.owner_user_id=r.owner_user_id AND a.attempt_id=r.product_attempt_id
            JOIN gmi.competition_collection_artifacts b ON b.owner_user_id=r.owner_user_id AND b.run_id=r.run_id
            JOIN gmi.competition_collection_control c ON c.owner_user_id=r.owner_user_id AND c.enabled AND c.plan=r.plan
            JOIN gmi.strategy_control m ON m.owner_user_id=r.owner_user_id AND m.enabled AND m.plan=r.plan->'model_plan'
            WHERE r.owner_user_id=j.owner_user_id AND r.product_attempt_id=j.request_id
                AND r.product_request_sha256=j.request_sha256 AND a.state->>'kind'='strategy'
                AND a.state->>'request_sha256'=j.request_sha256 AND a.state->>'closed_at' IS NULL
                AND r.state='collected' AND r.closed_at IS NOT NULL
                AND r.report_id=a.state#>>'{original,report_id}'
                AND r.original_sha256=a.state#>>'{original,content_sha256}'
                AND r.bundle_sha256=b.sha256 AND b.sha256=encode(sha256(b.content),'hex')
                AND (b.retention_until IS NULL OR b.retention_until>clock_timestamp())
                AND (r.plan#>>'{model_plan,expires_at}')::timestamptz>clock_timestamp()
                AND NOT gmi.competition_receipts_unresolved(r.collection_receipts)
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(r.collection_receipts) x
                    WHERE x->>'state' NOT IN('settled','released'));
        -- Python revalidates the exact request binding, all current source uses
        -- and saved originals before it may enter either untouched model stage.
        RETURN result;
    END IF;
    SELECT r.run_id INTO result FROM gmi.competition_collection_runs r
        JOIN gmi.daily_product_operations o ON o.owner_user_id=r.owner_user_id
            AND o.attempt_id=r.product_attempt_id AND o.operation_id=r.run_id AND o.kind='strategy'
        JOIN gmi.automatic_research_plans p ON p.owner_user_id=r.owner_user_id AND p.attempt_id=r.product_attempt_id
        JOIN gmi.automatic_collection_targets t ON t.owner_user_id=r.owner_user_id AND t.run_id=r.run_id
        JOIN gmi.automatic_collection_candidates c ON c.owner_user_id=r.owner_user_id AND c.run_id=r.run_id
        JOIN gmi.competition_collection_artifacts b ON b.owner_user_id=r.owner_user_id AND b.run_id=r.run_id
        JOIN gmi.daily_product_attempts a ON a.owner_user_id=r.owner_user_id AND a.attempt_id=r.product_attempt_id
        WHERE r.owner_user_id=j.owner_user_id AND r.product_attempt_id=j.request_id
            AND r.product_request_sha256=j.request_sha256 AND p.request_sha256=j.request_sha256
            AND r.state='collected' AND r.closed_at IS NOT NULL
            AND r.report_id=a.state#>>'{original,report_id}'
            AND r.original_sha256=a.state#>>'{original,content_sha256}'
            AND t.attempt_id=j.request_id AND t.sha256=encode(sha256(t.content),'hex')
            AND t.binding->>'execution_sha256'=p.sha256 AND t.binding->>'phase'='target'
            AND t.binding->>'original_report_id'=r.report_id AND t.binding->>'original_sha256'=r.original_sha256
            AND c.parent_sha256=t.sha256 AND c.sha256=encode(sha256(c.content),'hex')
            AND c.binding->>'phase'='candidates' AND c.binding->>'execution_sha256'=p.sha256
            AND c.binding->>'original_report_id'=r.report_id AND c.binding->>'original_sha256'=r.original_sha256
            AND c.binding->'plan'=r.plan AND c.sha256=r.binding_sha256
            AND r.plan->'model_plan'=p.plan->'model_plan'
            AND r.bundle_sha256=b.sha256 AND b.sha256=encode(sha256(b.content),'hex')
            AND (b.retention_until IS NULL OR b.retention_until>clock_timestamp())
            AND NOT gmi.competition_receipts_unresolved(r.collection_receipts)
            AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(r.collection_receipts) x
                WHERE x->>'state' NOT IN('settled','released'));
    RETURN result;
END;
$job_collection_checkpoint$;
"""

EXTENSION = """
CREATE FUNCTION gmi.product_job_extension_resumable(j gmi.product_jobs)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_extension_resumable$
DECLARE a jsonb; command jsonb; stages jsonb; original jsonb; selected_report text; selected_hash text;
BEGIN
    -- Settled extensions only publish saved outputs. A closed source checkpoint
    -- may feed two untouched strategy stages under the same current authority.
    -- Neither path retries a dispatched stage or extends the execution clock.
    IF j.kind NOT IN('translation','strategy') OR j.closed_at IS NOT NULL
       OR j.execution_started_at IS NULL OR j.execution_deadline<=clock_timestamp()
       OR j.cancellation_requested_at IS NOT NULL OR j.reservation_pending
       OR j.command_content IS NULL OR j.quote_content IS NULL
       OR NOT gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE owner_user_id=j.owner_user_id AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
            WHERE m.owner_user_id=j.owner_user_id AND gmi.private_research_member(m.owner_user_id,m.trial_id))
    THEN RETURN false; END IF;
    SELECT state INTO a FROM gmi.daily_product_attempts
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    IF a IS NULL OR a->>'closed_at' IS NOT NULL OR a->>'kind' IS DISTINCT FROM j.kind
       OR a->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR (a->>'created_at')::timestamptz IS DISTINCT FROM j.execution_started_at
       OR gmi.daily_product_deadline(a) IS DISTINCT FROM j.execution_deadline
       OR jsonb_typeof(a->'original') IS DISTINCT FROM 'object'
       OR jsonb_typeof(a->'stages') IS DISTINCT FROM 'array'
    THEN RETURN false; END IF;
    command:=convert_from(j.command_content,'UTF8')::jsonb;
    stages:=a->'stages'; original:=a->'original';
    IF j.kind='translation' THEN
        selected_report:=command#>>'{command,report_id}';
        selected_hash:=command#>>'{command,original_sha256}';
        IF jsonb_array_length(stages)<>1
           OR stages#>>'{0,stage}' IS DISTINCT FROM 'language'
           OR COALESCE(stages#>>'{0,state}','') NOT IN('settled','native_language')
        THEN RETURN false; END IF;
    ELSE
        selected_report:=command#>>'{command,request,selections,0,report_id}';
        selected_hash:=command#>>'{command,request,selections,0,original_sha256}';
        IF jsonb_array_length(stages)<>2
           OR (SELECT count(DISTINCT s->>'stage') FROM jsonb_array_elements(stages) s
                WHERE s->>'stage' IN('strategic_synthesis','strategic_review'))<>2
           OR NOT (
                NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state'<>'settled')
                OR (NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state'<>'planned')
                    AND gmi.product_job_collection_checkpoint(j) IS NOT NULL
                    AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                        JOIN gmi.strategy_attempts s ON s.owner_user_id=o.owner_user_id AND s.run_id=o.operation_id
                        WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='strategy')))
        THEN RETURN false; END IF;
    END IF;
    RETURN COALESCE(selected_report IS NOT NULL AND selected_hash IS NOT NULL
        AND original->>'report_id'=selected_report AND original->>'content_sha256'=selected_hash
        AND (j.report_id IS NULL OR j.report_id=selected_report),false);
    -- Canonical saved-byte, semantic, revision and fee validation remains in
    -- OwnedProductCompletionService, before it can commit a success receipt.
END;
$job_extension_resumable$;
"""

ELIGIBLE = """
CREATE FUNCTION gmi.product_job_resumable(j gmi.product_jobs)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_resumable$
DECLARE a jsonb; plan jsonb; command jsonb; original jsonb; stages jsonb;
    strategy_planned boolean; language_planned boolean; stamp timestamptz:=clock_timestamp();
    owner_context text; original_missing boolean;
BEGIN
    IF j.kind IN('translation','strategy') THEN
        RETURN gmi.product_job_extension_resumable(j);
    END IF;
    IF j.kind<>'report' OR j.closed_at IS NOT NULL OR j.execution_started_at IS NULL
       OR j.execution_deadline<=stamp OR j.cancellation_requested_at IS NOT NULL
       OR j.reservation_pending OR j.command_content IS NULL OR j.quote_content IS NULL
    THEN RETURN false; END IF;
    SELECT state INTO a FROM gmi.daily_product_attempts
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT p.plan INTO plan FROM gmi.automatic_research_plans p
        JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=p.policy_revision
        JOIN gmi.uniform_research_policies u ON u.revision=c.revision AND u.policy=p.plan->'policy'
        WHERE p.owner_user_id=j.owner_user_id AND p.attempt_id=j.request_id;
    IF a IS NULL OR plan IS NULL OR a->>'closed_at' IS NOT NULL
       OR a->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR (a->>'created_at')::timestamptz IS DISTINCT FROM j.execution_started_at
       OR gmi.daily_product_deadline(a) IS DISTINCT FROM j.execution_deadline
       OR plan->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR (plan->>'created_at')::timestamptz IS DISTINCT FROM j.execution_started_at
       OR (plan#>>'{model_plan,expires_at}')::timestamptz<=stamp
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(plan#>'{model_plan,source_grants}') g
            WHERE (g->>'expires_at')::timestamptz<=stamp)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control c WHERE singleton=1 AND enabled
            AND c.policy=plan->'root_cost')
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=j.owner_user_id AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
            WHERE m.owner_user_id=j.owner_user_id AND gmi.private_research_member(m.owner_user_id,m.trial_id))
       OR NOT gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)
    THEN RETURN false; END IF;
    stages:=a->'stages'; original:=a->'original';
    command:=convert_from(j.command_content,'UTF8')::jsonb;
    -- The background worker has no request owner. Existing report RLS stays
    -- intact; scope only this read to the stored task owner and restore it.
    owner_context:=COALESCE(current_setting('app.current_user_id',true),'');
    PERFORM set_config('app.current_user_id',j.owner_user_id::text,true);
    BEGIN
        SELECT NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
            JOIN gmi.automatic_report_artifacts f USING(owner_user_id,report_id)
            WHERE r.owner_user_id=j.owner_user_id AND r.report_id=original->>'report_id'
                AND r.lifecycle_state='active' AND r.report_family='joint_game_evidence'
                AND r.safe_operation_metadata->>'manifest_id'=command#>>'{command,identity,manifest_id}'
                AND r.regeneration_descriptor->'scope'=command#>'{command,identity,scope}'
                AND f.artifact_kind='json' AND f.sha256=original->>'content_sha256'
                AND f.sha256=encode(sha256(f.content),'hex') AND f.byte_count=octet_length(f.content)
                AND EXISTS(SELECT 1 FROM gmi.automatic_report_artifacts m
                    WHERE m.owner_user_id=r.owner_user_id AND m.report_id=r.report_id
                        AND m.artifact_kind='markdown' AND m.sha256=encode(sha256(m.content),'hex')
                        AND m.byte_count=octet_length(m.content))
                AND EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                    WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id
                        AND o.kind='research' AND o.operation_id::text=r.safe_operation_metadata->>'run_id')) INTO original_missing;
    EXCEPTION WHEN OTHERS THEN
        PERFORM set_config('app.current_user_id',owner_context,true);
        RAISE;
    END;
    PERFORM set_config('app.current_user_id',owner_context,true);
    IF jsonb_typeof(original) IS DISTINCT FROM 'object'
       OR jsonb_typeof(stages) IS DISTINCT FROM 'array'
       OR jsonb_array_length(stages) NOT BETWEEN 4 AND 5
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s
            WHERE s->>'state' NOT IN('planned','settled','native_language'))
       OR (SELECT count(*) FROM jsonb_array_elements(stages) s
            WHERE s->>'stage' IN('extraction','synthesis') AND s->>'state'='settled')<>2
       OR (SELECT count(DISTINCT s->>'state') FROM jsonb_array_elements(stages) s
            WHERE s->>'stage' IN('strategic_synthesis','strategic_review'))<>1
       OR (j.report_id IS NOT NULL AND j.report_id IS DISTINCT FROM original->>'report_id')
       OR original_missing
    THEN RETURN false; END IF;
    SELECT bool_or(s->>'stage'='strategic_synthesis' AND s->>'state'='planned'),
        bool_or(s->>'stage'='language' AND s->>'state'='planned')
        INTO strategy_planned,language_planned FROM jsonb_array_elements(stages) s;
    -- Before claiming, no partially executed strategic model may be retried.
    IF strategy_planned AND EXISTS(SELECT 1 FROM gmi.daily_product_operations o
        JOIN gmi.strategy_attempts s ON s.owner_user_id=o.owner_user_id AND s.run_id=o.operation_id
        WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='strategy')
    THEN RETURN false; END IF;
    -- Only a fully committed collection may continue without reacquisition.
    IF strategy_planned AND gmi.product_job_collection_checkpoint(j) IS NULL AND (
        EXISTS(SELECT 1 FROM gmi.competition_collection_runs r
            WHERE r.owner_user_id=j.owner_user_id AND r.product_attempt_id=j.request_id)
        OR EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='strategy'))
       OR language_planned AND EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='translation')
       OR plan->>'translation_cost' IS NOT NULL AND NOT EXISTS(
            SELECT 1 FROM gmi.report_translation_control c WHERE singleton=1 AND enabled
                AND c.policy=plan->'translation_cost')
    THEN RETURN false; END IF;
    RETURN true;
END;
$job_resumable$;
"""

RESUME = """
CREATE FUNCTION gmi.resume_product_job(p_owner uuid,p_request uuid,p_worker uuid,p_fence bigint)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_resume$
DECLARE job gmi.product_jobs%ROWTYPE; a jsonb;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_worker IS NULL OR p_fence IS NULL
       OR p_fence<1 OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product continuation access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.request_id IS NULL OR job.state<>'processing'
       OR job.worker_id IS DISTINCT FROM p_worker OR job.fence IS DISTINCT FROM p_fence
       OR job.lease_expires_at<=clock_timestamp() OR NOT gmi.product_job_resumable(job)
       OR job.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR job.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR job.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR job.session_deadline IS DISTINCT FROM NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
    THEN RAISE EXCEPTION 'Saved product checkpoint is unavailable.'; END IF;
    SELECT state INTO a FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    RETURN jsonb_build_object('started',true,'replayed',true,
        'job',gmi.product_job_public(job),'attempt',a,
        'collection_run_id',CASE WHEN EXISTS(SELECT 1 FROM jsonb_array_elements(a->'stages') s
            WHERE s->>'stage'='strategic_synthesis' AND s->>'state'='planned')
            THEN gmi.product_job_collection_checkpoint(job) END);
END;
$job_resume$;
"""


def inspection_body(predecessor: str) -> str:
    """Allow only a fenced successor to inspect its fully saved collection.

    The original source session and receipts remain immutable. Fresh source
    dispatch and all non-queue readers keep the existing session checks.
    Resume eligibility is checked before claiming; after the successor acquires
    its model permit, its operations are deliberately no longer all fenced.
    Inspection instead requires the exact saved source and current task lease.
    """
    session = """       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')"""
    guarded = """       OR ((item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
         OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
         OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),''))
         AND NOT COALESCE(p_action='inspect' AND EXISTS(
             SELECT 1 FROM gmi.product_jobs j WHERE j.owner_user_id=p_owner
                 AND j.request_id=item.product_attempt_id AND j.state='processing'
                 AND gmi.product_job_collection_checkpoint(j)=p_run
                 AND gmi.require_product_job_lease(j,true)),false))"""
    return replace_once(predecessor, session, guarded)
