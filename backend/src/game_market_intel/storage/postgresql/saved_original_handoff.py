"""Recover a settled original before its worker records the handoff."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact SQL fragments from the versioned database contract.
# ruff: noqa: E501

SAVED_ORIGINAL = """
IF plan->>'version'='automatic-research-plan-v7' AND core_completed=0
    AND jsonb_typeof(original)='object' THEN
    RETURN COALESCE(commercial_ready AND NOT original_missing
        AND j.report_id IS NULL AND a->>'result' IS NULL
        AND checkpoint_value#>>'{current,phase}'='research'
        AND (checkpoint_value#>>'{current,started_at}')::timestamptz
            <= (original->>'bound_at')::timestamptz
        AND (original->>'bound_at')::timestamptz <= stamp
        AND stamp < (checkpoint_value#>>'{current,deadline_at}')::timestamptz
        AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(stages) s
            WHERE s->>'state' IS DISTINCT FROM CASE WHEN s->>'stage' IN ('extraction','synthesis')
                  THEN 'settled' ELSE 'planned' END)
        AND (SELECT count(*) FROM gmi.daily_product_operations
             WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)=1
        AND EXISTS (
            SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.research_cost_operations m ON m.owner_user_id=o.owner_user_id AND m.operation_id=o.operation_id
            WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='research'
              AND m.closed AND m.slot_released AND m.extraction_state='settled' AND m.synthesis_state='settled'
              AND (SELECT count(DISTINCT e.stage) FROM jsonb_array_elements(stages) s
                   JOIN gmi.model_executions e ON e.owner_user_id=o.owner_user_id AND e.kind='research'
                       AND e.operation_id=o.operation_id AND e.stage=s->>'stage'
                       AND e.binding=s#>'{execution,request}'
                   WHERE e.stage IN ('extraction','synthesis') AND s#>>'{execution,kind}'='research'
                     AND s->'cost_policy'=m.policy AND e.remote_status='completed'
                     AND e.response_id=e.observation->>'response_id' AND e.binding=e.observation->'binding'
                     AND e.observation->>'status'='completed'
                     AND (s->>'actual_units')::bigint=CASE e.stage WHEN 'extraction' THEN m.extraction_spent ELSE m.synthesis_spent END)=2)
        AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_runs WHERE owner_user_id=j.owner_user_id AND product_attempt_id=j.request_id)
        AND NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
        AND NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
        AND (plan->'translation_cost'='null'::jsonb OR EXISTS(
            SELECT 1 FROM gmi.report_translation_control WHERE singleton=1 AND enabled AND policy=plan->'translation_cost')),false);
END IF;
"""


def resumable(previous: str) -> str:
    untouched = "        IF plan->>'version' IN('automatic-research-plan-v6','automatic-research-plan-v7') AND core_completed=0 THEN"
    return replace_once(previous, untouched, SAVED_ORIGINAL + untouched)
