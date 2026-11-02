"""Compatible commercial checkpoint validation, inactive until successor adoption.

Existing C result/fee reference checks remain in the predecessor body. Commercial
target custody precedes a report; later phases retain their saved-original rules.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed, uniquely checked predecessor anchors; no installer or runtime grant.
# ruff: noqa: E501


def validation(previous: str) -> str:
    changes = (
        (
            "    wanted text[]; allowed text[];",
            "    wanted text[]; allowed text[]; commercial boolean;",
        ),
        (
            "    value:=convert_from(p_content,'UTF8')::jsonb;",
            "    value:=convert_from(p_content,'UTF8')::jsonb;\n"
            "    commercial:=value->>'version'='product-job-checkpoint-v2';",
        ),
        (
            "       OR value->>'version' IS DISTINCT FROM 'product-job-checkpoint-v1'",
            "       OR COALESCE(value->>'version','') NOT IN('product-job-checkpoint-v1','product-job-checkpoint-v2')",
        ),
        (
            "       OR plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'",
            "       OR plan->>'version' IS DISTINCT FROM (CASE WHEN commercial\n"
            "            THEN 'automatic-research-plan-v6' ELSE 'automatic-research-plan-v5' END)\n"
            "       OR frozen.policy->>'version' IS DISTINCT FROM (CASE WHEN commercial\n"
            "            THEN 'uniform-research-policy-v8' ELSE 'uniform-research-policy-v7' END)",
        ),
        (
            "        'news_subjects',frozen.policy#>'{news,maximum_subjects}');",
            """        'news_subjects',frozen.policy#>'{news,maximum_subjects}');
    IF commercial THEN budget:=budget || jsonb_build_object(
        'version','automatic-product-v5',
        'gamalytic_details',1+(frozen.policy#>>'{gamalytic,maximum_comparison_details}')::integer); END IF;""",
        ),
        (
            "           OR quote->>'version' IS DISTINCT FROM 'product-job-quote-v2'",
            "           OR quote->>'version' IS DISTINCT FROM (CASE WHEN commercial\n"
            "                THEN 'product-job-quote-v3' ELSE 'product-job-quote-v2' END)",
        ),
        (
            "    IF completed>0 AND (",
            "    IF EXISTS(SELECT 1 FROM jsonb_array_elements(value->'completed') c\n"
            "        WHERE c->>'phase'='research') AND (",
        ),
        (
            "        IF finished<began OR finished>=ends OR jsonb_typeof(reference) IS DISTINCT FROM 'object'",
            """        IF expected_kind='commercial_target' THEN
            IF NOT commercial OR reference IS DISTINCT FROM gmi.product_job_commercial_reference(
                j,row_value-ARRAY['completed_at','reference'],finished)
            THEN RAISE EXCEPTION 'Product checkpoint commercial target differs.'; END IF;
        ELSE
        IF finished<began OR (finished>=ends AND expected_kind<>'commercial_comparisons')
           OR finished>=j.execution_deadline OR jsonb_typeof(reference) IS DISTINCT FROM 'object'""",
        ),
        (
            "           OR (index_value=0 AND (",
            "           OR (row_value->>'phase'='research' AND (",
        ),
        (
            "        THEN RAISE EXCEPTION 'Product checkpoint saved reference differs.'; END IF;",
            "        THEN RAISE EXCEPTION 'Product checkpoint saved reference differs.'; END IF;\n"
            "        END IF;",
        ),
        (
            "            WHEN 'competition_collection' THEN ARRAY[]::text[]",
            "            WHEN 'competition_collection' THEN ARRAY[]::text[]\n"
            "            WHEN 'commercial_target' THEN ARRAY[]::text[]\n"
            "            WHEN 'commercial_comparisons' THEN ARRAY[]::text[]",
        ),
        (
            "        preceding:=finished;\n",
            """        IF expected_kind='commercial_comparisons' AND (
            NOT commercial OR reference IS DISTINCT FROM gmi.product_job_commercial_reference(
                j,row_value-ARRAY['completed_at','reference'],finished))
        THEN RAISE EXCEPTION 'Product checkpoint commercial comparisons differ.'; END IF;
        preceding:=finished;
""",
        ),
    )
    result = previous
    for old, new in changes:
        result = replace_once(result, old, new)
    return result
