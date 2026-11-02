"""Inactive product-day successor for the same atomic assessed-budget command."""
# Fixed SQL, composed by SC47; no independent success-count change.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import official_web_product as product
from game_market_intel.storage.postgresql.private_research_upgrade import successor

RECEIPT = successor(
    product.RECEIPT,
    (
        (
            "        'money',money);",
            """        'money',money) || CASE WHEN v ? 'budget_assessment'
            THEN jsonb_build_object('budget_assessment',v->'budget_assessment') ELSE '{}'::jsonb END;""",
        ),
    ),
)

COMMAND = successor(
    product.COMMAND,
    (
        (
            "    old_hold bigint; new_hold bigint; old_spent bigint; new_spent bigint;",
            "    old_hold bigint; new_hold bigint; old_spent bigint; new_spent bigint;\n"
            "    old_assessed bigint; new_assessed bigint; assessed_total bigint;",
        ),
        (
            "p_journal_revision NOT BETWEEN 0 AND 5",
            "p_journal_revision NOT BETWEEN 0 AND 7",
        ),
        (
            "p_action NOT IN('register','dispatch','observe','project','fail','release','money','credits')",
            "p_action NOT IN('register','dispatch','observe','project','fail','release','money','credits','assessment')",
        ),
        (
            "p_action IN('register','release','money','dispatch','credits')",
            "p_action IN('register','release','money','dispatch','credits','assessment')",
        ),
        (
            "        OR (receipt#>>'{money,verified_at}')::timestamptz>(before_state#>>'{result,verified_at}')::timestamptz)",
            """        OR (NOT receipt ? 'budget_assessment' AND
            (receipt#>>'{money,verified_at}')::timestamptz>(before_state#>>'{result,verified_at}')::timestamptz)
        OR (receipt#>>'{budget_assessment,assessed_at}')::timestamptz>(before_state#>>'{result,verified_at}')::timestamptz)""",
        ),
        (
            "    old_hold:=CASE WHEN old_receipt->>'state'='released' OR jsonb_typeof(old_receipt->'money')='object'",
            """    IF usage ? 'assessed_units' AND (
        jsonb_typeof(usage->'assessed_units') IS DISTINCT FROM 'number'
        OR COALESCE(usage->>'assessed_units','') !~ '^(0|[1-9][0-9]{0,15})$'
        OR (usage->>'assessed_units')::bigint>9000000000000000)
    THEN RAISE EXCEPTION 'Web assessed daily counter invalid.'; END IF;
    IF NOT usage ? 'assessed_units' AND EXISTS(
        SELECT 1 FROM gmi.daily_product_attempts a,
            LATERAL jsonb_array_elements(a.state->'source_charges') c
        WHERE a.owner_user_id=p_owner AND a.day=product_day
          AND c#>>'{receipt,money}' IS NULL AND (c->'receipt') ? 'budget_assessment')
    THEN RAISE EXCEPTION 'Web assessed daily counter missing.'; END IF;
    old_hold:=CASE WHEN old_receipt->>'state'='released' OR jsonb_typeof(old_receipt->'money')='object' OR old_receipt ? 'budget_assessment'""",
        ),
        (
            "    new_hold:=CASE WHEN receipt->>'state'='released' OR jsonb_typeof(receipt->'money')='object'",
            "    new_hold:=CASE WHEN receipt->>'state'='released' OR jsonb_typeof(receipt->'money')='object' OR receipt ? 'budget_assessment'",
        ),
        (
            "    new_spent:=COALESCE((receipt#>>'{money,actual_units}')::bigint,0);",
            """    new_spent:=COALESCE((receipt#>>'{money,actual_units}')::bigint,0);
    old_assessed:=CASE WHEN old_receipt->>'money' IS NULL
        THEN COALESCE((old_receipt#>>'{budget_assessment,assessed_usd_nano}')::bigint,0) ELSE 0 END;
    new_assessed:=CASE WHEN receipt->>'money' IS NULL
        THEN COALESCE((receipt#>>'{budget_assessment,assessed_usd_nano}')::bigint,0) ELSE 0 END;
    assessed_total:=COALESCE((usage->>'assessed_units')::bigint,0)+new_assessed-old_assessed;
    IF assessed_total NOT BETWEEN 0 AND 9000000000000000
    THEN RAISE EXCEPTION 'Web assessed daily total differs.'; END IF;""",
        ),
        (
            "    FOREACH field IN ARRAY ARRAY['paid_attempts','reserved_attempts','held_units','spent_units'] LOOP",
            """    revised_usage:=CASE WHEN assessed_total=0 THEN revised_usage-'assessed_units'
        ELSE revised_usage || jsonb_build_object('assessed_units',assessed_total) END;
    FOREACH field IN ARRAY ARRAY['paid_attempts','reserved_attempts','held_units','spent_units'] LOOP""",
        ),
    ),
)
FUNCTIONS = (RECEIPT, COMMAND)
