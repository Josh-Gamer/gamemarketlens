"""Metadata-only market revisions linked to both owned JSON originals."""

CONTRACT = "gml-security-v72-market-differences"

# ruff: noqa: E501
TABLE_SQL = """
CREATE TABLE gmi.market_difference_versions (
    owner_user_id uuid NOT NULL,
    baseline_id text COLLATE "C" NOT NULL,
    update_id text COLLATE "C" NOT NULL CHECK (update_id <> baseline_id),
    artifact_kind text NOT NULL DEFAULT 'json' CHECK (artifact_kind='json'),
    method text NOT NULL CHECK (method IN
        ('itad-observed-change-log-v1','saved-price-chart-v1','reviewed-target-statements-v1')),
    baseline_original text NOT NULL CHECK (baseline_original ~ '^[0-9a-f]{64}$'),
    update_original text NOT NULL CHECK (update_original ~ '^[0-9a-f]{64}$'),
    baseline_run uuid, update_run uuid,
    baseline_result text CHECK (baseline_result ~ '^[0-9a-f]{64}$'),
    update_result text CHECK (update_result ~ '^[0-9a-f]{64}$'),
    result_sha256 text NOT NULL CHECK (result_sha256 ~ '^[0-9a-f]{64}$'),
    saved_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK (isfinite(saved_at)),
    PRIMARY KEY (owner_user_id,baseline_id,result_sha256),
    UNIQUE NULLS NOT DISTINCT
        (owner_user_id,baseline_id,update_id,method,baseline_run,update_run,baseline_result,update_result),
    CHECK (CASE WHEN method='reviewed-target-statements-v1' THEN baseline_run IS NULL AND update_run IS NULL
           ELSE baseline_run IS NOT NULL AND update_run IS NOT NULL
                AND baseline_result IS NOT NULL AND update_result IS NOT NULL END),
    FOREIGN KEY (owner_user_id,baseline_id,artifact_kind)
        REFERENCES gmi.automatic_report_artifacts(owner_user_id,report_id,artifact_kind) ON DELETE CASCADE,
    FOREIGN KEY (owner_user_id,update_id,artifact_kind)
        REFERENCES gmi.automatic_report_artifacts(owner_user_id,report_id,artifact_kind) ON DELETE CASCADE
);
CREATE INDEX ix_market_versions_update ON gmi.market_difference_versions(owner_user_id,update_id);
ALTER TABLE gmi.market_difference_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.market_difference_versions FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.market_difference_versions FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.market_difference_versions TO gmi_auth_function_owner;
CREATE POLICY market_versions_internal ON gmi.market_difference_versions TO gmi_auth_function_owner
    USING (owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)
    WITH CHECK (owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid);
"""

