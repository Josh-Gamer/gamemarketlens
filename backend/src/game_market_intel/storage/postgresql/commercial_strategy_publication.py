"""Inactive commercial strategy publication and checkpoint successors.

Extend exact SC43 bodies without changing its installed migration. The enclosing
successor must admit the predecessor, install private dependencies and verify the
catalog. No grant, policy activation, model call or fee mutation is added here.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL and exact predecessor anchors; never caller-selected identifiers.
# ruff: noqa: E501
SIGNATURE = "strategy_commercial_sources(uuid,text,uuid,jsonb)"
SOURCES = """
CREATE FUNCTION gmi.strategy_commercial_sources(
    p_owner uuid,p_report text,p_attempt uuid,p_news jsonb)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_commercial$
DECLARE execution gmi.automatic_research_plans%ROWTYPE; row record;
    value jsonb; phases jsonb:='[]'::jsonb; news_at timestamptz;
BEGIN
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF execution.attempt_id IS NULL
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR jsonb_typeof(p_news) IS DISTINCT FROM 'object'
       OR p_news->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR p_news->>'attempt_id' IS DISTINCT FROM p_attempt::text
       OR p_news->>'request_sha256' IS DISTINCT FROM execution.request_sha256
       OR p_news#>>'{binding,execution_sha256}' IS DISTINCT FROM execution.sha256
       OR p_news#>>'{original,report_id}' IS DISTINCT FROM p_report
    THEN RAISE EXCEPTION 'Strategic commercial news binding differs.'; END IF;
    news_at:=(p_news#>>'{binding,created_at}')::timestamptz;
    IF news_at IS NULL OR NOT isfinite(news_at)
    THEN RAISE EXCEPTION 'Strategic commercial news time unavailable.'; END IF;
    -- Authenticated independent seals, never embedded model output. Stable order
    -- is explicit; the read function independently checks exact phase inventory.
    FOR row IN SELECT * FROM gmi.read_saved_gamalytic_phases(
        p_owner,p_report,p_attempt,execution.sha256)
        ORDER BY CASE phase WHEN 'commercial_target' THEN 0 ELSE 1 END
    LOOP
        value:=convert_from(row.content,'UTF8')::jsonb;
        IF (value->>'completed_at')::timestamptz>news_at
        THEN RAISE EXCEPTION 'Strategic commercial evidence postdates news.'; END IF;
        phases:=phases||jsonb_build_array(value);
    END LOOP;
    IF jsonb_array_length(phases) NOT BETWEEN 1 AND 2
    THEN RAISE EXCEPTION 'Strategic commercial evidence unavailable.'; END IF;
    RETURN jsonb_build_object('phases',phases);
END;
$strategy_commercial$;
"""


def competition(previous: str) -> str:
    old = "parent.state#>>'{execution_budget,version}'='automatic-product-v4'"
    if previous.count(old) != 4:
        raise ValueError("Commercial competition predecessor differs.")
    value = previous.replace(
        old,
        "parent.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5')",
    )
    return replace_once(
        value,
        "THEN 'saved_strategic_research_v4' WHEN p_plan->>'version'='strategic-plan-v3'",
        "THEN CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v5' "
        "THEN 'saved_strategic_research_v5' ELSE 'saved_strategic_research_v4' END "
        "WHEN p_plan->>'version'='strategic-plan-v3'",
    )


def original(previous: str) -> str:
    value = replace_once(
        previous,
        "bundle:=CASE WHEN plan->>'version'='automatic-research-plan-v5'",
        "bundle:=CASE WHEN plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
    )
    return replace_once(
        value,
        "WHEN plan->>'version'='automatic-research-plan-v5' THEN 'saved_strategic_research_v4' ",
        "WHEN plan->>'version'='automatic-research-plan-v6' THEN 'saved_strategic_research_v5' "
        "WHEN plan->>'version'='automatic-research-plan-v5' THEN 'saved_strategic_research_v4' ",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "    news_value jsonb; news_reference jsonb; news_binding text;\n",
        "    news_value jsonb; news_reference jsonb; news_binding text; commercial_value jsonb;\n",
    )
    value = replace_once(
        value,
        "AND attempt.state#>>'{execution_budget,version}'='automatic-product-v4';",
        "AND attempt.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5');",
    )
    value = replace_once(
        value,
        "            IF p_action='complete' THEN\n                IF p_payload IS NULL",
        """            IF EXISTS(SELECT 1 FROM gmi.automatic_research_plans
                WHERE owner_user_id=p_owner AND attempt_id=news_job.request_id
                    AND plan->>'version'='automatic-research-plan-v6') THEN
                commercial_value:=gmi.strategy_commercial_sources(
                    p_owner,p_report,news_job.request_id,news_value);
            END IF;
            IF p_action='complete' THEN
                IF p_payload IS NULL""",
    )
    value = replace_once(
        value,
        """                IF document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v4'
                   OR document#>>'{artifact,bundle,schema_version}' IS DISTINCT FROM 'strategy_evidence_v4'
                   OR document#>'{artifact,bundle,news}' IS DISTINCT FROM news_value""",
        """                IF document->>'schema_version' IS DISTINCT FROM
                       (CASE WHEN commercial_value IS NULL THEN 'saved_strategic_research_v4'
                           ELSE 'saved_strategic_research_v5' END)
                   OR document#>>'{artifact,schema_version}' IS DISTINCT FROM
                       (CASE WHEN commercial_value IS NULL THEN 'strategic_research_v4'
                           ELSE 'strategic_research_v5' END)
                   OR document#>>'{artifact,bundle,schema_version}' IS DISTINCT FROM
                       (CASE WHEN commercial_value IS NULL THEN 'strategy_evidence_v4'
                           ELSE 'strategy_evidence_v5' END)
                   OR NULLIF(document#>'{artifact,bundle,commercial}','null'::jsonb) IS DISTINCT FROM commercial_value
                   OR document#>'{artifact,bundle,news}' IS DISTINCT FROM news_value""",
    )
    return replace_once(
        value,
        "                WHEN news_value IS NOT NULL THEN 'saved_strategic_research_v4'\n",
        "                WHEN commercial_value IS NOT NULL THEN 'saved_strategic_research_v5'\n"
        "                WHEN news_value IS NOT NULL THEN 'saved_strategic_research_v4'\n",
    )


