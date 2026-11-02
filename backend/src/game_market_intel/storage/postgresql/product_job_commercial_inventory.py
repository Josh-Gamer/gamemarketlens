"""Inactive commercial timing successor; the installed C definition is untouched.

Timing describes the frozen plan, not live source or model admission. The same
inventory is used by quotes and checkpoints; no request quota is inferred here.
"""

from game_market_intel.storage.postgresql import product_job_phase_schema as prior
from game_market_intel.storage.postgresql.private_research_upgrade import successor

# Fixed literal predecessor anchors, with no installer or added runtime grant.
# ruff: noqa: E501
SIGNATURE = prior.INVENTORY_SIGNATURE

INVENTORY = successor(
    prior.INVENTORY,
    (
        (
            "    news_seconds integer; total_seconds integer; occupied integer; phases jsonb;",
            "    news_seconds integer; total_seconds integer; occupied integer; phases jsonb;\n"
            "    commercial boolean; details integer:=0; commercial_seconds integer:=0;",
        ),
        (
            "       OR p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v7'",
            "       OR COALESCE(p_policy->>'version','') NOT IN('uniform-research-policy-v7','uniform-research-policy-v8')",
        ),
        (
            "    collection_seconds:=CASE WHEN profiles+histories=0 THEN 0",
            """    commercial:=p_policy->>'version'='uniform-research-policy-v8';
    IF commercial THEN
        IF jsonb_typeof(p_policy->'gamalytic') IS DISTINCT FROM 'object'
           OR jsonb_typeof(p_policy#>'{gamalytic,maximum_comparison_details}') IS DISTINCT FROM 'number'
           OR COALESCE(p_policy#>>'{gamalytic,maximum_comparison_details}','') !~ '^[0-5]$'
        THEN RAISE EXCEPTION 'Commercial phase timing unavailable.'; END IF;
        details:=(p_policy#>>'{gamalytic,maximum_comparison_details}')::integer;
        IF details>greatest(0,profiles-1)
        THEN RAISE EXCEPTION 'Commercial comparisons exceed saved profile scope.'; END IF;
        commercial_seconds:=150+CASE WHEN details=0 THEN 0 ELSE details*120+30 END;
    END IF;
    collection_seconds:=CASE WHEN profiles+histories=0 THEN 0""",
        ),
        (
            "ELSE ((profiles*114+histories*102+1980+59)/60)*60 END+news_seconds;",
            "ELSE ((profiles*114+histories*102+1980+59)/60)*60 END+news_seconds+commercial_seconds;",
        ),
        (
            "    IF collection_seconds>0 THEN phases:=phases || jsonb_build_array(",
            """    IF commercial THEN phases:=jsonb_build_array(
        jsonb_build_object('phase','commercial_target','seconds',150)) || phases; END IF;
    IF collection_seconds>0 THEN phases:=phases || jsonb_build_array(""",
        ),
        (
            "    phases:=phases || jsonb_build_array(\n        jsonb_build_object('phase','news','seconds',news_seconds),",
            """    IF details>0 THEN phases:=phases || jsonb_build_array(
        jsonb_build_object('phase','commercial_comparisons','seconds',details*120+30)); END IF;
    phases:=phases || jsonb_build_array(
        jsonb_build_object('phase','news','seconds',news_seconds),""",
        ),
        (
            "occupied:=1260+collection_seconds+news_seconds+CASE WHEN p_translation THEN 630 ELSE 0 END;",
            "occupied:=1260+collection_seconds+news_seconds+commercial_seconds+CASE WHEN p_translation THEN 630 ELSE 0 END;",
        ),
        (
            "RETURN jsonb_build_object('version','product-phase-inventory-v1','phases',phases,",
            "RETURN jsonb_build_object('version',CASE WHEN commercial THEN 'product-phase-inventory-v2'\n"
            "        ELSE 'product-phase-inventory-v1' END,'phases',phases,",
        ),
    ),
)
