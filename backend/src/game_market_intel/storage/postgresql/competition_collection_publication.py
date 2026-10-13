"""Candidate atomic source publication; no model admission or production install."""

# SQL is kept explicit for independent successor migration and role review.
# ruff: noqa: E501

TABLES = ("competition_collection_inputs", "competition_collection_artifacts")
PUBLISH_SIGNATURE = (
    "publish_competition_collection(uuid,text,uuid,text,jsonb,jsonb,bytea)"
)
READ_SIGNATURE = "read_competition_collection(uuid,text,uuid)"
DDL = """
CREATE TABLE gmi.competition_collection_inputs (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    report_id text COLLATE "C" NOT NULL,
    original_sha256 text NOT NULL CHECK(original_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY(owner_user_id,run_id,report_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.competition_collection_runs(owner_user_id,run_id) ON DELETE RESTRICT,
    FOREIGN KEY(owner_user_id,report_id)
        REFERENCES gmi.automatic_reports(owner_user_id,report_id) ON DELETE RESTRICT
);
CREATE TABLE gmi.competition_collection_artifacts (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 1048576),
    sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'
        AND sha256=encode(sha256(content),'hex')),
    retention_until timestamptz NOT NULL CHECK(isfinite(retention_until)),
    PRIMARY KEY(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.competition_collection_runs(owner_user_id,run_id) ON DELETE RESTRICT
);
"""