def reference(previous: str) -> str:
    value = replace_once(
        previous,
        "OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'",
        "OR COALESCE(execution.plan->>'version','') NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
    )
    value = replace_once(
        value,
        "OR state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'",
        """OR state#>>'{execution_budget,version}' IS DISTINCT FROM
            (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
                THEN 'automatic-product-v5' ELSE 'automatic-product-v4' END)""",
    )
    for field, old, new in (
        (
            "document->>'schema_version'",
            "saved_strategic_research_v4",
            "saved_strategic_research_v5",
        ),
        (
            "document#>>'{artifact,schema_version}'",
            "strategic_research_v4",
            "strategic_research_v5",
        ),
        (
            "document#>>'{artifact,bundle,schema_version}'",
            "strategy_evidence_v4",
            "strategy_evidence_v5",
        ),
    ):
        value = replace_once(
            value,
            f"{field} IS DISTINCT FROM '{old}'",
            f"{field} IS DISTINCT FROM (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6' "
            f"THEN '{new}' ELSE '{old}' END)",
        )
    return replace_once(
        value,
        "    IF execution.plan#>'{policy,profile_permission}'='null'::jsonb\n",
        """    IF NULLIF(document#>'{artifact,bundle,commercial}','null'::jsonb) IS DISTINCT FROM
        (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
            THEN gmi.strategy_commercial_sources(j.owner_user_id,j.report_id,j.request_id,
                convert_from(news.content,'UTF8')::jsonb) ELSE NULL END)
    THEN RAISE EXCEPTION 'Strategy reference differs from commercial custody.'; END IF;
    IF execution.plan#>'{policy,profile_permission}'='null'::jsonb
""",
    )
