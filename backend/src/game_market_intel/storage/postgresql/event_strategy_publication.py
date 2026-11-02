"""Inactive mixed-event strategic publication successors.

Accept v7 only with its independent event and commercial custody. Legacy
formats, model guards, settled fees and atomic handoff remain authoritative.
The enclosing installer must admit exact bodies and verify its private catalog.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Frozen predecessor SQL, never request-selected statements.
# ruff: noqa: E501


def sources(previous: str) -> str:
    value = replace_once(
        previous,
        "value jsonb; phases jsonb:='[]'::jsonb; news_at timestamptz;",
        "value jsonb; phases jsonb:='[]'::jsonb; news_at timestamptz; context jsonb;",
    )
    value = replace_once(
        value,
        "    IF execution.attempt_id IS NULL\n",
        """    context:=CASE WHEN execution.plan->>'version'='automatic-research-plan-v7'
        THEN p_news->'collection' ELSE p_news END;
    IF execution.plan->>'version'='automatic-research-plan-v7' AND
        (p_news->>'schema_version' IS DISTINCT FROM 'saved-news-outcome-v2'
         OR COALESCE(p_news->>'kind','') NOT IN('reviewed','no_evidence'))
    THEN RAISE EXCEPTION 'Strategic mixed event envelope differs.'; END IF;
    IF execution.attempt_id IS NULL
