"""Isolated successor definitions for an original, still-live selected-language request."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Catalog anchors and fixed SQL, never caller-supplied identifiers.
# ruff: noqa: E501


def news_reference(body: str) -> str:
    checked = "    SELECT * INTO saved FROM gmi.saved_news_outcomes"
    return replace_once(
        body,
        checked,
        """    IF NOT EXISTS(SELECT 1 FROM gmi.saved_news_outcomes s
        WHERE s.owner_user_id=j.owner_user_id AND s.attempt_id=j.request_id) THEN
        completion:=gmi.product_job_interrupted_review_reference(j,p_at);
        IF completion IS NOT NULL THEN RETURN completion; END IF;
    END IF;
"""
        + checked,
    )


def strategy_reference(body: str) -> str:
    checked = "    IF j.kind IS DISTINCT FROM 'report'"
    return replace_once(
        body,
        checked,
        """    reference:=gmi.product_job_interrupted_review_reference(j,p_at);
    IF reference IS NOT NULL THEN
        SELECT a.state INTO state FROM gmi.daily_product_attempts a
            WHERE a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id;
        IF (SELECT count(*) FROM jsonb_array_elements(state->'stages') s
            WHERE s->>'stage' IN ('strategic_synthesis','strategic_review')
            AND s->>'state'='planned' AND s->>'execution' IS NULL AND s->>'actual_units' IS NULL)<>2
           OR EXISTS(SELECT 1 FROM gmi.strategy_attempts m JOIN gmi.daily_product_operations o
                 ON (o.owner_user_id,o.operation_id)=(m.owner_user_id,m.run_id)
                 WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id)
        THEN RAISE EXCEPTION 'Omitted strategy already executed.'; END IF;
        RETURN reference||jsonb_build_object('kind','strategy_omitted');
    END IF;
"""
        + checked,
    )


def validate_checkpoint(body: str) -> str:
    body = replace_once(
        body,
        """OR (expected_kind='news' AND reference->>'kind'='news_absence'))""",
        """OR (expected_kind='news' AND reference->>'kind' IN('news_absence','news_output_limit'))
                OR (expected_kind='strategy' AND reference->>'kind'='strategy_omitted'))""",
    )
    body = replace_once(
        body,
        """allowed:=CASE WHEN reference->>'kind'='news_absence'""",
        """allowed:=CASE WHEN reference->>'kind'='strategy_omitted' THEN ARRAY['planned']
            WHEN reference->>'kind'='news_absence'""",
    )
    return replace_once(
        body,
        """reference->>'kind' NOT IN('news','news_absence')""",
        """reference->>'kind' NOT IN('news','news_absence','news_output_limit')""",
    )


def handoff_news(body: str) -> str:
    body = replace_once(
        body,
        "IN('news','news_absence')",
        "IN('news','news_absence','news_output_limit')",
    )
    checked = "    finished:=(value->'current')"
    return replace_once(
        body,
        checked,
        """    IF reference->>'kind'='news_output_limit' AND
        gmi.product_job_official_web_calls_ready((SELECT a.state FROM gmi.daily_product_attempts a
            WHERE a.owner_user_id=p_owner AND a.attempt_id=p_request)) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Interrupted review requires posted source accounting.'; END IF;
"""
        + checked,
    )


def transition_guard(body: str) -> str:
    checked = "checkpoint_value#>>'{completed,-1,reference,kind}' NOT IN('news','news_absence')"
    return replace_once(
        body,
        checked,
        "checkpoint_value#>>'{completed,-1,reference,kind}' NOT IN('news','news_absence','news_output_limit')",
    )


def require_model_phase(body: str) -> str:
    # Preserve the ordinary phase, budget and session checks below.
    checked = "    IF p_kind IN('strategy','translation') AND EXISTS("
    return replace_once(
        body,
        checked,
        """    IF EXISTS(SELECT 1 FROM jsonb_array_elements(value->'completed') c
        WHERE c#>>'{reference,kind}'='news_output_limit') AND (
        p_kind IS DISTINCT FROM 'translation' OR value#>>'{completed,-1,reference,kind}' IS DISTINCT FROM 'strategy_omitted'
        OR gmi.product_job_official_web_calls_ready(state) IS DISTINCT FROM true)
    THEN RAISE EXCEPTION 'Only the selected language may follow the interrupted review.'; END IF;
"""
        + checked,
    )
