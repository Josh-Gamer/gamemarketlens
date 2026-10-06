"""Private strategic versions and bounded receipts; migration seeds no authority."""

TABLES = (
    "strategy_control",
    "strategy_attempts",
    "strategy_inputs",
    "strategy_artifacts",
)

DDL = """
CREATE TABLE gmi.strategy_control (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    plan jsonb NOT NULL CHECK(jsonb_typeof(plan)='object'
        AND octet_length(plan::text)<=16384),
    enabled boolean NOT NULL DEFAULT false
);
CREATE TABLE gmi.strategy_attempts (
    run_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    report_id text COLLATE "C" NOT NULL,
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    plan jsonb NOT NULL CHECK(jsonb_typeof(plan)='object'
        AND octet_length(plan::text)<=16384),
    state text NOT NULL DEFAULT 'reserved'
        CHECK(state IN ('reserved','running','completed','failed','uncertain')),
    synthesis_state text NOT NULL DEFAULT 'reserved'
        CHECK(synthesis_state IN ('reserved','dispatched','settled','released')),
    review_state text NOT NULL DEFAULT 'reserved'
        CHECK(review_state IN ('reserved','dispatched','settled','released')),
    synthesis_reserved bigint NOT NULL
        CHECK(synthesis_reserved BETWEEN 1 AND 4500000000000000),
    review_reserved bigint NOT NULL
        CHECK(review_reserved BETWEEN 1 AND 4500000000000000),
    synthesis_spent bigint CHECK(synthesis_spent BETWEEN 0 AND synthesis_reserved),
    review_spent bigint CHECK(review_spent BETWEEN 0 AND review_reserved),
    slot_released boolean NOT NULL DEFAULT false,
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(updated_at) AND updated_at>=created_at),
    artifact_sha256 text CHECK(artifact_sha256 ~ '^[0-9a-f]{64}$'),
    UNIQUE(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,report_id)
        REFERENCES gmi.automatic_reports(owner_user_id,report_id) ON DELETE RESTRICT,
    CHECK((synthesis_state='settled')=(synthesis_spent IS NOT NULL)),
    CHECK((review_state='settled')=(review_spent IS NOT NULL)),
    CHECK(review_state NOT IN ('dispatched','settled') OR synthesis_state='settled'),
    CHECK((state='completed')=(artifact_sha256 IS NOT NULL)),
    CHECK(state<>'completed' OR (synthesis_state='settled' AND review_state='settled')),
    CHECK(NOT slot_released OR (
        state IN ('completed','failed') AND
        synthesis_state IN ('settled','released') AND
        review_state IN ('settled','released')))
);
CREATE INDEX ix_strategy_attempts_report ON
    gmi.strategy_attempts(owner_user_id,report_id,created_at DESC,run_id DESC);
CREATE UNIQUE INDEX ix_strategy_attempts_live ON
    gmi.strategy_attempts(owner_user_id,report_id)
    WHERE state IN ('reserved','running','uncertain');
CREATE TABLE gmi.strategy_inputs (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    report_id text COLLATE "C" NOT NULL,
    original_sha256 text NOT NULL CHECK(original_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY(owner_user_id,run_id,report_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.strategy_attempts(owner_user_id,run_id) ON DELETE RESTRICT,
    FOREIGN KEY(owner_user_id,report_id)
        REFERENCES gmi.automatic_reports(owner_user_id,report_id) ON DELETE RESTRICT
);
CREATE TABLE gmi.strategy_artifacts (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 1048576),
    sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'
        AND sha256=encode(sha256(content),'hex')),
    PRIMARY KEY(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.strategy_attempts(owner_user_id,run_id) ON DELETE RESTRICT
);
"""  # noqa: E501

RETIRE = """
CREATE FUNCTION gmi.retire_strategy_bytes() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_retire$
BEGIN
    IF TG_TABLE_NAME='automatic_reports' THEN
        IF NEW.lifecycle_state<>'active' THEN
            DELETE FROM gmi.strategy_artifacts a USING gmi.strategy_inputs i
            WHERE i.owner_user_id=NEW.owner_user_id AND i.report_id=NEW.report_id
              AND a.owner_user_id=i.owner_user_id AND a.run_id=i.run_id;
        END IF;
    ELSIF TG_TABLE_NAME='users' THEN
        IF NEW.deleted_at IS NOT NULL THEN
            DELETE FROM gmi.strategy_artifacts WHERE owner_user_id=NEW.user_id;
        END IF;
    ELSE
        RAISE EXCEPTION 'Strategic retention trigger unavailable.';
    END IF;
    RETURN NEW;
END;
$strategy_retire$;
"""

TRIGGERS = """
CREATE TRIGGER strategy_report_retired
    AFTER UPDATE OF lifecycle_state ON gmi.automatic_reports
    FOR EACH ROW EXECUTE FUNCTION gmi.retire_strategy_bytes();
CREATE TRIGGER strategy_owner_deleted
    AFTER UPDATE OF deleted_at ON gmi.users
    FOR EACH ROW EXECUTE FUNCTION gmi.retire_strategy_bytes();
"""

READ = """
CREATE FUNCTION gmi.read_strategy(p_owner uuid,p_report text,p_run uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_read$
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    RETURN (
        SELECT a.content FROM gmi.strategy_artifacts a
        JOIN gmi.strategy_attempts t USING(owner_user_id,run_id)
        WHERE a.owner_user_id=p_owner AND (p_run IS NULL OR a.run_id=p_run)
          AND t.report_id=p_report
          AND t.state='completed' AND t.artifact_sha256=a.sha256
          AND NOT EXISTS(
            SELECT 1 FROM gmi.strategy_inputs i
            LEFT JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
            LEFT JOIN gmi.automatic_report_artifacts o ON
                o.owner_user_id=i.owner_user_id AND o.report_id=i.report_id
                AND o.artifact_kind='json'
            WHERE i.owner_user_id=p_owner AND i.run_id=t.run_id
                AND (r.lifecycle_state IS DISTINCT FROM 'active'
                     OR o.sha256 IS DISTINCT FROM i.original_sha256))
        ORDER BY t.created_at DESC,t.run_id DESC LIMIT 1);
END;
$strategy_read$;
"""  # noqa: E501
