"""Mixed-C successors keep Steam custody without requiring Steam evidence.

The original v1 reader and historical migration stay unchanged. Empty, known
Steam results are allowed only for the mixed caller, which must independently
require substantive evidence across the full retained source inventory.
"""

from game_market_intel.storage.postgresql import news_model_records as records
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Closed predecessor literals, never caller-selected SQL.
# ruff: noqa: E501


def binding(previous: str) -> str:
    """Extend the commercial guard with the exact web plan/policy pair."""
    value = replace_once(
        previous,
        "NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
        "NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7')",
    )
    return replace_once(
        value,
        """(CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
                THEN 'uniform-research-policy-v8' ELSE 'uniform-research-policy-v7' END)""",
        """(CASE execution.plan->>'version'
                WHEN 'automatic-research-plan-v7' THEN 'uniform-research-policy-v9'
                WHEN 'automatic-research-plan-v6' THEN 'uniform-research-policy-v8'
                ELSE 'uniform-research-policy-v7' END)""",
    )


SIGNATURE = "read_event_steam_input_internal(uuid,uuid,boolean)"


def _reader() -> str:
    value = records.REQUIRE
    for old, new in (
        (
            "CREATE FUNCTION gmi.require_news_model_input(p_owner uuid,p_attempt uuid,p_seconds integer)",
            "CREATE FUNCTION gmi.read_event_steam_input_internal(p_owner uuid,p_attempt uuid,p_running boolean)",
        ),
        (
            "IF p_seconds IS NULL OR p_seconds NOT IN(300,630)",
            "IF p_running IS NULL",
        ),
        (
            """gmi.require_known_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content) IS DISTINCT FROM true
       OR journal.binding->'plan' IS NULL OR journal.binding->'plan'='null'::jsonb""",
            """(CASE WHEN p_running THEN
            gmi.require_running_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content)
            ELSE gmi.require_known_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content) END)
            IS DISTINCT FROM true
       OR journal.binding->'plan' IS NULL""",
        ),
        (
            """IF journal.updated_at>stamp
       OR gmi.news_plan_deadline(journal.binding->'plan')<stamp+make_interval(secs=>p_seconds)""",
            """IF journal.updated_at>stamp""",
        ),
        (
            "jsonb_array_length(journal.binding#>'{plan,sources}')",
            "jsonb_array_length(COALESCE(journal.binding#>'{plan,sources}','[]'::jsonb))",
        ),
        (
            "FOR source IN SELECT s FROM jsonb_array_elements(journal.binding#>'{plan,sources}') s LOOP",
            "FOR source IN SELECT s FROM jsonb_array_elements(COALESCE(journal.binding#>'{plan,sources}','[]'::jsonb)) s LOOP",
        ),
        (
            "IF jsonb_array_length(records) NOT BETWEEN 1 AND 20",
            "IF jsonb_array_length(records) NOT BETWEEN 0 AND 20",
        ),
        (
            "RETURN gmi.news_binding_canonical(records,0);",
            "RETURN gmi.news_binding_canonical(COALESCE(records,'[]'::jsonb),0);",
        ),
    ):
        value = replace_once(value, old, new)
    return value


READ = _reader()
