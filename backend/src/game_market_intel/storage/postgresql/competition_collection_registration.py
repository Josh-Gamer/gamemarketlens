"""Candidate operator authority and session-bound source registration.

No source or model dispatch occurs. The SC30 product deadline is retained until
the separately versioned B product envelope is wired; oversized work is refused.
"""

# Reviewed candidate SQL; not installed by current migrations/runtime.
# ruff: noqa: E501
TABLES = ("competition_collection_control", "competition_collection_control_events")
CONFIGURE_SIGNATURE = "configure_competition_collection(uuid,jsonb,jsonb,boolean)"
REGISTER_SIGNATURE = (
    "register_competition_collection(uuid,text,uuid,uuid,text,text,text,jsonb,boolean)"
)
DDL = """
CREATE TABLE gmi.competition_collection_control (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.research_cost_owners(owner_user_id),
    plan jsonb NOT NULL CHECK(jsonb_typeof(plan)='object' AND octet_length(plan::text)<=16384),
    receipts jsonb NOT NULL CHECK(jsonb_typeof(receipts)='array' AND octet_length(receipts::text)<=32768),
    enabled boolean NOT NULL,
    revision bigint NOT NULL CHECK(revision>0),
    updated_at timestamptz NOT NULL CHECK(isfinite(updated_at))
);
CREATE TABLE gmi.competition_collection_control_events (
    owner_user_id uuid NOT NULL REFERENCES gmi.competition_collection_control(owner_user_id),
    revision bigint NOT NULL CHECK(revision>0),
    plan jsonb NOT NULL,
    receipts jsonb NOT NULL,
    enabled boolean NOT NULL,
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    PRIMARY KEY(owner_user_id,revision)
);
CREATE UNIQUE INDEX competition_collection_product ON gmi.competition_collection_runs(owner_user_id,product_attempt_id);
CREATE UNIQUE INDEX competition_collection_live ON gmi.competition_collection_runs(owner_user_id,report_id)
    WHERE state='collecting';
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_competition_collection(
    p_owner uuid,p_plan jsonb,p_rows jsonb,p_enabled boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $collection_configure$
DECLARE old_row gmi.competition_collection_control%ROWTYPE; next_revision bigint;
    expected_ids text[]; actual_ids text[];
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO old_row FROM gmi.competition_collection_control
        WHERE owner_user_id=p_owner FOR UPDATE;
    IF p_owner IS NULL OR p_enabled IS NULL OR p_plan IS NULL OR p_rows IS NULL
    THEN RAISE EXCEPTION 'Collection configuration unavailable.'; END IF;
    -- Exact disabling remains possible after the original grant has expired.
    IF NOT (p_enabled=false AND old_row.plan IS NOT DISTINCT FROM p_plan
        AND old_row.receipts IS NOT DISTINCT FROM p_rows) THEN
        PERFORM gmi.validate_competition_plan(p_plan);
        PERFORM gmi.competition_receipts_validate(p_rows);
        IF p_plan#>>'{model_plan,owner_user_id}' IS DISTINCT FROM p_owner::text
           OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
               WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan')
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows)
               WHERE value->>'state' IS DISTINCT FROM 'reserved')
        THEN RAISE EXCEPTION 'Collection configuration binding unavailable.'; END IF;
        SELECT array_agg(id ORDER BY position) INTO expected_ids FROM (
            SELECT 'igdb-' || (p->>'igdb_id') || '-' || stage AS id,
                n*4+s AS position
            FROM jsonb_array_elements(p_plan->'profiles') WITH ORDINALITY AS profiles(p,n)
            CROSS JOIN unnest(ARRAY['token','validate','games','revoke']) WITH ORDINALITY AS stages(stage,s)
            UNION ALL SELECT 'history-' || (n-1)::text,100+n
            FROM jsonb_array_elements(p_plan->'histories') WITH ORDINALITY AS histories(h,n)
        ) AS ids;
        SELECT array_agg(value#>>'{call,call_id}' ORDER BY ordinality) INTO actual_ids
            FROM jsonb_array_elements(p_rows) WITH ORDINALITY;
        IF expected_ids IS DISTINCT FROM actual_ids OR EXISTS(
            SELECT 1 FROM jsonb_array_elements(p_plan->'histories') WITH ORDINALITY AS h(value,n)
            WHERE NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
                WHERE r#>>'{call,call_id}'='history-' || (n-1)::text
                  AND r#>>'{call,request_sha256}'=h.value#>>'{use,request_sha256}'))
        THEN RAISE EXCEPTION 'Collection call inventory differs.'; END IF;
    END IF;
    IF old_row.plan IS NOT DISTINCT FROM p_plan AND old_row.receipts IS NOT DISTINCT FROM p_rows
       AND old_row.enabled IS NOT DISTINCT FROM p_enabled THEN RETURN true; END IF;
    IF old_row.plan IS DISTINCT FROM p_plan AND EXISTS(
        SELECT 1 FROM gmi.competition_collection_runs WHERE owner_user_id=p_owner AND state='collecting')
    THEN RAISE EXCEPTION 'Retain active collection authority.'; END IF;
    next_revision:=COALESCE(old_row.revision,0)+1;
    INSERT INTO gmi.competition_collection_control(owner_user_id,plan,receipts,enabled,revision,updated_at)
        VALUES(p_owner,p_plan,p_rows,p_enabled,next_revision,clock_timestamp())
        ON CONFLICT(owner_user_id) DO UPDATE SET plan=excluded.plan,receipts=excluded.receipts,
            enabled=excluded.enabled,revision=excluded.revision,updated_at=excluded.updated_at;
    INSERT INTO gmi.competition_collection_control_events
        SELECT owner_user_id,revision,plan,receipts,enabled,updated_at
            FROM gmi.competition_collection_control WHERE owner_user_id=p_owner;
    RETURN true;
END;
$collection_configure$;
"""

