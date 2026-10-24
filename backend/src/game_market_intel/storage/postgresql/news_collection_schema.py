"""Independent C source metadata only; not installed or published by this module."""

# Reviewed fixed SQL literals, no request-controlled identifiers.
# ruff: noqa: E501

TABLES = ("news_collection_runs", "news_collection_events")
READ_SIGNATURE = "read_news_collection(uuid,text,uuid)"
FUNCTION_SIGNATURES = (
    "register_news_collection(uuid,uuid,uuid,bytea,bytea[])",
    "news_collection_command(uuid,uuid,text,integer,text,integer,bytea)",
    READ_SIGNATURE,
)
DDL = """
CREATE TABLE gmi.news_collection_runs (
    run_id uuid PRIMARY KEY CHECK(run_id<>'00000000-0000-0000-0000-000000000000'),
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
    report_id text COLLATE "C" NOT NULL CHECK(report_id ~ '^report-[0-9a-f]{12}$'),
    original_sha256 text NOT NULL CHECK(original_sha256 ~ '^[0-9a-f]{64}$'),
    execution_sha256 text NOT NULL CHECK(execution_sha256 ~ '^[0-9a-f]{64}$'),
    binding_content bytea NOT NULL CHECK(octet_length(binding_content) BETWEEN 1 AND 65536),
    binding_sha256 text NOT NULL CHECK(binding_sha256=encode(sha256(binding_content),'hex')),
    binding jsonb NOT NULL CHECK(binding=convert_from(binding_content,'UTF8')::jsonb),
    collection_receipts jsonb NOT NULL CHECK(jsonb_typeof(collection_receipts)='array'
        AND jsonb_array_length(collection_receipts) BETWEEN 0 AND 6
        AND octet_length(collection_receipts::text)<=16384),
    state text NOT NULL DEFAULT 'collecting' CHECK(state IN ('collecting','known','failed','uncertain')),
    revision integer NOT NULL DEFAULT 1 CHECK(revision BETWEEN 1 AND 128),
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL CHECK(isfinite(updated_at) AND updated_at>=created_at),
    source_deadline_at timestamptz NOT NULL CHECK(isfinite(source_deadline_at) AND source_deadline_at>=created_at),
    closed_at timestamptz CHECK(isfinite(closed_at) AND closed_at>=created_at AND closed_at<=updated_at),
    UNIQUE(owner_user_id,run_id),
    UNIQUE(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,report_id)
        REFERENCES gmi.automatic_reports(owner_user_id,report_id),
    CHECK(binding->>'execution_sha256' IS NOT DISTINCT FROM execution_sha256),
    CHECK(binding#>>'{original,report_id}' IS NOT DISTINCT FROM report_id),
    CHECK(binding#>>'{original,content_sha256}' IS NOT DISTINCT FROM original_sha256),
    CHECK((binding->>'created_at')::timestamptz IS NOT DISTINCT FROM created_at),
    CHECK((state='collecting')=(closed_at IS NULL))
);
CREATE TABLE gmi.news_collection_events (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 128),
    action text NOT NULL CHECK(action IN ('register','dispatch','return','settle','ordinary_failure','transport_failure','queue_release','projection','close','fail')),
    source_index integer CHECK(source_index BETWEEN 0 AND 5),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    collection_receipts jsonb NOT NULL CHECK(jsonb_typeof(collection_receipts)='array'
        AND jsonb_array_length(collection_receipts) BETWEEN 0 AND 6
        AND octet_length(collection_receipts::text)<=16384),
    state text NOT NULL CHECK(state IN ('collecting','known','failed','uncertain')),
    PRIMARY KEY(owner_user_id,run_id,revision),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.news_collection_runs(owner_user_id,run_id)
);
"""

# Never expose the original session binding or permit callers to use read as a claim.
PROJECTION = """(to_jsonb(item)-ARRAY['binding_content','session_id','credential_digest','session_policy'])
        || jsonb_build_object('version','news-collection-run-v1')"""

READ = (
    """
CREATE FUNCTION gmi.read_news_collection(p_owner uuid,p_report text,p_run uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_read$
DECLARE item gmi.news_collection_runs%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL OR p_run IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News collection read unavailable.'; END IF;
    SELECT n.* INTO item FROM gmi.news_collection_runs n
        JOIN gmi.automatic_reports r ON r.owner_user_id=n.owner_user_id AND r.report_id=n.report_id
        JOIN gmi.automatic_report_artifacts a ON a.owner_user_id=r.owner_user_id AND a.report_id=r.report_id
        WHERE n.owner_user_id=p_owner AND n.report_id=p_report AND n.run_id=p_run
          AND r.lifecycle_state='active' AND a.artifact_kind='json'
          AND a.sha256=n.original_sha256 AND a.sha256=encode(sha256(a.content),'hex');
    IF item.run_id IS NULL THEN RAISE EXCEPTION 'News collection original unavailable.'; END IF;
    RETURN """
    + PROJECTION
    + """;
END;
$news_read$;
"""
)


def security_statements() -> tuple[str, ...]:
    """Only a no-login function owner receives table access; no runtime grants."""
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY news_internal ON gmi.{name} TO gmi_auth_function_owner "
                "USING(true) WITH CHECK(true)",
            )
        )
    statements.append(
        "GRANT UPDATE(collection_receipts,state,revision,updated_at,closed_at) "
        "ON gmi.news_collection_runs TO gmi_auth_function_owner"
    )
    statements.extend(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
    return tuple(statements)
