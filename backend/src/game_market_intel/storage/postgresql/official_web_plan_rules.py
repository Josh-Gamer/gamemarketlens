"""Inactive web budget/queue admission; not a job execution or migration grant.

The exact commercial predecessor remains usable. New sources join the same
product risk, attempt and news phase, with no extra model role or quota increase.
"""

from game_market_intel.storage.postgresql import (
    product_job_commercial_inventory as prior,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# Fixed SQL successors only. Complete runtime custody must precede installation.
# ruff: noqa: E501


def seconds(previous: str) -> str:
    return replace_once(
        previous,
        "BEGIN\n    IF p_budget->>'version'='automatic-product-v5' THEN",
        """BEGIN
    IF p_budget->>'version'='automatic-product-v6' THEN
        IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'
           OR NOT p_budget ? 'source_reservations'
        THEN RAISE EXCEPTION 'Web product budget unavailable.'; END IF;
        PERFORM gmi.official_web_reservation_risk(p_budget->'source_reservations');
        base_seconds:=gmi.automatic_product_seconds((p_budget-'source_reservations')
            || jsonb_build_object('version','automatic-product-v5'));
        RETURN base_seconds+270;
    END IF;
    IF p_budget->>'version'='automatic-product-v5' THEN""",
    )


INVENTORY_SIGNATURE = prior.SIGNATURE
INVENTORY = successor(
    replace_once(prior.INVENTORY, "CREATE OR REPLACE FUNCTION ", "CREATE FUNCTION "),
    (
        (
            "commercial_seconds integer:=0;",
            "commercial_seconds integer:=0; web_seconds integer:=0;",
        ),
        (
            "NOT IN('uniform-research-policy-v7','uniform-research-policy-v8')",
            "NOT IN('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
        ),
        (
            "commercial:=p_policy->>'version'='uniform-research-policy-v8';",
            """commercial:=p_policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9');
    IF p_policy->>'version'='uniform-research-policy-v9' THEN
        PERFORM gmi.official_web_policy_reservations(p_policy->'official_web');
        web_seconds:=270;
    END IF;""",
        ),
        (
            "news_seconds:=subjects*98+630;",
            "news_seconds:=subjects*98+630+web_seconds;",
        ),
        (
            "'version',CASE WHEN commercial THEN 'product-phase-inventory-v2'",
            "'version',CASE WHEN web_seconds>0 THEN 'product-phase-inventory-v3' WHEN commercial THEN 'product-phase-inventory-v2'",
        ),
    ),
)


def quote(previous: str) -> str:
    value = successor(
        previous,
        (
            (
                "'collection_budget','version','phase_inventory']<>'{}'::jsonb",
                "'collection_budget','version','phase_inventory','source_reservations']<>'{}'::jsonb",
            ),
            (
                "(CASE WHEN policy->>'version'='uniform-research-policy-v8'\n                    THEN 'product-job-quote-v3'",
                "(CASE WHEN policy->>'version'='uniform-research-policy-v9' THEN 'product-job-quote-v4' WHEN policy->>'version'='uniform-research-policy-v8'\n                    THEN 'product-job-quote-v3'",
            ),
            (
                "CASE WHEN policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
                "CASE WHEN policy->>'version'='uniform-research-policy-v9' THEN 'automatic-product-v6' WHEN policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
            ),
            (
                "IF policy->>'version'='uniform-research-policy-v8' THEN",
                "IF policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9') THEN",
            ),
            (
                "        seconds:=gmi.automatic_product_seconds(budget);",
                """        IF policy->>'version'='uniform-research-policy-v9' THEN
            budget:=budget || jsonb_build_object('source_reservations',
                gmi.official_web_policy_reservations(policy->'official_web'));
            IF p_quote->'source_reservations' IS DISTINCT FROM budget->'source_reservations'
            THEN RAISE EXCEPTION 'Web quote differs from current supplier reservations.'; END IF;
            risk:=gmi.official_web_reservation_risk(budget->'source_reservations');
        ELSIF p_quote ? 'source_reservations' THEN
            RAISE EXCEPTION 'Legacy report cannot add web reservations.';
        END IF;
        seconds:=gmi.automatic_product_seconds(budget);""",
            ),
            (
                "           OR p_quote ? 'version' OR p_quote ? 'phase_inventory'\n",
                "           OR p_quote ? 'version' OR p_quote ? 'phase_inventory' OR p_quote ? 'source_reservations'\n",
            ),
        ),
    )
    old = "('uniform-research-policy-v7','uniform-research-policy-v8')"
    if value.count(old) != 2:
        raise ValueError("Web quote predecessor differs.")
    return value.replace(
        old,
        "('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
    )