REGISTER = """
CREATE FUNCTION gmi.register_competition_collection(
    p_owner uuid,p_report text,p_run uuid,p_attempt uuid,p_request text,
    p_original text,p_binding text,p_plan jsonb,p_translation boolean)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $collection_register$
DECLARE authority gmi.competition_collection_control%ROWTYPE;
    parent gmi.daily_product_attempts%ROWTYPE; old_row gmi.competition_collection_runs%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE; source_use jsonb;
    stamp timestamptz; required_end timestamptz; session_end timestamptz;
    session_value uuid; credential bytea; policy text; source_seconds integer;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL OR p_run IS NULL OR p_attempt IS NULL
       OR p_plan IS NULL OR p_translation IS NULL
       OR p_run='00000000-0000-0000-0000-000000000000'
       OR COALESCE(p_request,'') !~ '^[0-9a-f]{64}$'
       OR COALESCE(p_original,'') !~ '^[0-9a-f]{64}$'
       OR COALESCE(p_binding,'') !~ '^[0-9a-f]{64}$'
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection registration unavailable.'; END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    session_value:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    credential:=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex');
    policy:=NULLIF(current_setting('app.password_policy_version',true),'');
    SELECT * INTO old_row FROM gmi.competition_collection_runs
        WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    IF old_row.run_id IS NOT NULL THEN
        IF old_row.owner_user_id IS DISTINCT FROM p_owner OR old_row.report_id IS DISTINCT FROM p_report
           OR old_row.product_attempt_id IS DISTINCT FROM p_attempt
           OR old_row.product_request_sha256 IS DISTINCT FROM p_request
           OR old_row.original_sha256 IS DISTINCT FROM p_original
           OR old_row.binding_sha256 IS DISTINCT FROM p_binding OR old_row.plan IS DISTINCT FROM p_plan
           OR old_row.translation_required IS DISTINCT FROM p_translation
           OR old_row.session_id IS DISTINCT FROM session_value
           OR old_row.credential_digest IS DISTINCT FROM credential OR old_row.session_policy IS DISTINCT FROM policy
        THEN RAISE EXCEPTION 'Collection replay differs.'; END IF;
        RETURN gmi.competition_collection_command(p_owner,p_report,p_run,'inspect',NULL,p_binding,p_plan,NULL);
    END IF;
    SELECT * INTO authority FROM gmi.competition_collection_control WHERE owner_user_id=p_owner;
    IF authority.owner_user_id IS NULL OR NOT authority.enabled OR authority.plan IS DISTINCT FROM p_plan
       OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
           WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan')
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
           WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
    THEN RAISE EXCEPTION 'Collection authority unavailable.'; END IF;
    PERFORM gmi.validate_competition_plan(p_plan);
    PERFORM gmi.competition_receipts_validate(authority.receipts);
    IF gmi.daily_product_operation(p_owner,p_attempt,p_request,'strategy',p_run,false) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection product unavailable.'; END IF;
    SELECT * INTO parent FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind='strategy' AND operation_id=p_run)
       OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE kind='strategy' AND operation_id=p_run)
       OR EXISTS(SELECT 1 FROM gmi.strategy_attempts WHERE run_id=p_run)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(parent.state->'stages')
           WHERE value->>'stage' IN ('strategic_synthesis','strategic_review')
           AND (value->>'state'<>'planned' OR value->'cost_policy' IS DISTINCT FROM p_plan#>'{model_plan,cost}'))
       OR p_translation IS DISTINCT FROM EXISTS(SELECT 1 FROM jsonb_array_elements(parent.state->'stages')
           WHERE value->>'stage'='language')
    THEN RAISE EXCEPTION 'Collection product stage differs.'; END IF;
    SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE a.owner_user_id=p_owner AND a.report_id=p_report
            AND a.artifact_kind='json' AND r.lifecycle_state='active';
    IF original.sha256 IS DISTINCT FROM p_original
       OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
    THEN RAISE EXCEPTION 'Collection original differs.'; END IF;
    stamp:=clock_timestamp();
    source_seconds:=jsonb_array_length(p_plan->'profiles')*114+jsonb_array_length(p_plan->'histories')*102;
    required_end:=stamp+make_interval(secs=>source_seconds+510+CASE WHEN p_translation THEN 630 ELSE 0 END);
    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end FROM gmi.application_sessions
        WHERE session_id=session_value AND user_id=p_owner AND revoked_at IS NULL;
    IF session_end IS NULL OR session_end<required_end
       OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz<required_end
       OR parent.created_at+interval '30 minutes'<required_end
       OR (p_plan#>>'{model_plan,expires_at}')::timestamptz<=required_end
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan#>'{model_plan,source_grants}')
           WHERE (value->>'expires_at')::timestamptz<=required_end)
    THEN RAISE EXCEPTION 'Collection remaining time unavailable.'; END IF;
    FOR source_use IN SELECT value FROM jsonb_array_elements(p_plan->'profiles')
        UNION ALL SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories') LOOP
        IF (source_use->>'expires_at')::timestamptz<=required_end
        THEN RAISE EXCEPTION 'Collection source expires before completion.'; END IF;
    END LOOP;
    INSERT INTO gmi.competition_collection_runs(
        run_id,owner_user_id,report_id,product_attempt_id,product_request_sha256,
        original_sha256,binding_sha256,plan,collection_receipts,translation_required,
        session_id,credential_digest,session_policy,created_at,updated_at,source_deadline_at,deadline_at)
    VALUES(p_run,p_owner,p_report,p_attempt,p_request,p_original,p_binding,p_plan,authority.receipts,p_translation,
        session_value,credential,policy,stamp,stamp,stamp+make_interval(secs=>source_seconds),
        stamp+make_interval(secs=>source_seconds+30));
    INSERT INTO gmi.competition_collection_events
        VALUES(p_owner,p_run,1,'register',NULL,stamp,authority.receipts);
    RETURN gmi.competition_collection_command(p_owner,p_report,p_run,'inspect',NULL,p_binding,p_plan,NULL);
END;
$collection_register$;
"""


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY competition_internal ON gmi.{name} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    statements.append(
        "GRANT UPDATE ON gmi.competition_collection_control TO gmi_auth_function_owner"
    )
    return tuple(statements)
