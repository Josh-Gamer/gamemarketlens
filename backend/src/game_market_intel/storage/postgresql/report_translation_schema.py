"""Additive translation receipts and private derived bytes; no permission seed."""

TABLES = (
    "report_translation_control",
    "report_translation_attempts",
    "report_translation_artifacts",
    "report_translation_recoveries",
)

DDL = """
CREATE TABLE gmi.report_translation_control (
    singleton smallint PRIMARY KEY CHECK(singleton=1),
    policy jsonb NOT NULL CHECK(jsonb_typeof(policy)='object'
        AND octet_length(policy::text)<=8192),
    enabled boolean NOT NULL DEFAULT false
);
CREATE TABLE gmi.report_translation_attempts (
    attempt_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES
        gmi.research_cost_owners(owner_user_id) ON DELETE RESTRICT,
    report_id text COLLATE "C" NOT NULL,
    binding jsonb NOT NULL CHECK(jsonb_typeof(binding)='object'
        AND octet_length(binding::text)<=1024),
    policy jsonb NOT NULL CHECK(jsonb_typeof(policy)='object'
        AND octet_length(policy::text)<=8192),
    reserved_units bigint NOT NULL CHECK(reserved_units BETWEEN 1 AND 4500000000000000),
    progress text NOT NULL DEFAULT 'reserved' CHECK(progress IN (
        'reserved','dispatched','settled','completed','failed_before_dispatch',
        'failed_after_settlement','uncertain')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(updated_at)),
    dispatched_at timestamptz CHECK(isfinite(dispatched_at)),
    settled_usd_nano bigint CHECK(settled_usd_nano BETWEEN 0 AND reserved_units),
    artifact_sha256 text CHECK(artifact_sha256 ~ '^[0-9a-f]{64}$'),
    slot_released boolean NOT NULL DEFAULT false,
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    FOREIGN KEY(owner_user_id,report_id) REFERENCES
        gmi.automatic_reports(owner_user_id,report_id) ON DELETE RESTRICT,
    CHECK(updated_at>=created_at AND (dispatched_at IS NULL OR
        dispatched_at BETWEEN created_at AND updated_at)),
    CHECK(progress NOT IN ('reserved','failed_before_dispatch') OR
        (dispatched_at IS NULL AND settled_usd_nano IS NULL)),
    CHECK(progress NOT IN ('dispatched','settled','failed_after_settlement') OR
        dispatched_at IS NOT NULL),
    CHECK(progress<>'dispatched' OR settled_usd_nano IS NULL),
    CHECK(progress NOT IN ('settled','failed_after_settlement','completed') OR
        settled_usd_nano IS NOT NULL),
    CHECK(dispatched_at IS NOT NULL OR
        settled_usd_nano IS NULL OR settled_usd_nano=0),
    CHECK((progress='completed')=(artifact_sha256 IS NOT NULL)),
    CHECK(NOT slot_released OR progress IN (
        'completed','failed_before_dispatch','failed_after_settlement','uncertain'))
);
CREATE INDEX ix_report_translation_attempts_report ON
    gmi.report_translation_attempts(owner_user_id,report_id,created_at DESC,attempt_id);
CREATE UNIQUE INDEX ix_report_translation_attempts_live ON
    gmi.report_translation_attempts(owner_user_id,report_id)
    WHERE progress NOT IN ('failed_before_dispatch','failed_after_settlement');
CREATE TABLE gmi.report_translation_artifacts (
    owner_user_id uuid NOT NULL,
    report_id text COLLATE "C" NOT NULL,
    attempt_id uuid NOT NULL UNIQUE REFERENCES
        gmi.report_translation_attempts(attempt_id) ON DELETE RESTRICT,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 1048576),
    sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'
        AND sha256=encode(sha256(content),'hex')),
    PRIMARY KEY(owner_user_id,report_id),
    FOREIGN KEY(owner_user_id,report_id) REFERENCES
        gmi.automatic_reports(owner_user_id,report_id) ON DELETE RESTRICT
);
CREATE TABLE gmi.report_translation_recoveries (
    attempt_id uuid PRIMARY KEY REFERENCES
        gmi.report_translation_attempts(attempt_id) ON DELETE RESTRICT,
    prior_progress text NOT NULL CHECK(prior_progress IN ('reserved','settled')),
    prior_updated_at timestamptz NOT NULL CHECK(isfinite(prior_updated_at)),
    recovered_at timestamptz NOT NULL CHECK(isfinite(recovered_at)
        AND recovered_at>=prior_updated_at),
    prior_reserved_units bigint NOT NULL
        CHECK(prior_reserved_units BETWEEN 1 AND 4500000000000000),
    prior_settled_usd_nano bigint CHECK(
        prior_settled_usd_nano BETWEEN 0 AND prior_reserved_units),
    CHECK((prior_progress='reserved' AND prior_settled_usd_nano IS NULL)
        OR (prior_progress='settled' AND prior_settled_usd_nano IS NOT NULL))
);
"""  # noqa: E501

RETIRE = """
CREATE FUNCTION gmi.retire_report_translation_bytes() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_retire$
BEGIN
    IF TG_TABLE_NAME='automatic_reports' THEN
        IF NEW.lifecycle_state<>'active' THEN
            DELETE FROM gmi.report_translation_artifacts
            WHERE owner_user_id=NEW.owner_user_id AND report_id=NEW.report_id;
        END IF;
    ELSIF TG_TABLE_NAME='users' THEN
        IF NEW.deleted_at IS NOT NULL THEN
            DELETE FROM gmi.report_translation_artifacts
            WHERE owner_user_id=NEW.user_id;
        END IF;
    ELSE
        RAISE EXCEPTION 'Translation retention trigger unavailable.';
    END IF;
    -- Receipts and billed/unknown usage survive removal of the private prose.
    RETURN NEW;
END;
$translation_retire$;
"""

TRIGGERS = """
CREATE TRIGGER report_translation_retired
    AFTER UPDATE OF lifecycle_state ON gmi.automatic_reports
    FOR EACH ROW EXECUTE FUNCTION gmi.retire_report_translation_bytes();
CREATE TRIGGER report_translation_owner_deleted
    AFTER UPDATE OF deleted_at ON gmi.users
    FOR EACH ROW EXECUTE FUNCTION gmi.retire_report_translation_bytes();
"""

READ = """
CREATE FUNCTION gmi.read_report_translation(p_owner uuid,p_report text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_read$
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    RETURN (
        SELECT a.content FROM gmi.report_translation_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        JOIN gmi.report_translation_attempts t USING(attempt_id)
        WHERE a.owner_user_id=p_owner AND a.report_id=p_report
          AND r.lifecycle_state='active' AND t.progress='completed'
          AND t.owner_user_id=p_owner AND t.report_id=p_report
          AND t.artifact_sha256=a.sha256);
END;
$translation_read$;
"""  # noqa: E501
