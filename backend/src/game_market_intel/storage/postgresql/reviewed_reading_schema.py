"""Owner-read-only editions, pinned to one closed trial and its verified bytes."""

from game_market_intel.research_reports.quality_pair import hollow_knight_manifest
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)

CONTRACT = "gml-security-v96-reviewed-reading"
SIGNATURE = "read_reviewed_report_edition(uuid,text,text)"
BODY_SHA256 = {
    "en": "ff71d3156b553658ba8444cfaddc6bec54152323c5ed37fc8681368b5f88be04",
    "zh-CN": "1a208fc2349704237e089b5cd4072dc4f166550147e31d3242c89ccc78955d57",
    "zh-TW": "83523b8afe897eb6fe008e702c993978a57fccbdf5e3ba7e06adb0783a7f0184",
}

TABLE = f"""
CREATE TABLE gmi.reviewed_report_editions (
    owner_user_id uuid NOT NULL CHECK (
        encode(sha256(convert_to(owner_user_id::text,'UTF8')),'hex')='{OWNER_SHA256}'
    ),
    report_id text COLLATE "C" NOT NULL CHECK (
        encode(sha256(convert_to(report_id,'UTF8')),'hex')='{hollow_knight_manifest.REPORT_HASH}'
    ),
    artifact_kind text NOT NULL DEFAULT 'json' CHECK (artifact_kind='json'),
    language text NOT NULL CHECK (language IN ('en','zh-CN','zh-TW')),
    original_sha256 text NOT NULL CHECK (
        original_sha256='{hollow_knight_manifest.ORIGINAL}'),
    content bytea NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 32768),
    sha256 text NOT NULL CHECK (
        sha256=encode(sha256(content),'hex') AND sha256=CASE language
        WHEN 'en' THEN '{BODY_SHA256["en"]}'
        WHEN 'zh-CN' THEN '{BODY_SHA256["zh-CN"]}'
        WHEN 'zh-TW' THEN '{BODY_SHA256["zh-TW"]}' END),
    saved_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK (isfinite(saved_at)),
    retain_until timestamptz CHECK (retain_until>saved_at AND isfinite(retain_until)),
    PRIMARY KEY (owner_user_id,report_id,language),
    FOREIGN KEY (owner_user_id,report_id,artifact_kind)
        REFERENCES gmi.automatic_report_artifacts(owner_user_id,report_id,artifact_kind)
        ON DELETE CASCADE
);
ALTER TABLE gmi.reviewed_report_editions ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.reviewed_report_editions FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.reviewed_report_editions FROM PUBLIC;
CREATE POLICY reviewed_edition_maintenance ON gmi.reviewed_report_editions
    TO gmi_schema_owner
    USING (true) WITH CHECK (true);
GRANT SELECT ON gmi.reviewed_report_editions TO gmi_auth_function_owner;
CREATE POLICY reviewed_edition_owned ON gmi.reviewed_report_editions FOR SELECT
    TO gmi_auth_function_owner USING (
        owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid);
"""

READ = f"""
CREATE FUNCTION gmi.read_reviewed_report_edition(
    p_owner uuid,p_report text,p_language text)
RETURNS bytea LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $edition$
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
       nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved reading unavailable.'; END IF;
    RETURN (SELECT e.content FROM gmi.reviewed_report_editions e
        JOIN gmi.automatic_report_artifacts a
            USING(owner_user_id,report_id,artifact_kind)
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE e.owner_user_id=p_owner AND e.report_id=p_report AND e.language=p_language
            AND r.lifecycle_state='active' AND a.sha256=e.original_sha256
            AND (e.retain_until IS NULL OR e.retain_until>clock_timestamp())
            AND EXISTS (SELECT FROM gmi.paired_followup_cases s
                WHERE s.owner_id=p_owner AND s.ordinal=72 AND s.verdict='usable'
                    AND s.settled_at IS NOT NULL AND s.stopped_at IS NOT NULL)
            AND EXISTS (SELECT FROM gmi.uniform_research_control c
                JOIN gmi.uniform_research_policies p USING(revision)
                WHERE c.singleton=1 AND c.enabled AND c.revision=39
                    AND p.sha256='{POSTREVIEW_POLICY}'
                    AND (p.policy->>'expires_at' IS NULL OR
                        (p.policy->>'expires_at')::timestamptz>clock_timestamp())
                    AND 6=(SELECT count(DISTINCT g->>'stream')
                        FROM jsonb_array_elements(p.policy->'source_grants') g
                        WHERE g->>'stream' IN ('igdb','wikidata','steam_store',
                            'steam_reviews','opencritic','itad')
                            AND (g->>'display')::boolean IS TRUE
                            AND (g->>'export')::boolean IS TRUE
                            AND (g->>'storage')::boolean IS TRUE
                            AND (g->>'expires_at' IS NULL OR
                                (g->>'expires_at')::timestamptz>clock_timestamp()))));
END;
$edition$;
"""
