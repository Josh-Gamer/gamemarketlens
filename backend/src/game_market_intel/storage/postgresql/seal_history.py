"""SC159. Prove a timely signature but no comparison checkpoint.

The stopped SC158 ticket and its expired signature are historical facts.
Only the original signed pages remain eligible for a fresh independent review.
"""

import re

from game_market_intel.storage.postgresql import operator_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def _aliases(sql: str) -> str:
    return re.sub(r"\b([a-z]+)158\b", r"\g<1>159", sql)


def _closed() -> str:
    sql = replace_once(
        _aliases(operator_history.CLOSED),
        "link159.registered_retry AND NOT link159.operator_retry",
        "link159.operator_retry AND NOT link159.seal_retry",
    )
    sql = replace_once(
        sql,
        "plan159.seal=replacement.pins->>'operator_retry'",
        "plan159.seal=replacement.pins->>'seal_retry'",
    )
    sql = replace_once(
        sql,
        "replacement.pins ? 'registered_retry'",
        "replacement.pins ? 'operator_retry'",
    )
    sql = replace_once(
        sql, "replacement.pins-'operator_retry'", "replacement.pins-'seal_retry'"
    )
    # Both endorsements must belong to the old ticket. The proposal prior is
    # unique and points at the only journal head, the signed collection.
    sql = replace_once(
        sql,
        "    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements x\n"
        "        WHERE x.prior=strategy159.prior)\n",
        "",
    )
    expired = "    AND strategy159.checked+interval '180 seconds'<=plan159.withdrawn"
    return replace_once(
        sql,
        expired,
        expired
        + """
JOIN gmi.evaluation_source_endorsements endorsement159
    ON endorsement159.prior=strategy159.prior
    AND endorsement159.accepted_tx<>strategy159.issued_tx
    AND endorsement159.approved>=strategy159.proposed
    AND endorsement159.approved<strategy159.checked+interval '180 seconds'
    AND endorsement159.approved<second159.deadline
    AND second159.deadline<=plan159.deadline""",
    )


# Shared by the restricted gateway, prefix check and independent history reader.
CLOSED = _closed()


def _history() -> str:
    # Each preceding comparison sees exactly its own packet fields. This
    # continuation adds no source permits and keeps the original inventory.
    sql = operator_history.HISTORY
    for keys in (
        "'citation_retry','dispatch_retry','registered_retry'",
        "'dispatch_retry','registered_retry'",
        "'registered_retry'",
    ):
        sql = replace_once(
            sql,
            f"-ARRAY[{keys},'operator_retry']",
            f"-ARRAY[{keys},'operator_retry','seal_retry']",
        )
    sql = replace_once(
        sql,
        "SELECT (fresh#>'{continuation,lookup_retry}')-'operator_retry' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')"
        "-ARRAY['operator_retry','seal_retry'] pins,",
    )
    sql = replace_once(
        sql,
        "SELECT fresh#>'{continuation,lookup_retry}' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')-'seal_retry' pins,",
    )
    previous = (
        "AND (used.operator_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'operator_retry') IS TRUE))"
    )
    sql = replace_once(
        sql,
        previous + ")",
        previous + " AND (used.seal_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'seal_retry') IS TRUE)))",
    )
    # Reuse all outer operation, roster, target and path checks. Only the
    # terminal clause receives the signed, unsealed predecessor predicate.
    gate = (
        "    AND (NOT ((fresh#>'{continuation,lookup_retry}' ? 'operator_retry')"
        " IS TRUE)"
    )
    _, tail = operator_history.HISTORY.split(gate)
    return (
        sql
        + replace_once(gate, "'operator_retry'", "'seal_retry'")
        + _aliases(replace_once(tail, operator_history.CLOSED, CLOSED))
    )


HISTORY = _history()
HISTORY_QUERY = replace_once(
    operator_history.HISTORY_QUERY, operator_history.HISTORY, HISTORY
)
