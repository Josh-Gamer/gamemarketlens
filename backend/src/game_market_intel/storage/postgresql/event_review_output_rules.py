"""SC63. Admit one larger event-review output while retaining the frozen quote."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def validate_news_output(previous: str) -> str:
    """Use the validated strategy quote as the template for the larger review."""
    start = (
        "        -- Reuse the current model/rate/output allowlist "
        "without configuring it."
    )
    end = (
        "                jsonb_set(p_policy-'strategic_wait','{strategy_cost}',"
        "p_policy#>'{news,cost}'),\n                statement_timestamp()));"
    )
    value = replace_once(
        previous,
        start,
        """        IF p_policy->>'version'='uniform-research-policy-v9'
            AND p_policy#>>'{strategy_cost,version}'='strategic-core-gpt6-v3'
            AND p_policy#>>'{strategy_cost,model}'='gpt-6-luna'
            AND p_policy#>'{strategy_cost,synthesis_output}'='8192'::jsonb
            AND p_policy#>'{news,cost,synthesis_output}'='16384'::jsonb THEN
            IF p_policy#>'{news,cost}' IS DISTINCT FROM
                jsonb_set(p_policy->'strategy_cost','{synthesis_output}','16384'::jsonb)
            THEN RAISE EXCEPTION 'Event review policy differs from its funded cost.';"""
        " END IF;\n        ELSE",
    )
    return replace_once(value, end, end + "\n        END IF;")
