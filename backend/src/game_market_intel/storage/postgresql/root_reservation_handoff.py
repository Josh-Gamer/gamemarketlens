"""Isolated transfer of an existing, unspent root synthesis reservation."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL in the isolated successor catalog.
# ruff: noqa: E501
ELIGIBLE = """
CREATE FUNCTION gmi.root_reservation_available(j gmi.product_jobs, p_at timestamptz)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $available$
DECLARE result boolean; owner_context text;
BEGIN
    IF p_at IS NULL OR NOT isfinite(p_at) OR j.kind<>'report' OR j.state NOT IN('processing','recovering')
       OR j.cancellation_requested_at IS NOT NULL OR j.closed_at IS NOT NULL OR j.reservation_pending
       OR j.command_content IS NULL OR j.command_sha256<>encode(sha256(j.command_content),'hex')
       OR j.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(j.execution_checkpoint_content),'hex')
       OR j.report_id IS NOT NULL OR j.execution_deadline<=p_at
    THEN RETURN false; END IF;
    owner_context:=COALESCE(current_setting('app.current_user_id',true),'');
    PERFORM set_config('app.current_user_id',j.owner_user_id::text,true);
    SELECT EXISTS(SELECT 1 FROM gmi.product_root_extraction_inputs i
        JOIN gmi.daily_product_operations o ON o.owner_user_id=i.owner_user_id AND o.attempt_id=i.request_id
            AND o.kind='research' AND o.operation_id=i.operation_id
        JOIN gmi.daily_product_attempts a ON (a.owner_user_id,a.attempt_id)=(i.owner_user_id,i.request_id)
        JOIN gmi.automatic_research_plans p ON (p.owner_user_id,p.attempt_id)=(i.owner_user_id,i.request_id)
        JOIN gmi.uniform_research_control u ON u.singleton=1 AND u.enabled AND u.revision=p.policy_revision
        JOIN gmi.uniform_research_policies pol ON pol.revision=u.revision AND pol.policy=p.plan->'policy'
        JOIN gmi.joint_runs r ON (r.owner_user_id,r.run_id)=(i.owner_user_id,i.operation_id)
        JOIN gmi.model_queue q ON (q.owner_user_id,q.operation_id)=(i.owner_user_id,i.operation_id) AND q.kind='research'
        JOIN gmi.research_cost_operations m ON (m.owner_user_id,m.operation_id)=(i.owner_user_id,i.operation_id)
        JOIN gmi.research_cost_control ctl ON ctl.singleton=1 AND ctl.enabled AND ctl.policy=m.policy
        JOIN gmi.model_risk_control risk ON risk.singleton=1 AND risk.enabled AND risk.max_active=ctl.max_active
            AND ctl.active_count BETWEEN 1 AND risk.max_active AND ctl.held_units<=risk.max_held_units
            AND ctl.active_count+(SELECT count(*) FROM gmi.model_risk_isolations z WHERE z.resolved_at IS NULL
                AND z.isolated_at>p_at-interval '60 seconds')<=risk.max_unresolved
        JOIN gmi.research_cost_owners act ON act.owner_user_id=i.owner_user_id AND act.eligible
        JOIN gmi.model_executions e ON (e.owner_user_id,e.operation_id)=(i.owner_user_id,i.operation_id)
            AND e.kind='research' AND e.stage='extraction'
        CROSS JOIN LATERAL (SELECT convert_from(j.command_content,'UTF8')::jsonb->'command' AS cmd,
            convert_from(j.execution_checkpoint_content,'UTF8')::jsonb AS cp) saved
        WHERE (i.owner_user_id,i.request_id)=(j.owner_user_id,j.request_id)
          AND q.state='running' AND q.session_id=j.session_id AND r.session_id=j.session_id
          AND q.credential_digest=j.credential_digest AND r.credential_digest=j.credential_digest
          AND p.plan->>'version'='automatic-research-plan-v7' AND p.plan->'root_cost'=m.policy
          AND p.plan->>'request_sha256'=j.request_sha256 AND a.state->>'request_sha256'=j.request_sha256
          AND a.state#>>'{execution_budget,root_wait}'='root-role-wait-v1'
          AND a.state->>'original' IS NULL AND a.state->>'closed_at' IS NULL
          AND cp#>>'{current,phase}'='research' AND cp#>>'{completed,-1,phase}'='commercial_target'
          AND least(q.deadline,r.deadline,j.execution_deadline,(cp#>>'{current,deadline_at}')::timestamptz)
                >p_at+interval '330 seconds'
          AND act.active_count BETWEEN 1 AND act.max_active
          AND ctl.held_units>=m.synthesis_reserved AND act.held_units>=m.synthesis_reserved
          AND (ctl.limit_units IS NULL OR ctl.spent_units+ctl.assessed_units+ctl.held_units<=ctl.limit_units)
          AND (act.limit_units IS NULL OR act.spent_units+act.assessed_units+act.held_units<=act.limit_units)
          AND (p.plan#>>'{model_plan,expires_at}')::timestamptz>p_at
          AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p.plan#>'{model_plan,source_grants}') g
              WHERE (g->>'expires_at')::timestamptz<=p_at)
          AND NOT m.closed AND NOT m.slot_released AND m.extraction_state IN ('dispatched','settled')
          AND m.synthesis_state='reserved' AND m.synthesis_spent IS NULL AND m.synthesis_reserved BETWEEN 1 AND 235108000
          AND e.remote_status IN('queued','in_progress','completed') AND e.response_id=e.observation->>'response_id'
          AND e.binding=e.observation->'binding' AND e.remote_status=e.observation->>'status'
          AND e.binding->>'request_sha256'=i.request_sha256 AND a.state#>'{stages,0,execution,request}'=e.binding
          AND a.state#>>'{stages,0,state}'=m.extraction_state AND a.state#>'{stages,0,cost_policy}'=m.policy
          AND a.state#>>'{stages,1,stage}'='synthesis' AND a.state#>>'{stages,1,state}'='planned'
          AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(a.state->'stages') WITH ORDINALITY s(v,n)
              WHERE n>1 AND v->>'state' IS DISTINCT FROM 'planned')
          AND NOT EXISTS(SELECT 1 FROM gmi.model_executions s WHERE s.operation_id=i.operation_id AND s.stage='synthesis')
          AND (SELECT count(*) FROM gmi.daily_product_operations d WHERE d.owner_user_id=i.owner_user_id AND d.attempt_id=i.request_id)=1
          AND i.material->>'command_sha256'=j.command_sha256 AND i.material->>'publication_reference' ~ '^[0-9a-f]{64}$'
          AND (i.material ? 'publication_sources' OR cmd->>'steam_projection_sha256' IS NOT NULL
              OR EXISTS(SELECT 1 FROM gmi.automatic_reports parent
              JOIN gmi.automatic_report_artifacts f USING(owner_user_id,report_id) WHERE parent.owner_user_id=i.owner_user_id
              AND parent.report_id=cmd#>>'{parent,report_id}' AND parent.lifecycle_state='active'
              AND parent.regeneration_descriptor->'scope'=cmd#>'{identity,scope}' AND f.artifact_kind='json'
              AND f.sha256=cmd#>>'{parent,original_sha256}'))
          AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(i.material->'outcomes') s WHERE s->>'disposition'='acquired'
              AND NOT EXISTS(SELECT 1 FROM gmi.joint_source_grants g WHERE g.owner_user_id=i.owner_user_id
                AND g.scope_sha256=r.scope_sha256 AND g.grant_id::text=s->>'use_grant_reference' AND NOT g.revoked
                AND g.starts_at<=p_at AND g.ends_at>p_at AND g.provider=CASE WHEN s->>'stream' IN('steam_store','steam_reviews')
                THEN 'steam' ELSE s->>'stream' END))
          AND EXISTS(SELECT 1 FROM gmi.private_research_members member WHERE member.owner_user_id=i.owner_user_id
                        AND gmi.private_research_member(member.owner_user_id,member.trial_id))
    ) INTO result;
    PERFORM set_config('app.current_user_id',owner_context,true);
    IF result THEN RETURN gmi.product_job_authorization_state(j,true)='authorized'; END IF;
    RETURN false;
END;
$available$;
"""

PARK = """
CREATE FUNCTION gmi.park_root_reservation(p_owner uuid,p_request uuid,p_operation uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $park$
DECLARE j gmi.product_jobs%ROWTYPE;
BEGIN
    IF p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid OR
       gmi.require_product_job_model_phase(p_owner,p_request,'research') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product root authority unavailable.'; END IF;
    SELECT * INTO STRICT j FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF NOT gmi.root_reservation_available(j,clock_timestamp()) THEN RETURN false; END IF;
    UPDATE gmi.product_root_extraction_inputs SET parked_fence=j.fence
        WHERE owner_user_id=p_owner AND request_id=p_request AND operation_id=p_operation AND parked_fence IS NULL;
    RETURN FOUND;
END;
$park$;
"""


def operation(body: str) -> str:
    hook = (
        "    -- Keep the canonical lock order and the original operation/usage ledger."
    )
    # require_product_job_operation has already authenticated this exact worker,
    # locked the owner and job, and checked the lease. The parked worker gives
    # up execution even for the unexpired remainder of its own lease.
    return replace_once(
        body,
        hook,
        """    IF p_action IN('close','dispatch','settle') AND EXISTS(
        SELECT 1 FROM gmi.product_root_extraction_inputs i JOIN gmi.product_jobs j USING(owner_user_id,request_id)
        WHERE i.owner_user_id=p_owner AND i.operation_id=p_operation AND i.parked_fence IS NOT NULL
          AND (j.fence<=i.parked_fence OR (p_action='dispatch' AND
            (p_stage IS DISTINCT FROM 'synthesis' OR NOT gmi.root_reservation_available(j,clock_timestamp())))))
    THEN RAISE EXCEPTION 'Original reservation unavailable for this worker or stage.'; END IF;
"""
        + hook,
    )


def reconcile(body: str) -> str:
    hook = "    -- An empty maintenance pass needs no global fee or queue-control lock."
    body = replace_once(
        body,
        hook,
        """    UPDATE gmi.product_root_extraction_inputs i SET material='{}'::jsonb
    FROM gmi.product_jobs j, gmi.joint_runs r
    WHERE (j.owner_user_id,j.request_id)=(i.owner_user_id,i.request_id) AND r.run_id=i.operation_id
      AND i.material ? 'publication_sources' AND (j.cancellation_requested_at IS NOT NULL
        OR least(j.execution_deadline,r.deadline)<=clock_timestamp()
        OR EXISTS(SELECT 1 FROM jsonb_array_elements(i.material->'outcomes') o JOIN gmi.joint_source_grants g
            ON g.owner_user_id=i.owner_user_id AND g.grant_id::text=o->>'use_grant_reference'
            WHERE o->>'disposition'='acquired' AND (g.revoked OR g.ends_at<=clock_timestamp())));
    IF EXISTS(SELECT 1 FROM gmi.product_root_extraction_inputs i
        JOIN gmi.product_jobs j USING(owner_user_id,request_id) JOIN gmi.research_cost_operations m
            ON (m.operation_id,m.owner_user_id)=(i.operation_id,i.owner_user_id)
        WHERE i.parked_fence IS NOT NULL AND m.synthesis_state='reserved' AND NOT m.closed)
    THEN
        PERFORM pg_advisory_xact_lock(18413,14);
        PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
        PERFORM gmi.reap_model_queue();
    END IF;
"""
        + hook,
    )
    hook = "            chosen:='recovering';"
    return replace_once(
        body,
        hook,
        """            IF job.lease_expires_at<=stamp AND gmi.root_reservation_available(job,stamp) THEN
                UPDATE gmi.product_root_extraction_inputs SET parked_fence=job.fence
                    WHERE owner_user_id=job.owner_user_id AND request_id=job.request_id AND parked_fence IS NULL;
            END IF;
"""
        + hook,
    )


def cancel(body: str) -> str:
    hook = "    RETURN gmi.product_job_public(updated);"
    return replace_once(
        body,
        hook,
        """    IF updated.cancellation_requested_at IS NOT NULL AND EXISTS(
        SELECT 1 FROM gmi.product_root_extraction_inputs i WHERE i.owner_user_id=p_owner
            AND i.request_id=p_request AND i.parked_fence IS NOT NULL)
    THEN PERFORM gmi.reap_model_queue(); END IF;
"""
        + hook,
    )


def resume(body: str) -> str:
    active = """(EXISTS(SELECT 1 FROM gmi.product_root_extraction_inputs i
          WHERE (i.owner_user_id,i.request_id)=(j.owner_user_id,j.request_id)
            AND i.parked_fence IS NOT NULL AND (j.state='recovering' OR j.fence>i.parked_fence))
          AND gmi.root_reservation_available(j,stamp))"""
    fence = "OR NOT gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)"
    body = replace_once(
        body,
        fence,
        f"OR (NOT gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id) AND NOT {active})",
    )
    anchor = "AND (NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state' IS DISTINCT FROM 'planned')"
    return replace_once(
        body,
        anchor,
        f"""AND ({active} OR
                NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state' IS DISTINCT FROM 'planned')""",
    )


def reap(body: str) -> str:
    old = "WHERE q.state IN ('waiting','ready','running') AND q.deadline<=clock_timestamp()"
    return replace_once(
        body,
        old,
        """WHERE q.state IN ('waiting','ready','running') AND (q.deadline<=clock_timestamp()
            OR (q.kind='research' AND q.state='running' AND EXISTS(SELECT 1 FROM gmi.product_root_extraction_inputs i
                JOIN gmi.product_jobs j USING(owner_user_id,request_id) JOIN gmi.research_cost_operations m
                    ON m.operation_id=i.operation_id AND m.owner_user_id=i.owner_user_id
                WHERE i.operation_id=q.operation_id AND i.parked_fence IS NOT NULL AND m.synthesis_state='reserved'
                  AND NOT gmi.root_reservation_available(j,clock_timestamp()))))""",
    )