PUBLISH = """
CREATE FUNCTION gmi.publish_competition_collection(
    p_owner uuid,p_report text,p_run uuid,p_binding text,p_plan jsonb,p_receipts jsonb,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $collection_publish$
DECLARE item gmi.competition_collection_runs%ROWTYPE;
    parent gmi.daily_product_attempts%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE;
    document jsonb; subject jsonb; source_row jsonb; expected jsonb; call_row jsonb;
    stamp timestamptz; collected timestamptz; retained_until timestamptz;
    payload_hash text; profile_id text; stage text; history_index bigint;
BEGIN
    IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
       OR p_receipts IS NULL
    THEN RAISE EXCEPTION 'Collection publication bytes unavailable.'; END IF;
    -- The existing command takes the daily/execution/run locks and checks the
    -- exact registered session, product, report, binding and finite plan.
    PERFORM gmi.competition_collection_command(p_owner,p_report,p_run,'inspect',NULL,p_binding,p_plan,NULL);
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    SELECT * INTO item FROM gmi.competition_collection_runs WHERE run_id=p_run;
    IF item.collection_receipts IS DISTINCT FROM p_receipts
    THEN RAISE EXCEPTION 'Collection publication observation changed.'; END IF;
    payload_hash:=encode(sha256(p_payload),'hex');
    stamp:=greatest(clock_timestamp(),item.updated_at);
    IF item.state='collected' THEN
        IF item.bundle_sha256 IS DISTINCT FROM payload_hash
           OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_artifacts
               WHERE owner_user_id=p_owner AND run_id=p_run AND content=p_payload
                   AND sha256=payload_hash AND retention_until>stamp)
        THEN RAISE EXCEPTION 'Collection publication replay differs.'; END IF;
        RETURN gmi.competition_collection_command(p_owner,p_report,p_run,'inspect',NULL,p_binding,p_plan,NULL);
    END IF;
    IF item.state<>'collecting' OR stamp>=item.deadline_at
       OR gmi.competition_receipts_unresolved(item.collection_receipts)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(item.collection_receipts)
           WHERE value->>'state' NOT IN ('settled','released'))
    THEN RAISE EXCEPTION 'Collection publication is closed or unresolved.'; END IF;
    SELECT * INTO parent FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=item.product_attempt_id;
    IF parent.state->>'closed_at' IS NOT NULL
       OR parent.state->>'request_sha256' IS DISTINCT FROM item.product_request_sha256
       OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control
           WHERE owner_user_id=p_owner AND enabled AND plan=p_plan)
       OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
           WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan')
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
           WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
    THEN RAISE EXCEPTION 'Collection publication authority unavailable.'; END IF;
    PERFORM gmi.validate_competition_plan(p_plan);
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan#>'{model_plan,source_grants}')
        WHERE (value->>'expires_at')::timestamptz<=stamp)
    THEN RAISE EXCEPTION 'Collection original grant expired.'; END IF;
    document:=convert_from(p_payload,'UTF8')::jsonb;
    IF document->>'schema_version' IS DISTINCT FROM 'strategy_evidence_v2'
       OR document#>>'{base,schema_version}' IS DISTINCT FROM 'strategy_evidence_v1'
       OR document-ARRAY['schema_version','base','collected_at','discovery','decisions',
            'profiles','histories','collection_limitations']<>'{}'::jsonb
       OR jsonb_typeof(document#>'{base,scope,subjects}') IS DISTINCT FROM 'array'
       OR jsonb_array_length(document#>'{base,scope,subjects}') NOT BETWEEN 1 AND 6
       OR document#>>'{base,scope,subjects,0,original_report_id}' IS DISTINCT FROM p_report
       OR document#>>'{base,scope,subjects,0,original_sha256}' IS DISTINCT FROM item.original_sha256
       OR document#>'{base,synthetic}' IS DISTINCT FROM p_plan#>'{model_plan,cost,synthetic}'
       OR jsonb_typeof(document->'profiles') IS DISTINCT FROM 'array'
       OR jsonb_typeof(document->'histories') IS DISTINCT FROM 'array'
       OR jsonb_array_length(document->'profiles')>5 OR jsonb_array_length(document->'histories')>6
       OR COALESCE(document->>'collected_at','')=''
    THEN RAISE EXCEPTION 'Collection publication identity unavailable.'; END IF;
    collected:=(document->>'collected_at')::timestamptz;
    IF NOT isfinite(collected) OR collected<item.created_at OR collected>stamp
    THEN RAISE EXCEPTION 'Collection publication time unavailable.'; END IF;
    FOR subject IN SELECT value FROM jsonb_array_elements(document#>'{base,scope,subjects}')
        ORDER BY value->>'original_report_id' LOOP
        SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
            JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
            WHERE a.owner_user_id=p_owner AND a.report_id=subject->>'original_report_id'
                AND a.artifact_kind='json' AND r.lifecycle_state='active'
                AND r.report_family='joint_game_evidence' FOR UPDATE OF r;
        IF original.sha256 IS NULL OR original.sha256 IS DISTINCT FROM subject->>'original_sha256'
           OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
        THEN RAISE EXCEPTION 'Collection publication original unavailable.'; END IF;
        INSERT INTO gmi.competition_collection_inputs VALUES(p_owner,p_run,
            subject->>'original_report_id',subject->>'original_sha256');
    END LOOP;
    -- Exact successful source calls are required for every retained observation.
    -- Unused planned calls may be released, but cannot back invented evidence.
    FOR source_row IN SELECT value FROM jsonb_array_elements(document->'profiles')
        UNION ALL SELECT document->'discovery' WHERE document->>'discovery' IS NOT NULL LOOP
        profile_id:=source_row#>>'{use,igdb_id}';
        SELECT value INTO expected FROM jsonb_array_elements(p_plan->'profiles')
            WHERE value->>'igdb_id'=profile_id;
        IF expected IS NULL OR source_row->'use' IS DISTINCT FROM expected
           OR source_row#>>'{content,profile,source_game_id}' IS DISTINCT FROM profile_id
           OR COALESCE(source_row#>>'{content,retrieved_at}','')=''
           OR (source_row#>>'{content,retrieved_at}')::timestamptz NOT BETWEEN item.created_at AND collected
        THEN RAISE EXCEPTION 'Collection profile binding unavailable.'; END IF;
        FOREACH stage IN ARRAY ARRAY['token','validate','games','revoke'] LOOP
            SELECT value INTO call_row FROM jsonb_array_elements(p_receipts)
                WHERE value#>>'{call,call_id}'='igdb-' || profile_id || '-' || stage;
            IF call_row IS NULL OR call_row->>'state' IS DISTINCT FROM 'settled'
               OR call_row#>'{observation,status_code}' IS DISTINCT FROM '200'::jsonb
               OR call_row#>'{observation,body_complete}' IS DISTINCT FROM 'true'::jsonb
            THEN RAISE EXCEPTION 'Collection profile response unavailable.'; END IF;
        END LOOP;
    END LOOP;
    FOR source_row IN SELECT value->'snapshot' FROM jsonb_array_elements(document->'histories') LOOP
        SELECT value,n-1 INTO expected,history_index
            FROM jsonb_array_elements(p_plan->'histories') WITH ORDINALITY AS h(value,n)
            WHERE value->'request'=source_row->'request' AND value->'use'=source_row->'use';
        IF expected IS NULL OR COALESCE(source_row->>'retrieved_at','')=''
           OR (source_row->>'retrieved_at')::timestamptz NOT BETWEEN item.created_at AND collected
        THEN RAISE EXCEPTION 'Collection history binding unavailable.'; END IF;
        SELECT value INTO call_row FROM jsonb_array_elements(p_receipts)
            WHERE value#>>'{call,call_id}'='history-' || history_index::text;
        IF call_row IS NULL OR call_row->>'state' IS DISTINCT FROM 'settled'
           OR call_row#>'{observation,status_code}' IS DISTINCT FROM '200'::jsonb
           OR call_row#>'{observation,body_complete}' IS DISTINCT FROM 'true'::jsonb
        THEN RAISE EXCEPTION 'Collection history response unavailable.'; END IF;
    END LOOP;
    SELECT min((value->>'retention_until')::timestamptz) INTO retained_until FROM (
        SELECT value FROM jsonb_array_elements(p_plan->'profiles')
        UNION ALL SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories')
    ) AS uses;
    -- Parsing and original-row waits consume the original publication budget.
    -- Recheck actual time and fresh authority after them, before saving bytes.
    stamp:=greatest(clock_timestamp(),item.updated_at);
    IF stamp>=item.deadline_at
       OR (p_plan#>>'{model_plan,expires_at}')::timestamptz<=stamp
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan#>'{model_plan,source_grants}')
           WHERE (value->>'expires_at')::timestamptz<=stamp)
       OR EXISTS(SELECT 1 FROM (
           SELECT value FROM jsonb_array_elements(p_plan->'profiles')
           UNION ALL SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories')
       ) AS grants WHERE (value->>'expires_at')::timestamptz<=stamp)
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection publication authority expired.'; END IF;
    IF retained_until IS NULL OR retained_until<=stamp
    THEN RAISE EXCEPTION 'Collection retention unavailable at publication.'; END IF;
    INSERT INTO gmi.competition_collection_artifacts
        VALUES(p_owner,p_run,p_payload,payload_hash,retained_until);
    UPDATE gmi.competition_collection_runs SET state='collected',bundle_sha256=payload_hash,
        closed_at=stamp,updated_at=stamp,revision=revision+1 WHERE run_id=p_run RETURNING * INTO item;
    INSERT INTO gmi.competition_collection_events
        VALUES(p_owner,p_run,item.revision,'complete',NULL,stamp,item.collection_receipts);
    RETURN gmi.competition_collection_command(p_owner,p_report,p_run,'inspect',NULL,p_binding,p_plan,NULL);
END;
$collection_publish$;
"""

