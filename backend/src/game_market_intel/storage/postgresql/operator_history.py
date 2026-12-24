"""SC158. Verify the additional stopped comparison without issuing new work."""

import re

from game_market_intel.storage.postgresql import registered_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def _aliases(sql: str) -> str:
    """Keep both checks in one query with distinct relation names."""
    return re.sub(r"\b([a-z]+)156\b", r"\g<1>158", sql)


def _closed() -> str:
    # SC156 stopped in the same state as SC155. Both proposals must still
    # agree with the signed SC154 pages identified by dispatch_retry.
    sql = replace_once(
        _aliases(registered_history.CLOSED),
        "link158.dispatch_retry AND NOT link158.registered_retry",
        "link158.registered_retry AND NOT link158.operator_retry",
    )
    sql = replace_once(
        sql,
        "plan158.seal=replacement.pins->>'registered_retry'",
        "plan158.seal=replacement.pins->>'operator_retry'",
    )
    sql = replace_once(
        sql,
        "replacement.pins ? 'dispatch_retry'",
        "replacement.pins ? 'registered_retry'",
    )
    return replace_once(
        sql, "replacement.pins-'registered_retry'", "replacement.pins-'operator_retry'"
    )


# Standalone fragment for the independent Operator handoff readback.
CLOSED = _closed()


def _history() -> str:
    # Older comparisons omit only the fields introduced after their seal.
    # Neither of the last two attempts adds to the 28 source permits.
    sql = registered_history.HISTORY
    for keys in ("'citation_retry','dispatch_retry'", "'dispatch_retry'"):
        sql = replace_once(
            sql,
            f"-ARRAY[{keys},'registered_retry']",
            f"-ARRAY[{keys},'registered_retry','operator_retry']",
        )
    sql = replace_once(
        sql,
        "SELECT (fresh#>'{continuation,lookup_retry}')-'registered_retry' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')"
        "-ARRAY['registered_retry','operator_retry'] pins,",
    )
    sql = replace_once(
        sql,
        "SELECT fresh#>'{continuation,lookup_retry}' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')-'operator_retry' pins,",
    )
    previous = (
        "AND (used.registered_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'registered_retry') IS TRUE))"
    )
    sql = replace_once(
        sql,
        previous + ")",
        previous + " AND (used.operator_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'operator_retry') IS TRUE)))",
    )
    # Reuse the complete binding to both original operations, disjoint
    # samples, the sealed pair, paths and the second target. Require one
    # unambiguous terminal clause in the frozen SC156 definition.
    gate = (
        "    AND (NOT ((fresh#>'{continuation,lookup_retry}' ? 'registered_retry')"
        " IS TRUE)"
    )
    _, tail = registered_history.HISTORY.split(gate)
    return (
        sql
        + replace_once(gate, "'registered_retry'", "'operator_retry'")
        + _aliases(replace_once(tail, registered_history.CLOSED, CLOSED))
    )


HISTORY = _history()
HISTORY_QUERY = replace_once(
    registered_history.HISTORY_QUERY, registered_history.HISTORY, HISTORY
)
