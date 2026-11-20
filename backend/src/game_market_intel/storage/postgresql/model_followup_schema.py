"""Prospective, one-shot provider recovery and seven-day accounting receipts."""

# Reviewed SQL with fixed names, installed only by the successor migration.
# ruff: noqa: E501

TABLES = (
    "model_followup_control",
    "model_followup_changes",
    "model_followups",
    "model_followup_reads",
)

DDL = """
CREATE TABLE gmi.model_followup_control (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    enabled_from timestamptz CHECK(isfinite(enabled_from)),
    enabled boolean NOT NULL DEFAULT false,
    CHECK(NOT enabled OR enabled_from IS NOT NULL)
);
INSERT INTO gmi.model_followup_control(singleton) VALUES(1);
CREATE TABLE gmi.model_followup_changes (
    request_id uuid PRIMARY KEY CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    prior_enabled boolean NOT NULL, enabled boolean NOT NULL CHECK(prior_enabled<>enabled),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(changed_at))
);
CREATE TABLE gmi.model_followups (
    case_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind text NOT NULL, operation_id uuid NOT NULL, stage text NOT NULL,
    owner_user_id uuid NOT NULL, attempt_id uuid NOT NULL,
    original_units bigint NOT NULL CHECK(original_units BETWEEN 1 AND 4500000000000000),
    opened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    state text NOT NULL CHECK(state IN ('inspect','confirm','manual','overdue',
        'settled','assessed','financial_exception')),
    assignee uuid REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    reason text CHECK(reason IN ('missing_response_id','identity_conflict','unknown_risk_bound',
        'check_interrupted','release_evidence_missing','usage_missing','response_pending','lookup_unavailable','awaiting_receipt')),
    manual_at timestamptz, due_at timestamptz, escalated_at timestamptz,
    exception_at timestamptz, review_due_at timestamptz,
    cancel_lease uuid UNIQUE,
    cancelled_intent_at timestamptz,
    cancel_observation_sha256 text CHECK(cancel_observation_sha256 ~ '^[0-9a-f]{64}$'),
    scope_matched boolean NOT NULL DEFAULT false, conflict boolean NOT NULL DEFAULT false,
    assessed_at timestamptz, settled_at timestamptz,
    UNIQUE(kind,operation_id,stage),
    UNIQUE(case_id,kind,operation_id,stage,owner_user_id),
    FOREIGN KEY(kind,operation_id,stage) REFERENCES gmi.model_recovery_jobs(kind,operation_id,stage),
    FOREIGN KEY(owner_user_id,attempt_id) REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id),
    CHECK((cancel_lease IS NULL)=(cancelled_intent_at IS NULL) AND
        (cancel_lease IS NULL)=(cancel_observation_sha256 IS NULL)),
    CHECK((manual_at IS NULL)=(due_at IS NULL)),
    CHECK(due_at IS NULL OR due_at=manual_at+interval '24 hours'),
    CHECK(escalated_at IS NULL OR (due_at IS NOT NULL AND escalated_at>=due_at)),
    CHECK(assessed_at IS NULL OR (escalated_at IS NOT NULL AND assessed_at>=escalated_at+interval '168 hours')),
    CHECK((state='settled')=(settled_at IS NOT NULL)),
    CHECK((exception_at IS NULL)=(review_due_at IS NULL)),
    CHECK(review_due_at IS NULL OR review_due_at>=exception_at),
    CHECK(state<>'financial_exception' OR (exception_at IS NOT NULL AND reason IS NOT NULL)),
    CHECK(state<>'assessed' OR assessed_at IS NOT NULL)
);
CREATE INDEX model_followup_pending ON gmi.model_followups(state,due_at,escalated_at,opened_at)
    WHERE state IN ('inspect','confirm','manual','overdue');
CREATE TABLE gmi.model_followup_reads (
    case_id uuid NOT NULL REFERENCES gmi.model_followups(case_id),
    action text NOT NULL CHECK(action IN ('inspect','confirm','final_read')),
    lease_id uuid NOT NULL UNIQUE, issued_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK(expires_at=issued_at+interval '60 seconds'),
    result jsonb CHECK(jsonb_typeof(result)='object' AND octet_length(result::text)<=16384),
    finished_at timestamptz CHECK(finished_at>=issued_at),
    PRIMARY KEY(case_id,action),
    CHECK((result IS NULL)=(finished_at IS NULL))
);
ALTER TABLE gmi.model_cost_recoveries ADD COLUMN assessed_case_id uuid,
    ADD CONSTRAINT model_cost_recoveries_assessment_fk FOREIGN KEY
       (assessed_case_id,kind,operation_id,stage,owner_user_id) REFERENCES gmi.model_followups
       (case_id,kind,operation_id,stage,owner_user_id) ON DELETE RESTRICT,
    DROP CONSTRAINT model_cost_recoveries_zero_release_evidence;
ALTER TABLE gmi.model_cost_recoveries ADD CONSTRAINT model_cost_recoveries_zero_release_evidence
    CHECK((released_units>0 AND assessed_case_id IS NULL) OR
        (released_units=0 AND num_nonnulls(historical_risk_revision,assessed_case_id)=1));
"""

