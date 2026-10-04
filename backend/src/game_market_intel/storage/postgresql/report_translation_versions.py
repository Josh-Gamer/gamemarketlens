"""Forward-only language revisions over unchanged translation accounting."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

DDL = """
ALTER TABLE gmi.report_translation_artifacts
    DROP CONSTRAINT report_translation_artifacts_pkey;
ALTER TABLE gmi.report_translation_artifacts
    ADD PRIMARY KEY(owner_user_id,report_id,attempt_id);
DROP INDEX gmi.ix_report_translation_attempts_live;
CREATE UNIQUE INDEX ix_report_translation_attempts_live ON
    gmi.report_translation_attempts(owner_user_id,report_id)
    WHERE progress NOT IN (
        'completed','failed_before_dispatch','failed_after_settlement');
CREATE INDEX ix_report_translation_attempts_language ON
    gmi.report_translation_attempts(
        owner_user_id,report_id,(binding->>'language'),created_at DESC,attempt_id DESC);
"""


def version_command(predecessor: str) -> str:
    """Extend the admitted predecessor; never rewrite historical migration input."""
    body = replace_once(
        predecessor,
        "CREATE OR REPLACE FUNCTION gmi.report_translation_command(",
        "CREATE OR REPLACE FUNCTION gmi.report_translation_version_command(",
    )
    body = replace_once(
        body,
        "p_amount bigint, p_payload bytea)",
        "p_amount bigint, p_payload bytea, p_language text, p_mode text)",
    )
    body = replace_once(
        body,
        "       OR (p_action<>'complete' AND p_payload IS NOT NULL)",
        """       OR (p_action<>'complete' AND p_payload IS NOT NULL)
       OR p_language IS NULL OR p_language NOT IN ('en','zh-CN','zh-TW')
       OR (p_action='reserve' AND
           (p_mode IS NULL OR p_mode NOT IN ('add','retry','retranslate')))
       OR (p_action<>'reserve' AND p_mode IS NOT NULL)
       OR (p_binding IS NOT NULL AND
           p_binding->>'language' IS DISTINCT FROM p_language)""",
    )
    body = replace_once(
        body,
        "        WHERE attempt_id=p_attempt AND owner_user_id=p_owner "
        "AND report_id=p_report;",
        "        WHERE attempt_id=p_attempt AND owner_user_id=p_owner "
        "AND report_id=p_report\n"
        "          AND binding->>'language'=p_language;",
    )
    body = replace_once(
        body,
        """        IF p_attempt IS NULL THEN
            SELECT * INTO item FROM gmi.report_translation_attempts
                WHERE owner_user_id=p_owner AND report_id=p_report
                ORDER BY created_at DESC,attempt_id DESC LIMIT 1;""",
        """        IF p_attempt IS NULL THEN
            SELECT * INTO item FROM gmi.report_translation_attempts
                WHERE owner_user_id=p_owner AND report_id=p_report
                  AND binding->>'language'=p_language
                ORDER BY created_at DESC,attempt_id DESC LIMIT 1;""",
    )
    body = replace_once(
        body,
        """               OR original_json->'descriptor'->>'report_language'
                    IS DISTINCT FROM p_binding->>'language'
               OR report_row.regeneration_descriptor->>'report_language'
                    IS DISTINCT FROM p_binding->>'language'
               OR original_json ? 'presentation'""",
        """               OR original_json->'descriptor'->>'report_language'
                    IS DISTINCT FROM report_row.regeneration_descriptor->>'report_language'
               OR original_json ? 'presentation' OR original_json ? 'reader_language'""",  # noqa: E501
    )
    body = replace_once(
        body,
        """            SELECT * INTO previous FROM gmi.report_translation_attempts
                WHERE owner_user_id=p_owner AND report_id=p_report
                ORDER BY created_at DESC,attempt_id DESC LIMIT 1;
            IF item.attempt_id IS NOT NULL
               OR (previous.attempt_id IS NULL AND p_prior IS NOT NULL)
               OR (previous.attempt_id IS NOT NULL AND (
                    p_prior IS DISTINCT FROM previous.attempt_id OR
                    previous.progress NOT IN ('failed_before_dispatch','failed_after_settlement')))""",  # noqa: E501
        """            SELECT * INTO previous FROM gmi.report_translation_attempts
                WHERE owner_user_id=p_owner AND report_id=p_report
                  AND binding->>'language'=p_language
                ORDER BY created_at DESC,attempt_id DESC LIMIT 1;
            IF item.attempt_id IS NOT NULL
               OR EXISTS(SELECT 1 FROM gmi.report_translation_attempts
                   WHERE owner_user_id=p_owner AND report_id=p_report
                     AND progress IN ('reserved','dispatched','settled','uncertain'))
               OR (previous.attempt_id IS NULL AND
                   (p_prior IS NOT NULL OR p_mode<>'add'))
               OR (previous.attempt_id IS NOT NULL AND (
                    p_prior IS DISTINCT FROM previous.attempt_id
                    OR p_mode='add'
                    OR (p_mode='retry' AND previous.progress NOT IN (
                        'failed_before_dispatch','failed_after_settlement')
                        AND NOT (previous.progress='completed' AND EXISTS(
                            SELECT 1 FROM gmi.report_translation_artifacts a
                            WHERE a.attempt_id=previous.attempt_id
                              AND (convert_from(a.content,'UTF8')::jsonb->'presentation'->>'coverage'='partial'
                                OR convert_from(a.content,'UTF8')::jsonb->'presentation'->>'version'='joint-report-translation-v1'))))
                    OR (p_mode='retranslate' AND previous.progress<>'completed')))""",  # noqa: E501
    )
    return body


READ = """
CREATE FUNCTION gmi.read_report_translation_version(
    p_owner uuid,p_report text,p_language text,p_revision uuid
) RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_version_read$
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_language IS NULL OR p_language NOT IN ('en','zh-CN','zh-TW')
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
          AND t.binding->>'language'=p_language
          AND (p_revision IS NULL OR t.attempt_id=p_revision)
          AND t.artifact_sha256=a.sha256
        -- Partial publication never displaces a complete current revision.
        ORDER BY
          (convert_from(a.content,'UTF8')::jsonb->'presentation'->>'coverage'='complete') DESC,
          t.created_at DESC,t.attempt_id DESC
        LIMIT 1);
