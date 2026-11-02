"""Inactive web request/start successors, preserving the exact SC46 guards.

No installer or runtime grant. The complete successor must also adopt source
custody, credits, recovery and closure before a web-enabled worker can run.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed reviewed predecessor text, never caller-controlled SQL.
# ruff: noqa: E501


def _include(previous: str, old: str, new: str, count: int) -> str:
    if previous.count(old) != count:
        raise ValueError("Web execution predecessor differs.")
    return previous.replace(old, new)


def bind(previous: str) -> str:
    value = _include(
        previous,
        "('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
        "('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
        3,
    )
    value = replace_once(
        value,
        "CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-research-plan-v6'",
        "CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v9' THEN 'automatic-research-plan-v7' WHEN plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-research-plan-v6'",
    )
    value = replace_once(
        value,
        "CASE WHEN policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
        "CASE WHEN policy->>'version'='uniform-research-policy-v9' THEN 'automatic-product-v6' WHEN policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
    )
    value = replace_once(
        value,
        "IF policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
        "IF policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9') THEN",
    )
    value = replace_once(
        value,
        "(CASE WHEN policy->>'version'='uniform-research-policy-v8'\n                        THEN 'product-job-quote-v3'",
        "(CASE WHEN policy->>'version'='uniform-research-policy-v9' THEN 'product-job-quote-v4' WHEN policy->>'version'='uniform-research-policy-v8'\n                        THEN 'product-job-quote-v3'",
    )
    value = replace_once(
        value,
        "IF policy->>'version'='uniform-research-policy-v8' THEN",
        "IF policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9') THEN",
    )
    value = replace_once(
        value,
        "    created:=(plan->>'created_at')::timestamptz;",
        """    IF policy->>'version'='uniform-research-policy-v9' THEN
        budget:=budget || jsonb_build_object('source_reservations',
            gmi.official_web_policy_reservations(policy->'official_web'));
    END IF;
    created:=(plan->>'created_at')::timestamptz;""",
    )
    value = replace_once(
        value,
        "IF plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6') THEN",
        "IF plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7') THEN",
    )
    return replace_once(
        value,
        "UNION ALL SELECT policy#>'{gamalytic,permission}' LOOP",
        "UNION ALL SELECT policy#>'{gamalytic,permission}' UNION ALL SELECT policy#>'{official_web,provider_permission}' LOOP",
    )


def state(previous: str) -> str:
    value = replace_once(
        previous,
        "CASE WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
        "CASE WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v9' THEN 'automatic-product-v6' WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
    )
    value = _include(
        value,
        "IF item.plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
        "IF item.plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9') THEN",
        2,
    )
    value = replace_once(
        value,
        "IF item.plan#>>'{policy,version}'='uniform-research-policy-v8' THEN",
        "IF item.plan#>>'{policy,version}' IN ('uniform-research-policy-v8','uniform-research-policy-v9') THEN",
    )
    return replace_once(
        value,
        "    IF budget IS DISTINCT FROM expected",
        """    IF item.plan#>>'{policy,version}'='uniform-research-policy-v9' THEN
        expected:=expected || jsonb_build_object('source_reservations',
            gmi.official_web_policy_reservations(item.plan#>'{policy,official_web}'));
    END IF;
    PERFORM gmi.validate_official_web_product_sources(p_state);
    IF budget IS DISTINCT FROM expected""",
    )


def budget_branch(previous: str) -> str:
    return replace_once(
        previous,
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5')",
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )


def budget_guard(previous: str) -> str:
    value = budget_branch(previous)
    return replace_once(
        value,
        """        THEN RAISE EXCEPTION 'Product execution budget is immutable.'; END IF;
        RETURN NEW;""",
        """        THEN RAISE EXCEPTION 'Product execution budget is immutable.'; END IF;
        PERFORM gmi.validate_official_web_product_sources(NEW.state);
        RETURN NEW;""",
    )


def start(previous: str) -> str:
    value = replace_once(
        previous,
        "CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
        "CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v9' THEN 'automatic-product-v6' WHEN plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
    )
    value = _include(
        value,
        "plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8')",
        "plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
        2,
    )
    value = replace_once(
        value,
        "IF plan#>>'{policy,version}'='uniform-research-policy-v8' THEN",
        "IF plan#>>'{policy,version}' IN ('uniform-research-policy-v8','uniform-research-policy-v9') THEN",
    )
    value = replace_once(
        value,
        """    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;""",
        """        IF plan#>>'{policy,version}'='uniform-research-policy-v9' THEN
            budget:=budget || jsonb_build_object('source_reservations',
                gmi.official_web_policy_reservations(plan#>'{policy,official_web}'));
        END IF;
    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;""",
    )
    value = replace_once(
        value,
        "    IF gmi.daily_product_deadline(state_value) IS DISTINCT FROM",
        """    IF budget->>'version'='automatic-product-v6' THEN
        state_value:=state_value || jsonb_build_object('source_charges',
            (SELECT jsonb_agg(jsonb_build_object('reservation',row_value,
                'receipt',NULL,'cancelled_at',NULL) ORDER BY ordinal)
             FROM jsonb_array_elements(budget->'source_reservations') WITH ORDINALITY r(row_value,ordinal)));
    END IF;
    IF gmi.daily_product_deadline(state_value) IS DISTINCT FROM""",
    )
    return replace_once(
        value,
        "state_value#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5')",
        "state_value#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )


def daily_admission(previous: str) -> str:
    """Keep exact pending/daily risk parity when the plan also reserves sources."""
    return replace_once(
        previous,
        """       OR (SELECT sum((s->>'reserved_units')::bigint)
            FROM jsonb_array_elements(NEW.state->'stages') s) IS DISTINCT FROM job.reserved_units""",
        """       OR ((SELECT sum((s->>'reserved_units')::bigint)
            FROM jsonb_array_elements(NEW.state->'stages') s)
            +CASE WHEN NEW.state#>>'{execution_budget,version}'='automatic-product-v6'
                THEN gmi.official_web_reservation_risk(NEW.state#>'{execution_budget,source_reservations}')
                ELSE 0 END) IS DISTINCT FROM job.reserved_units""",
    )


def coverage(previous: str) -> str:
    # Session coverage remains the exact predecessor behavior.
    value = replace_once(
        previous,
        "NOT IN('product-job-quote-v2','product-job-quote-v3')",
        "NOT IN('product-job-quote-v2','product-job-quote-v3','product-job-quote-v4')",
    )
    value = replace_once(
        value,
        "CASE WHEN quote->>'version'='product-job-quote-v3'\n                THEN 'uniform-research-policy-v8'",
        "CASE WHEN quote->>'version'='product-job-quote-v4' THEN 'uniform-research-policy-v9' WHEN quote->>'version'='product-job-quote-v3'\n                THEN 'uniform-research-policy-v8'",
    )
    return replace_once(
        value,
        "IF quote->>'version'<>'product-job-quote-v3'",
        "IF quote->>'version' NOT IN ('product-job-quote-v3','product-job-quote-v4')",
    )
