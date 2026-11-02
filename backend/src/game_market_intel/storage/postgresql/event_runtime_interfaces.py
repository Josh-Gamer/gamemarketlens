"""Mixed publication entry points; definitions alone grant no runtime access.

The successor installer must verify private helper bodies and preserve existing
entry-point owners/ACLs. Only capture is a new interface; legacy publication and
read signatures retain their old paths for unchanged v1 stored bytes.
"""

from game_market_intel.research_reports.saved_events import MAX_SAVED_EVENTS_BYTES
from game_market_intel.storage.postgresql import event_reviewed_publication as reviewed
from game_market_intel.storage.postgresql import (
    news_absence_publication as legacy_absence,
)
from game_market_intel.storage.postgresql import (
    news_reviewed_publication as legacy_reviewed,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL only; no caller-selected identifier.
# ruff: noqa: E501

CAPTURE_SIGNATURE = "capture_event_publication(uuid,uuid,integer,boolean)"
CAPTURE = (
    """
CREATE FUNCTION gmi.capture_event_publication(p_owner uuid,p_run uuid,p_revision integer,p_reviewed boolean)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $event_publication_capture$
DECLARE item gmi.news_collection_runs%ROWTYPE; state jsonb; completion jsonb;
    journal jsonb; web jsonb; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_revision IS NULL OR p_reviewed IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Event publication capture unavailable.'; END IF;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
    IF item.run_id IS NULL OR gmi.require_product_job_execution(p_owner,item.attempt_id,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Event publication execution unavailable.'; END IF;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR SHARE;
    PERFORM operation_id FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id ORDER BY operation_id FOR SHARE;
    IF item.revision IS DISTINCT FROM p_revision OR item.state IS DISTINCT FROM 'known'
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_research_plans
            WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id
                AND plan->>'version'='automatic-research-plan-v7')
    THEN RAISE EXCEPTION 'Event publication capture changed.'; END IF;
    IF p_reviewed THEN
        completion:=gmi.capture_news_model_completion(p_owner,item.attempt_id);
        IF completion->>'version' IS DISTINCT FROM 'news-completion-input-v2'
        THEN RAISE EXCEPTION 'Event completion format differs.'; END IF;
        state:=completion->'attempt';
    ELSE
        PERFORM gmi.read_event_absence_input_internal(p_owner,item.attempt_id);
        SELECT a.state INTO state FROM gmi.daily_product_attempts a
            WHERE a.owner_user_id=p_owner AND a.attempt_id=item.attempt_id;
    END IF;
"""
    + reviewed.COLLECTION
    + """
    SELECT COALESCE(jsonb_agg(record ORDER BY
        CASE record#>>'{binding,request,version}' WHEN 'official-web-search-v1' THEN 0 ELSE 1 END),'[]'::jsonb)
        INTO web FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id;
    stamp:=CASE WHEN p_reviewed THEN (completion->>'captured_at')::timestamptz ELSE clock_timestamp() END;
    RETURN jsonb_build_object('collection',journal,'web',web,'attempt',state,
        'completion',completion,'captured_at',gmi.news_binding_time(stamp));
END;
$event_publication_capture$;
"""
)

REVIEWED = replace_once(
    legacy_reviewed.PUBLISH,
    "\nBEGIN\n",
    f"""
BEGIN
    IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND {MAX_SAVED_EVENTS_BYTES}
    THEN RAISE EXCEPTION 'Event publication payload unavailable.'; END IF;
    IF convert_from(p_payload,'UTF8')::jsonb->>'schema_version'='saved-news-outcome-v2' THEN
        RETURN gmi.publish_reviewed_events_internal(p_owner,p_run,p_revision,p_payload);
    END IF;
""",
)
ABSENCE = replace_once(
    legacy_absence.PUBLISH,
    "\nBEGIN\n",
    f"""
BEGIN
    IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND {MAX_SAVED_EVENTS_BYTES}
    THEN RAISE EXCEPTION 'Event publication payload unavailable.'; END IF;
    IF convert_from(p_payload,'UTF8')::jsonb->>'schema_version'='saved-news-outcome-v2' THEN
        RETURN gmi.publish_event_absence_internal(p_owner,p_run,p_revision,p_payload);
    END IF;
""",
)
READ = replace_once(
    legacy_absence.READ,
    "    -- Select before validating; a corrupt latest outcome cannot fall back silently.",
    """    -- Route the exact selected run; a corrupt newest result cannot fall back.
    IF EXISTS(SELECT 1 FROM gmi.saved_news_outcomes s WHERE s.owner_user_id=p_owner
        AND s.report_id=p_report AND s.run_id=selected_run AND s.seal->>'version'='news-journal-seal-v2') THEN
        RETURN QUERY SELECT * FROM gmi.read_saved_reviewed_events_internal(p_owner,p_report,selected_run);
        RETURN;
    ELSIF EXISTS(SELECT 1 FROM gmi.saved_news_outcomes s WHERE s.owner_user_id=p_owner
        AND s.report_id=p_report AND s.run_id=selected_run AND s.seal->>'version'='event-absence-seal-v1') THEN
        RETURN QUERY SELECT * FROM gmi.read_saved_event_absence_internal(p_owner,p_report,selected_run);
        RETURN;
    END IF;
    -- Legacy selection still validates its original owned collection.""",
)


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (CAPTURE_SIGNATURE, CAPTURE),
        (legacy_reviewed.SIGNATURE, REVIEWED),
        (legacy_absence.PUBLISH_SIGNATURE, ABSENCE),
        (legacy_absence.READ_SIGNATURE, READ),
    )
