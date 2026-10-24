"""SC42-to-successor C collection changes; no historical migration mutation.

These pure transforms are not installed or used by the runtime yet. The frozen
successor must also bind policy, source scheduling, phase/fence and model owners.
"""

from game_market_intel.sources.igdb_competitive_profile import COMPETITIVE_FIELDS
from game_market_intel.sources.igdb_news_identity import NEWS_IDENTITY_FIELDS
from game_market_intel.storage.postgresql.history_transport_rules import terminal
from game_market_intel.storage.postgresql.news_policy_rules import (
    include_news as include_news_policy,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.semantic_validation_collection_rules import (
    SEMANTIC_VERSIONS,
)

# Reviewed literals; counts protect the exact predecessor, not guessed text.
# ruff: noqa: E501


def include_news(previous: str, expression: str, *, count: int) -> str:
    old = (
        expression
        + "->>'version' IN ('strategic-competition-plan-v5','strategic-competition-plan-v6')"
    )
    new = (
        expression
        + "->>'version' IN ('strategic-competition-plan-v5','strategic-competition-plan-v6','strategic-competition-plan-v7')"
    )
    if previous.count(old) != count:
        raise ValueError("News collection predecessor differs.")
    return previous.replace(old, new)


def validator(previous: str) -> str:
    value = replace_once(
        previous,
        SEMANTIC_VERSIONS,
        SEMANTIC_VERSIONS[:-1] + ",'strategic-competition-plan-v7')",
    )
    value = replace_once(
        value,
        "WHEN p_plan->>'version'='strategic-competition-plan-v6' THEN 'strategic-plan-v3'",
        "WHEN p_plan->>'version' IN ('strategic-competition-plan-v6','strategic-competition-plan-v7') THEN 'strategic-plan-v3'",
    )
    value = include_news(value, "p_plan", count=2)
    return replace_once(
        value,
        "IF p_plan->>'version' NOT IN ('strategic-competition-plan-v5','strategic-competition-plan-v6') AND",
        "IF p_plan->>'version' NOT IN ('strategic-competition-plan-v5','strategic-competition-plan-v6','strategic-competition-plan-v7') AND",
    )


def profile_query_suffix() -> str:
    """Code-owned SQL expression shared with the native parity check."""
    return (
        "CASE WHEN plan->>'version'='strategic-competition-plan-v7' THEN E';\nfields "
        + NEWS_IDENTITY_FIELDS.replace("'", "''")
        + ";\nlimit 1;' ELSE E';\nfields "
        + COMPETITIVE_FIELDS.replace("'", "''")
        + ";\nlimit 1;' END"
    )


def append(previous: str) -> str:
    value = include_news_policy(include_news(previous, "item.plan", count=1), "policy")
    old = "E';\nfields " + COMPETITIVE_FIELDS.replace("'", "''") + ";\nlimit 1;'"
    return replace_once(value, old, profile_query_suffix())


def publication(previous: str) -> str:
    value = include_news(terminal(previous), "p_plan", count=4)
    value = replace_once(
        value,
        "document->>'schema_version' IS DISTINCT FROM 'strategy_evidence_v2'",
        "document->>'schema_version' IS DISTINCT FROM (CASE WHEN p_plan->>'version'='strategic-competition-plan-v7' THEN 'strategy_evidence_v3' ELSE 'strategy_evidence_v2' END)",
    )
    value = replace_once(
        value,
        "OR document-ARRAY['schema_version','base','collected_at','discovery','decisions',\n            'profiles','histories','collection_limitations']<>'{}'::jsonb",
        "OR document-(ARRAY['schema_version','base','collected_at','discovery','decisions',\n            'profiles','histories','collection_limitations'] || CASE WHEN p_plan->>'version'='strategic-competition-plan-v7' THEN ARRAY['news_identities'] ELSE ARRAY[]::text[] END)<>'{}'::jsonb",
    )
    return replace_once(
        value,
        "    collected:=(document->>'collected_at')::timestamptz;",
        "    PERFORM gmi.validate_competition_news_identities(p_plan,document);\n    collected:=(document->>'collected_at')::timestamptz;",
    )