END;
$translation_version_read$;
"""  # noqa: E501

REVISIONS = """
CREATE FUNCTION gmi.list_report_translation_revisions(
    p_owner uuid,p_report text,p_language text,p_before uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_revision_list$
DECLARE
    cursor_row gmi.report_translation_attempts%ROWTYPE;
    rows jsonb;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_language IS NULL OR p_language NOT IN ('en','zh-CN','zh-TW')
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.automatic_reports
        WHERE owner_user_id=p_owner AND report_id=p_report AND lifecycle_state='active')
    THEN RETURN NULL; END IF;
    IF p_before IS NOT NULL THEN
        SELECT * INTO cursor_row FROM gmi.report_translation_attempts
            WHERE attempt_id=p_before AND owner_user_id=p_owner AND report_id=p_report
              AND binding->>'language'=p_language AND progress='completed';
        IF cursor_row.attempt_id IS NULL THEN RETURN NULL; END IF;
    END IF;
    SELECT COALESCE(jsonb_agg(to_jsonb(x) ORDER BY x.created_at DESC,x.revision_id DESC),'[]'::jsonb)
        INTO rows FROM (
        SELECT t.attempt_id AS revision_id,t.created_at,t.updated_at AS completed_at,
            (convert_from(a.content,'UTF8')::jsonb->'presentation'->>'coverage') AS coverage,
            (convert_from(a.content,'UTF8')::jsonb->'presentation'->>'version') AS version
        FROM gmi.report_translation_artifacts a
        JOIN gmi.report_translation_attempts t USING(attempt_id)
        WHERE a.owner_user_id=p_owner AND a.report_id=p_report
          AND t.owner_user_id=p_owner AND t.report_id=p_report
          AND t.binding->>'language'=p_language AND t.progress='completed'
          AND t.artifact_sha256=a.sha256
          AND (p_before IS NULL OR
              (t.created_at,t.attempt_id)<(cursor_row.created_at,cursor_row.attempt_id))
        ORDER BY t.created_at DESC,t.attempt_id DESC LIMIT 21
    ) x;
    RETURN rows;
END;
$translation_revision_list$;
"""  # noqa: E501
