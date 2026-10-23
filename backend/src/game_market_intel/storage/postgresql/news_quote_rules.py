"""C quote validation against the current policy; no job or execution grant.

The successor adds exactly two priced stages and the server-derived phase
inventory. Old report/extension quotes keep their original shape and bounds.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact predecessor fragments; values remain bound SQL parameters.
# ruff: noqa: E501


def quote(previous: str) -> str:
    value = replace_once(
        previous,
        "'selected_object_sha256','collection_budget']<>'{}'::jsonb",
        "'selected_object_sha256','collection_budget','version','phase_inventory']<>'{}'::jsonb",
    )
    value = replace_once(
        value,
        '        expected:=\'["extraction","synthesis","strategic_synthesis","strategic_review"]\'::jsonb;',
        """        IF policy->>'version'='uniform-research-policy-v7' THEN
            IF p_quote->>'version' IS DISTINCT FROM 'product-job-quote-v2'
               OR p_quote->'phase_inventory' IS DISTINCT FROM gmi.product_job_phase_inventory(
                    policy,COALESCE(p_command#>>'{command,report_language}' IN ('en','zh-CN','zh-TW'),false))
            THEN RAISE EXCEPTION 'Product news phase inventory differs.'; END IF;
            expected:='["extraction","synthesis","news_research","news_review","strategic_synthesis","strategic_review"]'::jsonb;
        ELSE
            IF p_quote ? 'version' OR p_quote ? 'phase_inventory'
            THEN RAISE EXCEPTION 'Legacy product quote cannot add news phases.'; END IF;
            expected:='["extraction","synthesis","strategic_synthesis","strategic_review"]'::jsonb;
        END IF;""",
    )
    value = replace_once(
        value,
        "budget:=jsonb_build_object('version',CASE WHEN policy->>'version' IN",
        "budget:=jsonb_build_object('version',CASE WHEN policy->>'version'='uniform-research-policy-v7' THEN 'automatic-product-v4' WHEN policy->>'version' IN",
    )
    value = replace_once(
        value,
        """        -- SC38 does not enable the preparatory news successor. Its later adoption
        -- must deliberately update the same validator, never fall back to A/B.
        seconds:=gmi.automatic_product_seconds(budget);""",
        """        IF policy->>'version'='uniform-research-policy-v7' THEN
            budget:=budget || jsonb_build_object('news_subjects',policy#>'{news,maximum_subjects}');
        END IF;
        seconds:=gmi.automatic_product_seconds(budget);""",
    )
    value = replace_once(
        value,
        """        IF p_quote->>'policy_revision' IS NOT NULL OR p_quote->>'policy_sha256' IS NOT NULL
           OR p_quote->>'selected_object_sha256' IS NOT NULL""",
        """        IF p_quote->>'policy_revision' IS NOT NULL OR p_quote->>'policy_sha256' IS NOT NULL
           OR p_quote ? 'version' OR p_quote ? 'phase_inventory'
           OR p_quote->>'selected_object_sha256' IS NOT NULL""",
    )
    value = replace_once(
        value,
        "            WHEN 'language' THEN language_cost ELSE model_plan->'cost' END;",
        """            WHEN 'language' THEN language_cost
            WHEN 'news_research' THEN policy#>'{news,cost}'
            WHEN 'news_review' THEN policy#>'{news,cost}' ELSE model_plan->'cost' END;""",
    )
    return replace_once(
        value,
        "            WHEN 'strategic_review' THEN 'synthesis' WHEN 'language' THEN 'translation' ELSE charge->>'stage' END;",
        """            WHEN 'strategic_review' THEN 'synthesis' WHEN 'language' THEN 'translation'
            WHEN 'news_research' THEN 'extraction' WHEN 'news_review' THEN 'synthesis' ELSE charge->>'stage' END;""",
    )