# Match both independent product records and exactly one immutable stage.
# A released model slot by itself cannot authorize a remote cancellation.
SCOPE = """
CREATE FUNCTION gmi.model_followup_scope(p_kind text,p_operation uuid,p_stage text)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $scope$
SELECT jsonb_build_object('owner_user_id',r.owner_user_id,'product_request_id',o.attempt_id,
    'kind',r.kind,'binding',e.binding,'policy',s.charge->'cost_policy',
    'response_id',e.response_id,'original_units',r.held_units,
    'checks_complete',r.attempts=4 AND history.finished=4,'attempt',r.attempts,
    'release_verified',custody.verified,
    'product_ended',custody.verified AND j.closed_at IS NOT NULL AND a.state->>'closed_at' IS NOT NULL
        AND j.worker_id IS NULL AND j.lease_expires_at IS NULL,
    'matched',s.charge->'cost_policy'=CASE WHEN o.kind='strategy' THEN item.value#>'{plan,cost}' ELSE item.value->'policy' END
        AND s.charge#>'{execution,request}'=e.binding
        AND e.binding->>'operation_id'=r.operation_id::text
        AND e.binding->>'stage'=r.stage AND e.binding->>'model'=s.charge#>>'{cost_policy,model}'
        AND s.charge->>'state' IN ('uncertain','unconfirmed')
        AND (s.charge->>'reserved_units')::bigint=r.held_units
        AND r.held_units=(s.charge#>>'{cost_policy,input_ceiling}')::bigint*(s.charge#>>'{cost_policy,input_rate}')::bigint+
            (s.charge->'cost_policy'->>(r.stage || '_output'))::bigint*(s.charge#>>'{cost_policy,output_rate}')::bigint
        AND item.value->>'slot_released'='true'
        AND NOT history.identity_conflict
        AND item.value->>'owner_user_id'=r.owner_user_id::text
        AND e.response_id IS NOT NULL)
FROM gmi.model_recovery_jobs r
JOIN gmi.daily_product_operations o USING(kind,operation_id,owner_user_id)
JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
JOIN gmi.product_jobs j ON j.owner_user_id=a.owner_user_id AND j.request_id=a.attempt_id
LEFT JOIN gmi.model_executions e ON (e.kind,e.operation_id,e.stage,e.owner_user_id)=
    (r.kind,r.operation_id,r.stage,r.owner_user_id)
CROSS JOIN LATERAL (
    SELECT count(*) FILTER (WHERE c.finished_at IS NOT NULL AND c.result->>'result' IN
        ('pending','terminal_usage_missing','not_found','transport_unavailable','invalid_response')) AS finished,
        coalesce(bool_or(c.result->>'result'='binding_mismatch'),false) AS identity_conflict
    FROM gmi.model_recovery_checks c
    WHERE (c.kind,c.operation_id,c.stage)=(r.kind,r.operation_id,r.stage)
) history
CROSS JOIN LATERAL (
    SELECT EXISTS(
        SELECT 1 FROM gmi.model_risk_isolations i
        WHERE (i.kind,i.operation_id,i.owner_user_id)=(r.kind,r.operation_id,r.owner_user_id)
          AND r.stage=ANY(i.stages) AND i.held_units>=r.held_units
          AND (i.resolved_at IS NULL OR e.remote_status IN ('completed','failed','incomplete','cancelled'))
    ) OR EXISTS(
        SELECT 1 FROM gmi.model_execution_releases t,
            LATERAL jsonb_array_elements(t.terminal_evidence) witness
        WHERE (t.kind,t.operation_id,t.owner_user_id)=(r.kind,r.operation_id,r.owner_user_id)
          AND witness->'binding'=e.binding AND witness->>'response_id'=e.response_id
          AND witness->>'status'=e.remote_status AND e.remote_status IN ('completed','failed','incomplete','cancelled')
    ) AS verified
) custody
CROSS JOIN LATERAL (SELECT gmi.inspect_model_cost_recovery(r.kind,r.operation_id)->'state' AS value) item
LEFT JOIN LATERAL (
    SELECT CASE WHEN count(*)=1 THEN (jsonb_agg(value)->0) END charge
    FROM jsonb_array_elements(a.state->'stages')
    WHERE value#>>'{execution,kind}'=r.kind AND value#>'{execution,request}'=e.binding
) s ON true
WHERE (r.kind,r.operation_id,r.stage)=(p_kind,p_operation,p_stage)
$scope$;
"""
