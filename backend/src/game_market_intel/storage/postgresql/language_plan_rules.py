"""SC46 opt-in language routing; historical plan definitions stay unchanged.

Extend exact saved plan/query versions only. Custody, owner, phase, fee and
deadline checks remain in their original functions and grants remain unchanged.
"""

from game_market_intel.sources.igdb_language_profile import (
    LANGUAGE_FIELDS,
    PLAY_STRUCTURE_FIELDS,
)
from game_market_intel.storage.postgresql import news_competition_rules as news
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.semantic_validation_collection_rules import (
    SEMANTIC_VERSIONS,
)

# Fixed predecessor SQL; no caller-selected identifiers.
# ruff: noqa: E501
DDL = """
ALTER TABLE gmi.competition_collection_runs DROP CONSTRAINT collection_plan_version;
ALTER TABLE gmi.competition_collection_runs ADD CONSTRAINT collection_plan_version
    CHECK(COALESCE(plan->>'version','') IN (
        'strategic-competition-plan-v2','strategic-competition-plan-v3',
        'strategic-competition-plan-v5','strategic-competition-plan-v6',
        'strategic-competition-plan-v7','strategic-competition-plan-v8',
        'strategic-competition-plan-v9'));
"""
_PRIOR_VERSIONS = SEMANTIC_VERSIONS[:-1] + ",'strategic-competition-plan-v7')"
_VERSIONS = (
    _PRIOR_VERSIONS[:-1]
    + ",'strategic-competition-plan-v8','strategic-competition-plan-v9')"
)
_LIFECYCLE = "('strategic-competition-plan-v5','strategic-competition-plan-v6','strategic-competition-plan-v7')"
_LANGUAGE_LIFECYCLE = (
    _LIFECYCLE[:-1]
    + ",'strategic-competition-plan-v8','strategic-competition-plan-v9')"
)


def lifecycle(previous: str, expression: str, *, count: int) -> str:
    old = expression + "->>'version' IN " + _LIFECYCLE
    if previous.count(old) != count:
        raise ValueError("Language lifecycle predecessor differs.")
    return previous.replace(old, expression + "->>'version' IN " + _LANGUAGE_LIFECYCLE)


def validator(previous: str) -> str:
    value = replace_once(previous, _PRIOR_VERSIONS, _VERSIONS)
    value = replace_once(
        value,
        "WHEN p_plan->>'version' IN ('strategic-competition-plan-v6','strategic-competition-plan-v7') THEN 'strategic-plan-v3'",
        "WHEN p_plan->>'version' IN ('strategic-competition-plan-v6','strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9') THEN 'strategic-plan-v3'",
    )
    value = lifecycle(value, "p_plan", count=2)
    return replace_once(
        value,
        "IF p_plan->>'version' NOT IN " + _LIFECYCLE + " AND",
        "IF p_plan->>'version' NOT IN " + _LANGUAGE_LIFECYCLE + " AND",
    )


def target(previous: str) -> str:
    value = replace_once(previous, _PRIOR_VERSIONS, _VERSIONS)
    return replace_once(
        value,
        """       OR (plan->>'version'='strategic-competition-plan-v7') IS DISTINCT FROM
            (policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8'))""",
        """       OR (plan->>'version' IN ('strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9')) IS DISTINCT FROM
            (policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8'))
       OR (plan->>'version'='strategic-competition-plan-v8') IS DISTINCT FROM
            (policy->'language_profile'='"igdb-language-profile-request-v1"'::jsonb IS TRUE)
       OR (plan->>'version'='strategic-competition-plan-v9') IS DISTINCT FROM
            (policy->'language_profile'='"igdb-language-profile-request-v2"'::jsonb IS TRUE)""",
    )


def profile_query_suffix() -> str:
    return (
        "CASE WHEN plan->>'version'='strategic-competition-plan-v9' THEN E';\nfields "
        + PLAY_STRUCTURE_FIELDS.replace("'", "''")
        + ";\nlimit 1;' WHEN plan->>'version'='strategic-competition-plan-v8' THEN E';\nfields "
        + LANGUAGE_FIELDS.replace("'", "''")
        + ";\nlimit 1;' ELSE "
        + news.profile_query_suffix()
        + " END"
    )


def append(previous: str) -> str:
    return replace_once(
        lifecycle(previous, "item.plan", count=1),
        news.profile_query_suffix(),
        profile_query_suffix(),
    )


def registration(previous: str) -> str:
    return replace_once(
        previous,
        "(p_plan->>'version'='strategic-competition-plan-v7') IS DISTINCT FROM",
        "(p_plan->>'version' IN ('strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9')) IS DISTINCT FROM",
    )


def authority(previous: str) -> str:
    return lifecycle(previous, "p_plan", count=1)


def command(previous: str) -> str:
    return lifecycle(previous, "p_plan", count=1)


def saved_read(previous: str) -> str:
    return lifecycle(previous, "t.plan", count=1)


def publication(previous: str) -> str:
    value = lifecycle(previous, "p_plan", count=4)
    value = replace_once(
        value,
        "(CASE WHEN p_plan->>'version'='strategic-competition-plan-v7' THEN 'strategy_evidence_v3' ELSE 'strategy_evidence_v2' END)",
        "(CASE WHEN p_plan->>'version'='strategic-competition-plan-v9' THEN 'strategy_evidence_v7' WHEN p_plan->>'version'='strategic-competition-plan-v8' THEN 'strategy_evidence_v6' WHEN p_plan->>'version'='strategic-competition-plan-v7' THEN 'strategy_evidence_v3' ELSE 'strategy_evidence_v2' END)",
    )
    return replace_once(
        value,
        "CASE WHEN p_plan->>'version'='strategic-competition-plan-v7' THEN ARRAY['news_identities'] ELSE ARRAY[]::text[] END",
        "CASE WHEN p_plan->>'version' IN ('strategic-competition-plan-v8','strategic-competition-plan-v9') THEN ARRAY['news_identities','language_profiles'] WHEN p_plan->>'version'='strategic-competition-plan-v7' THEN ARRAY['news_identities'] ELSE ARRAY[]::text[] END",
    )


def reference(previous: str) -> str:
    value = replace_once(
        previous,
        "        AND r.plan->>'version'='strategic-competition-plan-v7'",
        """        AND r.plan->>'version'=CASE WHEN
            e.plan#>'{policy,language_profile}'='"igdb-language-profile-request-v2"'::jsonb
            THEN 'strategic-competition-plan-v9' WHEN
            e.plan#>'{policy,language_profile}'='"igdb-language-profile-request-v1"'::jsonb
            THEN 'strategic-competition-plan-v8' ELSE 'strategic-competition-plan-v7' END""",
    )
    return replace_once(
        value,
        "        AND convert_from(b.content,'UTF8')::jsonb->>'schema_version'='strategy_evidence_v3'",
        """        AND convert_from(b.content,'UTF8')::jsonb->>'schema_version'=CASE WHEN
            r.plan->>'version'='strategic-competition-plan-v9' THEN 'strategy_evidence_v7'
            WHEN r.plan->>'version'='strategic-competition-plan-v8'
            THEN 'strategy_evidence_v6' ELSE 'strategy_evidence_v3' END""",
    )
