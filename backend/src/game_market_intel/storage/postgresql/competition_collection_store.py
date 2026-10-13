"""Candidate B source-run storage and exact-bound short transactions.

No model slot or fee ledger is changed here. Installation, admission, publication
and recovery wiring belong to the SC30 successor; importing this module enables
nothing and cannot register a run.
"""

# Reviewed SQL candidates; successor/role/catalog acceptance remains separate.
# ruff: noqa: E501

TABLES = ("competition_collection_runs", "competition_collection_events")
SIGNATURE = "competition_collection_command(uuid,text,uuid,text,text,text,jsonb,bytea)"
DDL = """
CREATE TABLE gmi.competition_collection_runs (
    run_id uuid PRIMARY KEY CHECK(run_id<>'00000000-0000-0000-0000-000000000000'),
    owner_user_id uuid NOT NULL,
    report_id text COLLATE "C" NOT NULL CHECK(report_id ~ '^report-[0-9a-f]{12}$'),
    product_attempt_id uuid NOT NULL,
    product_request_sha256 text NOT NULL CHECK(product_request_sha256 ~ '^[0-9a-f]{64}$'),
    translation_required boolean NOT NULL DEFAULT false,
    original_sha256 text NOT NULL CHECK(original_sha256 ~ '^[0-9a-f]{64}$'),
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    plan jsonb NOT NULL CHECK(jsonb_typeof(plan)='object' AND octet_length(plan::text)<=16384),
    collection_receipts jsonb NOT NULL CHECK(jsonb_typeof(collection_receipts)='array'
        AND jsonb_array_length(collection_receipts) BETWEEN 1 AND 30
        AND octet_length(collection_receipts::text)<=32768),
    state text NOT NULL DEFAULT 'collecting'
        CHECK(state IN ('collecting','collected','failed','uncertain')),
    revision integer NOT NULL DEFAULT 1 CHECK(revision BETWEEN 1 AND 128),
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL CHECK(isfinite(updated_at) AND updated_at>=created_at),
    source_deadline_at timestamptz NOT NULL CHECK(isfinite(source_deadline_at)),
    deadline_at timestamptz NOT NULL CHECK(isfinite(deadline_at)),
    closed_at timestamptz CHECK(isfinite(closed_at)),
    bundle_sha256 text CHECK(bundle_sha256 ~ '^[0-9a-f]{64}$'),
    UNIQUE(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,report_id)
        REFERENCES gmi.automatic_reports(owner_user_id,report_id) ON DELETE RESTRICT,
    FOREIGN KEY(owner_user_id,product_attempt_id)
        REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id) ON DELETE RESTRICT,
    CHECK(plan->>'version' IS NOT DISTINCT FROM 'strategic-competition-plan-v2'),
    CHECK(plan#>>'{model_plan,owner_user_id}' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(source_deadline_at>created_at AND deadline_at=source_deadline_at+interval '30 seconds'),
    CHECK(source_deadline_at<=created_at+interval '1296 seconds'),
    CHECK((state='collecting')=(closed_at IS NULL)),
    CHECK((state='collected')=(bundle_sha256 IS NOT NULL)),
    CHECK(closed_at IS NULL OR (closed_at>=created_at AND closed_at<=updated_at)),
    CHECK(state<>'collected' OR closed_at<=deadline_at)
);
CREATE INDEX competition_collection_owner ON
    gmi.competition_collection_runs(owner_user_id,report_id,created_at DESC);
CREATE TABLE gmi.competition_collection_events (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 128),
    action text NOT NULL,
    call_id text,
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    collection_receipts jsonb NOT NULL CHECK(jsonb_typeof(collection_receipts)='array'
        AND octet_length(collection_receipts::text)<=32768),
    PRIMARY KEY(owner_user_id,run_id,revision),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.competition_collection_runs(owner_user_id,run_id) ON DELETE RESTRICT,
    CHECK(action IN ('register','source_dispatch','source_return','source_settle',
        'source_release','release_unused','complete','fail','expire','recover'))
);
"""

