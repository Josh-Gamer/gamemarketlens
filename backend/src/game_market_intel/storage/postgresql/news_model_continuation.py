"""Inactive C continuation: retain evidence and fixed clocks after first dispatch."""

from game_market_intel.storage.postgresql import news_absence_publication as absence
from game_market_intel.storage.postgresql import news_model_records as records
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Candidate-only helpers; no runtime grants or installation on import.
# ruff: noqa: E501
PROGRESS_SIGNATURE = "require_news_model_progress(uuid,uuid,jsonb)"
PROGRESS = """
CREATE FUNCTION gmi.require_news_model_progress(p_owner uuid,p_attempt uuid,p_state jsonb)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_progress$
DECLARE item gmi.news_model_operations%ROWTYPE; charge jsonb; fee text; selected text;
    execution gmi.model_executions%ROWTYPE; selected_count integer:=0;
BEGIN
    SELECT * INTO item FROM gmi.news_model_operations
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF item.operation_id IS NULL OR item.closed OR item.slot_released
       OR item.deadline_at<=clock_timestamp()
       OR item.binding_sha256 IS DISTINCT FROM encode(sha256(item.binding_content),'hex')
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND kind='news' AND operation_id=item.operation_id)
    THEN RAISE EXCEPTION 'News model continuation binding unavailable.'; END IF;
    FOR charge IN SELECT s FROM jsonb_array_elements(p_state->'stages') s LOOP
        IF charge->>'stage' IN('news_research','news_review') THEN
            selected_count:=selected_count+1;
            selected:=CASE charge->>'stage' WHEN 'news_research' THEN 'extraction' ELSE 'synthesis' END;
            fee:=CASE selected WHEN 'extraction' THEN item.extraction_state ELSE item.synthesis_state END;
            SELECT * INTO execution FROM gmi.model_executions
                WHERE kind='news' AND operation_id=item.operation_id AND stage=selected;
            IF fee='reserved' THEN
                IF charge->>'state' IS DISTINCT FROM 'planned' OR charge->'execution' IS DISTINCT FROM 'null'::jsonb
                   OR execution.operation_id IS NOT NULL
                THEN RAISE EXCEPTION 'News uncalled stage differs.'; END IF;
            ELSIF fee='dispatched' AND execution.operation_id IS NULL THEN
                -- The registration transaction marks fees before recording its
                -- request. Only this still-unclaimed boundary can pass.
                IF charge->>'state' IS DISTINCT FROM 'planned' OR charge->'execution' IS DISTINCT FROM 'null'::jsonb
                THEN RAISE EXCEPTION 'News registration boundary differs.'; END IF;
            ELSE
                IF execution.operation_id IS NULL OR execution.owner_user_id<>p_owner
                   OR charge#>>'{execution,kind}' IS DISTINCT FROM 'news'
                   OR charge#>'{execution,request}' IS DISTINCT FROM execution.binding
                   OR (fee='dispatched' AND COALESCE(charge->>'state','') NOT IN('claimed','dispatched'))
                   OR (fee='settled' AND (charge->>'state' IS DISTINCT FROM 'settled'
                        OR (charge->>'actual_units')::bigint IS DISTINCT FROM CASE selected
                            WHEN 'extraction' THEN item.extraction_spent ELSE item.synthesis_spent END))
                   OR fee NOT IN('dispatched','settled')
                THEN RAISE EXCEPTION 'News claimed stage differs from execution or fees.'; END IF;
            END IF;
        ELSIF charge->>'state' IS DISTINCT FROM (CASE WHEN charge->>'stage' IN('extraction','synthesis')
            THEN 'settled' ELSE 'planned' END)
        THEN RAISE EXCEPTION 'News parent or later stage differs.'; END IF;
    END LOOP;
    IF selected_count<>2 THEN RAISE EXCEPTION 'News stage pair unavailable.'; END IF;
    RETURN true;
END;
$news_progress$;
"""

KNOWN_SIGNATURE = "require_running_news_binding(uuid,uuid,uuid,bytea)"
KNOWN = replace_once(
    replace_once(
        absence.KNOWN,
        "CREATE FUNCTION gmi.require_known_news_binding(",
        "CREATE FUNCTION gmi.require_running_news_binding(",
    ),
    """       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END)""",
    """       OR gmi.require_news_model_progress(p_owner,p_attempt,attempt.state) IS DISTINCT FROM true""",
)
INPUT_SIGNATURE = "read_running_news_model_input(uuid,uuid)"
INPUT = replace_once(
    replace_once(
        replace_once(
            replace_once(
                records.REQUIRE,
                "CREATE FUNCTION gmi.require_news_model_input(p_owner uuid,p_attempt uuid,p_seconds integer)",
                "CREATE FUNCTION gmi.read_running_news_model_input(p_owner uuid,p_attempt uuid)",
            ),
            """    IF p_seconds IS NULL OR p_seconds NOT IN(300,630)
       OR gmi.require_product_job_model_phase(p_owner,p_attempt,'news') IS DISTINCT FROM true""",
            """    IF gmi.require_product_job_model_phase(p_owner,p_attempt,'news') IS DISTINCT FROM true""",
        ),
        "gmi.require_known_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content)",
        "gmi.require_running_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content)",
    ),
    "gmi.news_plan_deadline(journal.binding->'plan')<stamp+make_interval(secs=>p_seconds)",
    "gmi.news_plan_deadline(journal.binding->'plan')<=stamp",
)


def operation(previous: str) -> str:
    return replace_once(
        previous,
        """            PERFORM gmi.require_news_model_input(p_owner,linked.attempt_id,300);""",
        """            IF EXISTS(SELECT 1 FROM gmi.news_model_operations WHERE owner_user_id=p_owner
                AND attempt_id=linked.attempt_id AND operation_id=p_operation) THEN
                PERFORM gmi.read_running_news_model_input(p_owner,linked.attempt_id);
            ELSE
                PERFORM gmi.require_news_model_input(p_owner,linked.attempt_id,300);
            END IF;""",
    )
