"""Inactive C completion capture; settled fees never substitute for results.

The current worker recaptures source custody, both terminal observations and the
daily journal in one protected read. No artifact, completion seal or report is
published here; the eventual publication must recapture this evidence atomically.
"""

from game_market_intel.storage.postgresql import news_model_continuation as running
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed candidate SQL, with no runtime grants or installation on import.
# ruff: noqa: E501
PROGRESS_SIGNATURE = "require_completed_news_progress(uuid,uuid,jsonb)"
PROGRESS = """
CREATE FUNCTION gmi.require_completed_news_progress(p_owner uuid,p_attempt uuid,p_state jsonb)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_completed_progress$
DECLARE item gmi.news_model_operations%ROWTYPE; charge jsonb; selected text;
    execution gmi.model_executions%ROWTYPE; spent bigint; selected_count integer:=0;
BEGIN
    SELECT * INTO item FROM gmi.news_model_operations
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF item.operation_id IS NULL OR NOT item.closed OR NOT item.slot_released
       OR item.extraction_state IS DISTINCT FROM 'settled' OR item.synthesis_state IS DISTINCT FROM 'settled'
       OR item.deadline_at<=clock_timestamp()
       OR item.binding_sha256 IS DISTINCT FROM encode(sha256(item.binding_content),'hex')
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR p_state->>'news_absence' IS NOT NULL OR p_state->>'result' IS NOT NULL
       OR p_state->>'closed_at' IS NOT NULL
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND kind='news' AND operation_id=item.operation_id)
       OR (SELECT count(*) FROM gmi.model_executions WHERE kind='news' AND operation_id=item.operation_id)<>2
    THEN RAISE EXCEPTION 'News completed model binding unavailable.'; END IF;
    FOR charge IN SELECT s FROM jsonb_array_elements(p_state->'stages') s LOOP
        IF charge->>'stage' IN('news_research','news_review') THEN
            selected_count:=selected_count+1;
            selected:=CASE charge->>'stage' WHEN 'news_research' THEN 'extraction' ELSE 'synthesis' END;
            spent:=CASE selected WHEN 'extraction' THEN item.extraction_spent ELSE item.synthesis_spent END;
            SELECT * INTO execution FROM gmi.model_executions
                WHERE kind='news' AND operation_id=item.operation_id AND stage=selected;
            IF execution.operation_id IS NULL OR execution.owner_user_id IS DISTINCT FROM p_owner
               OR execution.remote_status IS DISTINCT FROM 'completed'
               OR execution.response_id IS NULL OR execution.observation IS NULL
               OR execution.observation->>'status' IS DISTINCT FROM 'completed'
               OR execution.observation->>'response_id' IS DISTINCT FROM execution.response_id
               OR execution.observation->'binding' IS DISTINCT FROM execution.binding
               OR execution.binding->>'operation_id' IS DISTINCT FROM item.operation_id::text
               OR execution.binding->>'stage' IS DISTINCT FROM selected
               OR execution.binding->>'model' IS DISTINCT FROM item.policy->>'model'
               OR charge->>'state' IS DISTINCT FROM 'settled'
               OR charge#>>'{execution,kind}' IS DISTINCT FROM 'news'
               OR charge#>'{execution,request}' IS DISTINCT FROM execution.binding
               OR charge->'cost_policy' IS DISTINCT FROM item.policy
               OR spent IS NULL OR (charge->>'actual_units')::bigint IS DISTINCT FROM spent
               OR charge->>'claimed_at' IS NULL OR charge->>'settled_at' IS NULL
               OR (charge->>'claimed_at')::timestamptz<item.created_at
               OR (charge->>'settled_at')::timestamptz<(charge->>'claimed_at')::timestamptz
               OR (charge->>'settled_at')::timestamptz>item.closed_at
               OR execution.updated_at>item.closed_at
            THEN RAISE EXCEPTION 'News completed role differs from stored evidence.'; END IF;
        ELSIF charge->>'state' IS DISTINCT FROM (CASE WHEN charge->>'stage' IN('extraction','synthesis')
            THEN 'settled' ELSE 'planned' END)
        THEN RAISE EXCEPTION 'News completed parent or later stage differs.'; END IF;
    END LOOP;
    IF selected_count<>2 THEN RAISE EXCEPTION 'News completed pair unavailable.'; END IF;
    RETURN true;
END;
$news_completed_progress$;
"""

KNOWN_SIGNATURE = "require_completed_news_binding(uuid,uuid,uuid,bytea)"
KNOWN = replace_once(
    replace_once(
        running.KNOWN,
        "CREATE FUNCTION gmi.require_running_news_binding(",
        "CREATE FUNCTION gmi.require_completed_news_binding(",
    ),
    "gmi.require_news_model_progress(p_owner,p_attempt,attempt.state)",
    "gmi.require_completed_news_progress(p_owner,p_attempt,attempt.state)",
)
INPUT_SIGNATURE = "read_completed_news_model_input(uuid,uuid)"
INPUT = replace_once(
    replace_once(
        running.INPUT,
        "CREATE FUNCTION gmi.read_running_news_model_input(",
        "CREATE FUNCTION gmi.read_completed_news_model_input(",
    ),
    "gmi.require_running_news_binding(",
    "gmi.require_completed_news_binding(",
)
SIGNATURE = "capture_news_model_completion(uuid,uuid)"
CAPTURE = """
CREATE FUNCTION gmi.capture_news_model_completion(p_owner uuid,p_attempt uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_completion_capture$
DECLARE records bytea; item gmi.news_model_operations%ROWTYPE; state jsonb; observations jsonb; stamp timestamptz;
BEGIN
    -- This recaptures source permissions, saved bytes, current policy, session,
    -- execution lease and known completion. No network wait or fee mutation.
    records:=gmi.read_completed_news_model_input(p_owner,p_attempt);
    SELECT * INTO item FROM gmi.news_model_operations WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT jsonb_agg(observation ORDER BY stage) INTO observations FROM gmi.model_executions
        WHERE owner_user_id=p_owner AND kind='news' AND operation_id=item.operation_id;
    stamp:=clock_timestamp();
    IF stamp>=item.deadline_at OR item.closed_at>stamp
       OR item.binding->>'records_sha256' IS DISTINCT FROM encode(sha256(records),'hex')
    THEN RAISE EXCEPTION 'News completion captured input or clock differs.'; END IF;
    RETURN jsonb_build_object('version','news-completion-input-v1',
        'binding',item.binding,'records',convert_from(records,'UTF8')::jsonb,
        'attempt',state,'observations',observations,
        'spent_usd_nano',jsonb_build_array(item.extraction_spent,item.synthesis_spent),
        'closed_at',gmi.news_binding_time(item.closed_at),'captured_at',gmi.news_binding_time(stamp));
END;
$news_completion_capture$;
"""
