"""Inactive C late-cost recovery through existing bounded recovery owners.

These exact successors add no provider request, retry, publication or grant.
Frozen historical migrations remain unchanged; adoption belongs to SC43.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed SQL literals retain the existing locks, clocks and accounting guards.
# ruff: noqa: E501
CONSTRAINTS = ("model_cost_recoveries_kind_check", "model_recovery_jobs_kind_check")
DDL = """
ALTER TABLE gmi.model_cost_recoveries DROP CONSTRAINT model_cost_recoveries_kind_check;
ALTER TABLE gmi.model_cost_recoveries ADD CONSTRAINT model_cost_recoveries_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
ALTER TABLE gmi.model_recovery_jobs DROP CONSTRAINT model_recovery_jobs_kind_check;
ALTER TABLE gmi.model_recovery_jobs ADD CONSTRAINT model_recovery_jobs_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
"""


def inspect(previous: str) -> str:
    return replace_once(
        previous,
        """    ELSIF p_kind='strategy' THEN
        SELECT to_jsonb(t)-ARRAY['session_id','credential_digest','session_policy']""",
        """    ELSIF p_kind='news' THEN
        SELECT to_jsonb(t)-ARRAY['session_id','credential_digest','session_policy','binding_content']
        INTO item FROM gmi.news_model_operations t WHERE operation_id=p_operation;
    ELSIF p_kind='strategy' THEN
        SELECT to_jsonb(t)-ARRAY['session_id','credential_digest','session_policy']""",
    )


def reconcile(previous: str) -> str:
    value = replace_once(
        previous,
        "p_kind NOT IN ('research','translation','strategy')",
        "p_kind NOT IN ('research','translation','strategy','news')",
    )
    value = replace_once(
        value,
        """    ELSIF p_kind='research' THEN
        IF p_stage NOT IN ('extraction','synthesis') OR item->>'closed'<>'true'""",
        """    ELSIF p_kind IN('research','news') THEN
        IF p_stage NOT IN ('extraction','synthesis') OR item->>'closed'<>'true'""",
    )
    return replace_once(
        value,
        """    ELSIF p_kind='research' THEN
        IF p_stage='extraction' THEN""",
        """    ELSIF p_kind='news' THEN
        IF p_stage='extraction' THEN
            UPDATE gmi.news_model_operations SET extraction_state='settled',
                extraction_spent=amount,slot_released=slot_done OR slot_previously_released
                WHERE operation_id=p_operation;
        ELSE
            UPDATE gmi.news_model_operations SET synthesis_state='settled',
                synthesis_spent=amount,slot_released=slot_done OR slot_previously_released
                WHERE operation_id=p_operation;
        END IF;
    ELSIF p_kind='research' THEN
        IF p_stage='extraction' THEN""",
    )


def pending(previous: str) -> str:
    return replace_once(
        previous,
        """            SELECT 'strategy',run_id FROM gmi.strategy_attempts
                WHERE slot_released AND state='uncertain') pending""",
        """            SELECT 'news',operation_id FROM gmi.news_model_operations
                WHERE closed AND slot_released
                    AND (extraction_state='dispatched' OR synthesis_state='dispatched')
            UNION ALL
            SELECT 'strategy',run_id FROM gmi.strategy_attempts
                WHERE slot_released AND state='uncertain') pending""",
    )


def close(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb_array_length(attempt.state->'stages') NOT BETWEEN 1 AND 5",
        """jsonb_array_length(attempt.state->'stages') NOT BETWEEN 1 AND
            (CASE WHEN attempt.state#>>'{execution_budget,version}'='automatic-product-v4' THEN 7 ELSE 5 END)""",
    )
    return replace_once(
        value,
        """        ELSIF kind_name='translation' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t""",
        """        ELSIF kind_name='news' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.news_model_operations t
                WHERE operation_id=operation AND owner_user_id=p_owner;
        ELSIF kind_name='translation' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t""",
    )


def expiry(previous: str) -> str:
    return replace_once(
        previous,
        """                ELSIF kind_name='translation' THEN
                    SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t""",
        """                ELSIF kind_name='news' THEN
                    SELECT to_jsonb(t) INTO item FROM gmi.news_model_operations t
                        WHERE operation_id=operation;
                ELSIF kind_name='translation' THEN
                    SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t""",
    )