SAVE_SIGNATURE = (
    "save_market_difference(uuid,text,text,text,text,text,uuid,uuid,text,text,text)"
)
SAVE_SQL = """
CREATE FUNCTION gmi.save_market_difference(
    p_owner uuid,p_baseline text,p_update text,p_method text,p_left_original text,p_right_original text,
    p_left_run uuid,p_right_run uuid,p_left_result text,p_right_result text,p_digest text)
RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $save$
DECLARE source record; outcome text; saved_at_value timestamptz;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Market difference unavailable.'; END IF;
    FOR source IN SELECT * FROM (VALUES
        (p_baseline,p_left_original,p_left_run,p_left_result),
        (p_update,p_right_original,p_right_run,p_right_result)
    ) AS inputs(report_id,original_sha,run_id,result_sha) ORDER BY report_id
    LOOP
        IF NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r JOIN gmi.automatic_report_artifacts a
            USING(owner_user_id,report_id) WHERE r.owner_user_id=p_owner AND r.report_id=source.report_id
            AND r.lifecycle_state='active' AND r.report_family='joint_game_evidence'
            AND a.artifact_kind='json' AND a.sha256=source.original_sha)
        THEN RAISE EXCEPTION 'Market difference unavailable.'; END IF;
        IF p_method='reviewed-target-statements-v1' THEN
            SELECT s.sha256 INTO outcome FROM gmi.saved_news_outcomes s
            WHERE s.owner_user_id=p_owner AND s.report_id=source.report_id
            ORDER BY s.completed_at DESC,s.run_id DESC LIMIT 1;
            IF NOT FOUND THEN
                SELECT s.payload_sha256 INTO outcome FROM gmi.saved_event_reviews s
                WHERE s.owner_user_id=p_owner AND s.report_id=source.report_id AND s.payload IS NOT NULL
                    AND s.revoked_at IS NULL;
            END IF;
            IF outcome IS DISTINCT FROM source.result_sha THEN RAISE EXCEPTION 'Changed event version.'; END IF;
        ELSIF NOT EXISTS(SELECT 1 FROM gmi.strategy_attempts s
            WHERE s.owner_user_id=p_owner AND s.report_id=source.report_id AND s.run_id=source.run_id
            AND s.state='completed' AND s.artifact_sha256=source.result_sha)
        THEN RAISE EXCEPTION 'Changed analysis version.'; END IF;
    END LOOP;
    INSERT INTO gmi.market_difference_versions
        (owner_user_id,baseline_id,update_id,method,baseline_original,update_original,baseline_run,update_run,
         baseline_result,update_result,result_sha256)
        VALUES(p_owner,p_baseline,p_update,p_method,p_left_original,p_right_original,p_left_run,p_right_run,
               p_left_result,p_right_result,p_digest)
        ON CONFLICT DO NOTHING;
    SELECT v.saved_at INTO STRICT saved_at_value FROM gmi.market_difference_versions v
      WHERE v.owner_user_id=p_owner AND v.baseline_id=p_baseline AND v.update_id=p_update AND v.method=p_method
        AND v.result_sha256=p_digest AND v.baseline_original=p_left_original AND v.update_original=p_right_original
        AND v.baseline_run IS NOT DISTINCT FROM p_left_run AND v.update_run IS NOT DISTINCT FROM p_right_run
        AND v.baseline_result IS NOT DISTINCT FROM p_left_result AND v.update_result IS NOT DISTINCT FROM p_right_result;
    RETURN saved_at_value;
END; $save$;
"""

READ_SIGNATURE = "read_market_differences(uuid,text,text,text)"
READ_SQL = """
CREATE FUNCTION gmi.read_market_differences(p_owner uuid,p_baseline text,p_digest text,p_after text)
RETURNS SETOF jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $read$
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true
       OR (p_digest IS NOT NULL AND p_after IS NOT NULL)
       OR p_digest !~ '^[0-9a-f]{64}$' OR p_after !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Market difference unavailable.'; END IF;
    RETURN QUERY SELECT (to_jsonb(v)-'owner_user_id'-'artifact_kind') ||
        CASE WHEN p_digest IS NOT NULL AND v.method='reviewed-target-statements-v1' THEN
            jsonb_build_object('event_runs', jsonb_build_array(
                (SELECT s.run_id FROM gmi.saved_news_outcomes s WHERE s.owner_user_id=p_owner
                 AND s.report_id=v.baseline_id AND s.sha256=v.baseline_result
                 ORDER BY s.completed_at DESC,s.run_id DESC LIMIT 1),
                (SELECT s.run_id FROM gmi.saved_news_outcomes s WHERE s.owner_user_id=p_owner
                 AND s.report_id=v.update_id AND s.sha256=v.update_result
                 ORDER BY s.completed_at DESC,s.run_id DESC LIMIT 1)))
        ELSE '{}'::jsonb END
        FROM gmi.market_difference_versions v
        JOIN gmi.automatic_reports a ON a.owner_user_id=v.owner_user_id AND a.report_id=v.baseline_id
        JOIN gmi.automatic_reports b ON b.owner_user_id=v.owner_user_id AND b.report_id=v.update_id
        WHERE v.owner_user_id=p_owner AND v.baseline_id=p_baseline
          AND a.lifecycle_state='active' AND b.lifecycle_state='active'
          AND (p_digest IS NULL OR v.result_sha256=p_digest)
          AND (p_after IS NULL OR v.result_sha256 COLLATE "C">p_after)
        ORDER BY v.result_sha256 COLLATE "C" LIMIT 13;
END; $read$;
"""