READ = """
CREATE FUNCTION gmi.read_competition_collection(p_owner uuid,p_report text,p_run uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $collection_read$
BEGIN
    IF p_owner IS NULL OR p_report IS NULL OR p_run IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    RETURN (SELECT a.content FROM gmi.competition_collection_artifacts a
        JOIN gmi.competition_collection_runs t USING(owner_user_id,run_id)
        WHERE a.owner_user_id=p_owner AND a.run_id=p_run AND t.report_id=p_report
            AND t.state='collected' AND t.bundle_sha256=a.sha256
            AND a.sha256=encode(sha256(a.content),'hex') AND a.retention_until>clock_timestamp()
            AND EXISTS(SELECT 1 FROM gmi.competition_collection_inputs
                WHERE owner_user_id=p_owner AND run_id=p_run AND report_id=p_report)
            AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_inputs i
                LEFT JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
                LEFT JOIN gmi.automatic_report_artifacts o ON o.owner_user_id=i.owner_user_id
                    AND o.report_id=i.report_id AND o.artifact_kind='json'
                WHERE i.owner_user_id=p_owner AND i.run_id=p_run
                    AND (r.lifecycle_state IS DISTINCT FROM 'active'
                        OR o.sha256 IS DISTINCT FROM i.original_sha256
                        OR o.sha256 IS DISTINCT FROM encode(sha256(o.content),'hex'))));
END;
$collection_read$;
"""

RETIRE = """
CREATE FUNCTION gmi.retire_competition_collection_bytes() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $collection_retire$
BEGIN
    IF TG_TABLE_NAME='automatic_reports' THEN
        IF NEW.lifecycle_state<>'active' THEN
            DELETE FROM gmi.competition_collection_artifacts a USING gmi.competition_collection_inputs i
                WHERE i.owner_user_id=NEW.owner_user_id AND i.report_id=NEW.report_id
                    AND a.owner_user_id=i.owner_user_id AND a.run_id=i.run_id;
        END IF;
    ELSIF TG_TABLE_NAME='users' THEN
        IF NEW.deleted_at IS NOT NULL THEN
            DELETE FROM gmi.competition_collection_artifacts WHERE owner_user_id=NEW.user_id;
        END IF;
    ELSE RAISE EXCEPTION 'Collection retention trigger unavailable.';
    END IF;
    RETURN NEW;
END;
$collection_retire$;
"""
TRIGGERS = """
CREATE TRIGGER collection_report_retired AFTER UPDATE OF lifecycle_state ON gmi.automatic_reports
    FOR EACH ROW EXECUTE FUNCTION gmi.retire_competition_collection_bytes();
CREATE TRIGGER collection_owner_deleted AFTER UPDATE OF deleted_at ON gmi.users
    FOR EACH ROW EXECUTE FUNCTION gmi.retire_competition_collection_bytes();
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
        "GRANT DELETE ON gmi.competition_collection_artifacts TO gmi_auth_function_owner"
    )
    return tuple(statements)