""",
    )
    value = replace_once(
        value,
        "OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'",
        "OR COALESCE(execution.plan->>'version','') NOT IN('automatic-research-plan-v6','automatic-research-plan-v7')",
    )
    for old, new in (
        ("p_news->>'owner_user_id'", "context->>'owner_user_id'"),
        ("p_news->>'attempt_id'", "context->>'attempt_id'"),
        ("p_news->>'request_sha256'", "context->>'request_sha256'"),
        (
            "p_news#>>'{binding,execution_sha256}'",
            "context#>>'{binding,execution_sha256}'",
        ),
        (
            "p_news#>>'{original,report_id}'",
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' "
            "THEN context#>>'{binding,original,report_id}' ELSE context#>>'{original,report_id}' END)",
        ),
        ("p_news#>>'{binding,created_at}'", "context#>>'{binding,created_at}'"),
    ):
        value = replace_once(value, old, new)
    return value


def competition(previous: str) -> str:
    old = "parent.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5')"
    if previous.count(old) != 4:
        raise ValueError("Mixed event competition predecessor differs.")
    value = previous.replace(
        old,
        "parent.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )
    value = replace_once(
        value,
        "THEN CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v5' ",
        "THEN CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v6' "
        "THEN 'saved_strategic_research_v6' WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v5' ",
    )
    return replace_once(
        value,
        "AND parent.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v5'",
        "AND COALESCE(parent.state#>>'{execution_budget,version}','') NOT IN('automatic-product-v5','automatic-product-v6')",
    )


def original(previous: str) -> str:
    value = replace_once(
        previous,
        "bundle:=CASE WHEN plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
        "bundle:=CASE WHEN plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7')",
    )
    value = replace_once(
        value,
        "WHEN plan->>'version'='automatic-research-plan-v6' THEN 'saved_strategic_research_v5' ",
        "WHEN plan->>'version'='automatic-research-plan-v7' THEN 'saved_strategic_research_v6' "
        "WHEN plan->>'version'='automatic-research-plan-v6' THEN 'saved_strategic_research_v5' ",
    )
    # Capture the stored plan before applying the matching saved-byte ceiling.
    # Other formats keep their existing limit; caller payloads cannot select it.
    value = replace_once(
        value,
        """        document:=convert_from(p_payload,'UTF8')::jsonb;
        SELECT execution.plan INTO plan FROM gmi.automatic_research_plans execution
            WHERE execution.owner_user_id=p_owner AND execution.attempt_id=item.attempt_id;""",
        "        document:=convert_from(p_payload,'UTF8')::jsonb;",
    )
    return replace_once(
        value,
        """    IF p_action='complete' THEN
        IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576""",
        """    IF p_action='complete' THEN
        SELECT execution.plan INTO plan FROM gmi.automatic_research_plans execution
            WHERE execution.owner_user_id=p_owner AND execution.attempt_id=item.attempt_id;
        IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND
            (CASE WHEN plan->>'version'='automatic-research-plan-v7'
                AND plan#>>'{model_plan,version}'='strategic-plan-v4'
                THEN 8388608 ELSE 1048576 END)""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "news_binding text; commercial_value jsonb;",
        "news_binding text; commercial_value jsonb; news_context jsonb; mixed_events boolean:=false;",
    )
    value = replace_once(
        value,
        "AND attempt.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5');",
        "AND attempt.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6');",
    )
    value = replace_once(
        value,
        "            news_value:=convert_from(news_saved.content,'UTF8')::jsonb;",
        """            news_value:=convert_from(news_saved.content,'UTF8')::jsonb;
            mixed_events:=EXISTS(SELECT 1 FROM gmi.automatic_research_plans
                WHERE owner_user_id=p_owner AND attempt_id=news_job.request_id
                    AND plan->>'version'='automatic-research-plan-v7');
            news_context:=CASE WHEN mixed_events THEN news_value->'collection' ELSE news_value END;
            IF (news_value->>'schema_version'='saved-news-outcome-v2') IS DISTINCT FROM mixed_events
            THEN RAISE EXCEPTION 'Strategic event version differs from execution.'; END IF;""",
    )
    for field in ("owner_user_id", "attempt_id", "request_sha256"):
        value = replace_once(
            value, f"news_value->>'{field}'", f"news_context->>'{field}'"
        )
    value = replace_once(
        value,
        "news_value#>>'{binding,collection_binding_sha256}'",
        "news_context#>>'{binding,collection_binding_sha256}'",
    )
    value = replace_once(
        value,
        "AND plan->>'version'='automatic-research-plan-v6') THEN",
        "AND plan->>'version' IN ('automatic-research-plan-v6','automatic-research-plan-v7')) THEN",
    )
    for old, new in (
        ("saved_strategic_research_v4", "saved_strategic_research_v6"),
        ("strategic_research_v4", "strategic_research_v6"),
        ("strategy_evidence_v4", "strategy_evidence_v8"),
    ):
        value = replace_once(
            value,
            f"(CASE WHEN commercial_value IS NULL THEN '{old}'",
            f"(CASE WHEN mixed_events THEN '{new}' WHEN commercial_value IS NULL THEN '{old}'",
        )
    return replace_once(
        value,
        "                WHEN commercial_value IS NOT NULL THEN 'saved_strategic_research_v5'\n",
        "                WHEN mixed_events THEN 'saved_strategic_research_v6'\n"
        "                WHEN commercial_value IS NOT NULL THEN 'saved_strategic_research_v5'\n",
    )


def reference(previous: str) -> str:
    value = replace_once(
        previous,
        "NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
        "NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7')",
    )
    value = replace_once(
        value,
        "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'\n"
        "                THEN 'automatic-product-v5' ELSE 'automatic-product-v4' END)",
        "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' THEN 'automatic-product-v6'\n"
        "                WHEN execution.plan->>'version'='automatic-research-plan-v6'\n"
        "                THEN 'automatic-product-v5' ELSE 'automatic-product-v4' END)",
    )
    for field, new in (
        ("document->>'schema_version'", "saved_strategic_research_v6"),
        ("document#>>'{artifact,schema_version}'", "strategic_research_v6"),
        ("document#>>'{artifact,bundle,schema_version}'", "strategy_evidence_v8"),
    ):
        value = replace_once(
            value,
            f"{field} IS DISTINCT FROM (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6' ",
            f"{field} IS DISTINCT FROM (CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' "
            f"THEN '{new}' WHEN execution.plan->>'version'='automatic-research-plan-v6' ",
        )
    return replace_once(
        value,
        "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'\n"
        "            THEN gmi.strategy_commercial_sources",
        "(CASE WHEN execution.plan->>'version' IN ('automatic-research-plan-v6','automatic-research-plan-v7')\n"
        "            THEN gmi.strategy_commercial_sources",
    )
