"""Inactive successor transforms for included-price history transport failures.

Old receipts keep their exact shape. Missing responses are explicit terminal
states, never HTTP observations or evidence. No historical SQL is rewritten.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed exact predecessor fragments; native rollback/ACL proof is separate.
# ruff: noqa: E501

TERMINAL = "('settled','released','transport_timeout','transport_failure')"
FAILURES = "('transport_timeout','transport_failure')"

DDL = """
ALTER TABLE gmi.competition_collection_events
    DROP CONSTRAINT competition_collection_events_action_check;
ALTER TABLE gmi.competition_collection_events
    ADD CONSTRAINT competition_collection_events_action_check
    CHECK(action IN ('register','source_dispatch','source_return','source_settle',
        'source_release','release_unused','complete','fail','expire','recover','append_candidates',
        'source_timeout','source_failure'));
"""


def validator(previous: str) -> str:
    value = replace_once(
        previous,
        "COALESCE(state,'') NOT IN ('reserved','dispatched','returned','settled','released')",
        "COALESCE(state,'') NOT IN ('reserved','dispatched','returned','settled','released','transport_timeout','transport_failure')",
    )
    value = replace_once(
        value,
        "        IF stage='history' THEN",
        "        IF state IN " + FAILURES + " AND stage<>'history' THEN\n"
        "            RAISE EXCEPTION 'Transport terminal is history-only.';\n"
        "        END IF;\n        IF stage='history' THEN",
    )
    value = replace_once(
        value,
        "(state='settled' AND item->'spent_usd_nano' IS DISTINCT FROM '0'::jsonb)",
        "(state IN ('settled','transport_timeout','transport_failure') AND item->'spent_usd_nano' IS DISTINCT FROM '0'::jsonb)",
    )
    return replace_once(
        value,
        "(state<>'settled' AND item->'spent_usd_nano' IS DISTINCT FROM 'null'::jsonb)",
        "(state NOT IN ('settled','transport_timeout','transport_failure') AND item->'spent_usd_nano' IS DISTINCT FROM 'null'::jsonb)",
    )


def advance(previous: str) -> str:
    value = replace_once(
        previous,
        "OR (prior='dispatched' AND p_state='returned')",
        "OR (prior='dispatched' AND (p_state='returned' OR (stage='history' AND p_state IN "
        + FAILURES
        + ")))",
    )
    return replace_once(
        value,
        "IF p_state='settled' THEN item:=jsonb_set(item,'{spent_usd_nano}','0'::jsonb); END IF;",
        "IF p_state IN ('settled','transport_timeout','transport_failure') THEN item:=jsonb_set(item,'{spent_usd_nano}','0'::jsonb); END IF;",
    )


def terminal(previous: str) -> str:
    return replace_once(previous, "NOT IN ('settled','released')", "NOT IN " + TERMINAL)


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "'source_settle','source_release')",
        "'source_settle','source_release','source_timeout','source_failure')",
    )
    value = replace_once(
        value,
        "        IF p_action='release_unused' THEN",
        """        IF p_action IN ('source_timeout','source_failure') AND (
            item.state<>'collecting' OR stage IS DISTINCT FROM 'history'
            OR call_row->>'state' IS DISTINCT FROM 'dispatched'
            OR call_row->'observation' IS DISTINCT FROM 'null'::jsonb
            OR call_row->'spent_usd_nano' IS DISTINCT FROM 'null'::jsonb
            OR item.plan->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge')
        THEN RAISE EXCEPTION 'History failure classification unavailable.'; END IF;
        IF p_action='release_unused' THEN""",
    )
    value = replace_once(
        value,
        "WHEN 'source_return' THEN 'returned' WHEN 'source_settle' THEN 'settled'",
        "WHEN 'source_return' THEN 'returned' WHEN 'source_settle' THEN 'settled'\n"
        "                    WHEN 'source_timeout' THEN 'transport_timeout' WHEN 'source_failure' THEN 'transport_failure'",
    )
    return terminal(value)


def resumable(previous: str) -> str:
    # Preserve both existing paths (saved extension and normal research).
    value = previous
    for indent in (20, 16):
        old = "\n" + " " * indent + "WHERE x->>'state' NOT IN('settled','released'));"
        new = "\n" + " " * indent + "WHERE x->>'state' NOT IN" + TERMINAL + ");"
        value = replace_once(value, old, new)
    return value


TRANSFORMS = {
    "competition_receipts_validate(jsonb)": validator,
    "competition_receipt_advance(jsonb,text,text,jsonb)": advance,
    "competition_collection_command(uuid,text,uuid,text,text,text,jsonb,bytea)": command,
    "product_job_collection_checkpoint(gmi.product_jobs)": resumable,
}