COMMAND = """
CREATE FUNCTION gmi.competition_collection_command(
    p_owner uuid,p_report text,p_run uuid,p_action text,p_stage text,
    p_binding text,p_plan jsonb,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_command$
DECLARE item gmi.competition_collection_runs%ROWTYPE;
    parent gmi.daily_product_attempts%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE;
    call_row jsonb; source_use jsonb; revised jsonb; observation jsonb;
    stage text; provider text; step text; cleanup boolean; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL OR p_run IS NULL
       OR p_binding IS NULL OR p_plan IS NULL OR p_action IS NULL
       OR p_action NOT IN ('inspect','release_unused','fail','expire','source_dispatch','source_return',
           'source_settle','source_release')
       OR ((p_action IN ('inspect','release_unused','fail','expire')) IS DISTINCT FROM (p_stage IS NULL))
       OR ((p_action='source_return') IS DISTINCT FROM (p_payload IS NOT NULL))
       OR (p_payload IS NOT NULL AND octet_length(p_payload) NOT BETWEEN 1 AND 1024)
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection command unavailable.'; END IF;
    SELECT * INTO item FROM gmi.competition_collection_runs
        WHERE owner_user_id=p_owner AND report_id=p_report AND run_id=p_run FOR UPDATE;
    IF item.run_id IS NULL OR item.plan IS DISTINCT FROM p_plan
       OR item.binding_sha256 IS DISTINCT FROM p_binding
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
           WHERE owner_user_id=p_owner AND attempt_id=item.product_attempt_id
               AND kind='strategy' AND operation_id=p_run)
    THEN RAISE EXCEPTION 'Collection binding unavailable.'; END IF;
    PERFORM gmi.competition_receipts_validate(item.collection_receipts);
    stamp:=greatest(clock_timestamp(),item.updated_at);
    IF p_action IN ('fail','expire') THEN
        IF item.state='collected'
        THEN RAISE EXCEPTION 'Collection is already published.'; END IF;
        -- A committed close is immutable and replayable after an unknown reply.
        -- Late bound returns may still resolve uncertainty, never reopen work.
        IF item.state='collecting' THEN
            IF p_action='expire' AND stamp<item.deadline_at
            THEN RAISE EXCEPTION 'Collection deadline has not elapsed.'; END IF;
            revised:=gmi.competition_receipts_release_unused(item.collection_receipts);
            UPDATE gmi.competition_collection_runs SET collection_receipts=revised,
                state=CASE WHEN gmi.competition_receipts_unresolved(revised)
                    THEN 'uncertain' ELSE 'failed' END,
                closed_at=stamp,updated_at=stamp,revision=revision+1
                WHERE run_id=p_run RETURNING * INTO item;
            INSERT INTO gmi.competition_collection_events
                (owner_user_id,run_id,revision,action,call_id,occurred_at,collection_receipts)
                VALUES(p_owner,p_run,item.revision,p_action,NULL,stamp,revised);
        END IF;
    ELSIF p_action<>'inspect' THEN
        IF item.state IN ('collected','failed')
        THEN RAISE EXCEPTION 'Collection is closed.'; END IF;
        SELECT value INTO call_row FROM jsonb_array_elements(item.collection_receipts)
            WHERE value#>>'{call,call_id}'=p_stage;
        stage:=call_row#>>'{call,stage}';
        cleanup:=COALESCE(p_action='source_dispatch' AND stage='revoke',false);
        IF p_action='source_dispatch' THEN
            IF call_row IS NULL OR item.state<>'collecting'
               OR stamp>=item.source_deadline_at
            THEN RAISE EXCEPTION 'Collection dispatch is closed.'; END IF;
            provider:=CASE stage WHEN 'history' THEN 'itad' ELSE 'igdb' END;
            step:=CASE stage WHEN 'history' THEN 'competition-' || p_stage
                ELSE 'competition-igdb-' || split_part(p_stage,'-',2) END;
            IF NOT cleanup THEN
                IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
                THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
                SELECT * INTO parent FROM gmi.daily_product_attempts
                    WHERE owner_user_id=p_owner AND attempt_id=item.product_attempt_id;
                SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
                    JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
                    WHERE a.owner_user_id=p_owner AND a.report_id=p_report
                        AND a.artifact_kind='json' AND r.lifecycle_state='active';
                IF parent.state->>'closed_at' IS NOT NULL
                   OR parent.state->>'request_sha256' IS DISTINCT FROM item.product_request_sha256
                   OR original.sha256 IS DISTINCT FROM item.original_sha256
                   OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
                   OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control
                       WHERE owner_user_id=p_owner AND enabled AND plan=p_plan)
                   OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
                       WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan')
                   OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
                   OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner AND eligible)
                   OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
                       WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
                THEN RAISE EXCEPTION 'Collection parent is no longer available.'; END IF;
                source_use:=CASE stage WHEN 'history'
                    THEN p_plan->'histories'->(split_part(p_stage,'-',2)::integer)->'use'
                    ELSE (SELECT value FROM jsonb_array_elements(p_plan->'profiles')
                        WHERE value->>'igdb_id'=split_part(p_stage,'-',2)) END;
                IF source_use IS NULL OR source_use->'collection' IS DISTINCT FROM 'true'::jsonb
                   OR source_use->'storage' IS DISTINCT FROM 'true'::jsonb
                   OR NULLIF(source_use->>'expires_at','') IS NULL
                   OR NULLIF(source_use->>'retention_until','') IS NULL
                   OR NULLIF(p_plan#>>'{model_plan,expires_at}','') IS NULL
                   OR NOT isfinite((source_use->>'expires_at')::timestamptz)
                   OR NOT isfinite((source_use->>'retention_until')::timestamptz)
                   OR NOT isfinite((p_plan#>>'{model_plan,expires_at}')::timestamptz)
                   OR stamp>=(source_use->>'expires_at')::timestamptz
                   OR (source_use->>'retention_until')::timestamptz<=(source_use->>'expires_at')::timestamptz
                   OR stamp>=(p_plan#>>'{model_plan,expires_at}')::timestamptz
                THEN RAISE EXCEPTION 'Collection source permission expired.'; END IF;
            END IF;
            PERFORM gmi.source_dispatch_guard(p_owner,p_run,provider,'report',step,cleanup);
        END IF;
        IF p_action='release_unused' THEN
            revised:=gmi.competition_receipts_release_unused(item.collection_receipts);
        ELSE
            observation:=CASE WHEN p_action='source_return' THEN convert_from(p_payload,'UTF8')::jsonb END;
            revised:=gmi.competition_receipt_advance(item.collection_receipts,p_stage,
                CASE p_action WHEN 'source_dispatch' THEN 'dispatched'
                    WHEN 'source_return' THEN 'returned' WHEN 'source_settle' THEN 'settled'
                    ELSE 'released' END,observation);
        END IF;
        IF revised IS DISTINCT FROM item.collection_receipts THEN
            UPDATE gmi.competition_collection_runs SET collection_receipts=revised,
                state=CASE WHEN state='uncertain'
                    AND NOT gmi.competition_receipts_unresolved(revised)
                    AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(revised)
                        WHERE value->>'state' NOT IN ('settled','released'))
                    THEN 'failed' ELSE state END,
                updated_at=stamp,revision=revision+1 WHERE run_id=p_run RETURNING * INTO item;
            INSERT INTO gmi.competition_collection_events
                (owner_user_id,run_id,revision,action,call_id,occurred_at,collection_receipts)
                VALUES(p_owner,p_run,item.revision,p_action,p_stage,stamp,revised);
        END IF;
    END IF;
    RETURN (to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy',
        'product_attempt_id','product_request_sha256','original_sha256','source_deadline_at',
        'revision','translation_required']) || jsonb_build_object('version','competition-collection-run-v1');
END;
$competition_command$;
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
        "GRANT UPDATE ON gmi.competition_collection_runs TO gmi_auth_function_owner"
    )
    return tuple(statements)
