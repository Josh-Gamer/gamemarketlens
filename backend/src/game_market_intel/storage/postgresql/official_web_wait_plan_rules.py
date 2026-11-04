"""Uninstalled SC48 successor for a fixed, explicit web-accounting wait.

No execution authority, grants or installer are added here. Old policies retain
exact budget bytes. The complete durable handoff must precede installation.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed SQL literals only; no caller-controlled identifiers.
# ruff: noqa: E501

SECONDS_SIGNATURE = "official_web_accounting_wait_seconds(jsonb)"
SECONDS = """
CREATE FUNCTION gmi.official_web_accounting_wait_seconds(p_mode jsonb)
RETURNS integer LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_seconds$
BEGIN
    IF p_mode IS NULL THEN RETURN 0; END IF;
    IF p_mode IS DISTINCT FROM to_jsonb('official-web-accounting-wait-v1'::text)
    THEN RAISE EXCEPTION 'Web accounting wait version unavailable.'; END IF;
    RETURN 1800;
END;
$web_wait_seconds$;
"""

BUDGET_SIGNATURE = "official_web_accounting_budget(jsonb,jsonb)"
BUDGET = """
CREATE FUNCTION gmi.official_web_accounting_budget(p_budget jsonb,p_web jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_budget$
DECLARE result jsonb; wait_seconds integer;
BEGIN
    IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'
       OR p_budget->>'version' IS DISTINCT FROM 'automatic-product-v6'
       OR p_budget ?| ARRAY['source_reservations','official_web_accounting_wait']
    THEN RAISE EXCEPTION 'Web accounting base budget differs.'; END IF;
    wait_seconds:=gmi.official_web_accounting_wait_seconds(p_web->'accounting_wait');
    result:=p_budget || jsonb_build_object('source_reservations',
        gmi.official_web_policy_reservations(p_web));
    IF wait_seconds>0 THEN
        result:=result || jsonb_build_object('official_web_accounting_wait',p_web->'accounting_wait');
    END IF;
    RETURN result;
END;
$web_wait_budget$;
"""

FUNCTIONS = ((SECONDS_SIGNATURE, SECONDS), (BUDGET_SIGNATURE, BUDGET))


def reservations(previous: str) -> str:
    value = replace_once(
        previous,
        "p_web-ARRAY['provider_permission','page_permission','search_quote','extract_quote']<>'{}'::jsonb",
        "p_web-ARRAY['provider_permission','page_permission','search_quote','extract_quote','accounting_wait']<>'{}'::jsonb",
    )
    return replace_once(
        value,
        "    FOREACH field IN ARRAY ARRAY['search_quote','extract_quote'] LOOP",
        """    PERFORM gmi.official_web_accounting_wait_seconds(p_web->'accounting_wait');
    FOREACH field IN ARRAY ARRAY['search_quote','extract_quote'] LOOP""",
    )


def seconds(previous: str) -> str:
    return replace_once(
        previous,
        """        base_seconds:=gmi.automatic_product_seconds((p_budget-'source_reservations')
            || jsonb_build_object('version','automatic-product-v5'));
        RETURN base_seconds+270;""",
        """        base_seconds:=gmi.automatic_product_seconds((p_budget-ARRAY['source_reservations','official_web_accounting_wait'])
            || jsonb_build_object('version','automatic-product-v5'));
        RETURN base_seconds+270
            +gmi.official_web_accounting_wait_seconds(p_budget->'official_web_accounting_wait');""",
    )


def inventory(previous: str) -> str:
    return replace_once(
        previous,
        "        web_seconds:=270;",
        "        web_seconds:=270+gmi.official_web_accounting_wait_seconds(p_policy#>'{official_web,accounting_wait}');",
    )


def finite_plan(previous: str) -> str:
    return replace_once(
        previous,
        """        budget:=budget || jsonb_build_object('source_reservations',
            gmi.official_web_policy_reservations(p_policy->'official_web'));""",
        "        budget:=gmi.official_web_accounting_budget(budget,p_policy->'official_web');",
    )


def quote(previous: str) -> str:
    return replace_once(
        previous,
        """            budget:=budget || jsonb_build_object('source_reservations',
                gmi.official_web_policy_reservations(policy->'official_web'));""",
        "            budget:=gmi.official_web_accounting_budget(budget,policy->'official_web');",
    )


def bind(previous: str) -> str:
    return replace_once(
        previous,
        """        budget:=budget || jsonb_build_object('source_reservations',
            gmi.official_web_policy_reservations(policy->'official_web'));""",
        "        budget:=gmi.official_web_accounting_budget(budget,policy->'official_web');",
    )


def state(previous: str) -> str:
    return replace_once(
        previous,
        """        expected:=expected || jsonb_build_object('source_reservations',
            gmi.official_web_policy_reservations(item.plan#>'{policy,official_web}'));""",
        "        expected:=gmi.official_web_accounting_budget(expected,item.plan#>'{policy,official_web}');",
    )


def start(previous: str) -> str:
    return replace_once(
        previous,
        """            budget:=budget || jsonb_build_object('source_reservations',
                gmi.official_web_policy_reservations(plan#>'{policy,official_web}'));""",
        "            budget:=gmi.official_web_accounting_budget(budget,plan#>'{policy,official_web}');",
    )


def product_command(previous: str) -> str:
    """Use the frozen versioned budget, including only opted-in waiting."""
    return replace_once(
        previous,
        "gmi.automatic_product_seconds((budget-'source_reservations') || jsonb_build_object('version','automatic-product-v5'))+270);",
        "gmi.automatic_product_seconds(budget));",
    )


def checkpoint(previous: str) -> str:
    return replace_once(
        previous,
        """        budget:=budget || jsonb_build_object('version','automatic-product-v6',
            'source_reservations',gmi.official_web_policy_reservations(frozen.policy->'official_web'));""",
        """        budget:=gmi.official_web_accounting_budget(
            budget || jsonb_build_object('version','automatic-product-v6'),frozen.policy->'official_web');""",
    )
