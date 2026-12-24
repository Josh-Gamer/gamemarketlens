"""Exercise the forecast from the installed SC159 claim transformation."""

import re
import sqlite3
from contextlib import closing

import pytest

from game_market_intel.storage.postgresql import (
    acquisition_upgrade,
    citation_handoff,
    comparison_reference_sql,
    draft_upgrade,
    evaluation_journal,
    evaluation_reference_gates,
    seal_lease,
    source_lease_upgrade,
)


def _predecessor() -> str:
    claim = evaluation_journal.definitions().split("AS $claim$")[1].split("$claim$;")[0]
    sql = acquisition_upgrade.acquisition_lease(evaluation_reference_gates.claim(claim))
    sql = source_lease_upgrade.acquisition_lease(
        draft_upgrade._transfer(sql, claim=True)
    )
    return citation_handoff.claim(comparison_reference_sql.claim(sql))


def test_extension_uses_only_committed_matching_collection_time() -> None:
    old = _predecessor()
    sql = seal_lease.claim(old)
    assert "seal_retry" not in old
    for check in (
        "IF t.lane=2 AND EXISTS (",
        "a.lane=1 AND d.seal_retry",
        "d.approved_tx<>pg_current_xact_id()",
        "d.seal_ready_tx<>pg_current_xact_id()",
        "d.seal_ready_tx<>y.accepted_tx",
        "least(expiry,d.expires,z.checked+interval '240 seconds')",
        "expiry=stamp+interval '180 seconds'",
        "j.kind='collection' AND j.position=0",
        "j.head=gmi.evaluation_tip(task)",
        "z.prior=j.prior AND z.proof=j.evidence",
        "y.approved BETWEEN z.proposed AND j.recorded",
        "y.accepted_tx<>pg_current_xact_id()",
    ):
        assert check in sql
    assert citation_handoff.EFFECTIVE in sql
    assert sql.index("gmi.evaluation_prefix_count") < sql.index("expiry:=coalesce")
    assert sql.index("INTO STRICT expiry") < sql.index("ELSIF expiry=")
    with pytest.raises(ValueError, match="ambiguous"):
        seal_lease.claim(sql + sql)


def test_one_grant_clips_to_rights_ticket_and_policy() -> None:
    sql = seal_lease.claim(_predecessor())
    expression = sql.split("expiry:=coalesce((")[1].split("FROM gmi.")[0]
    # Translate only PostgreSQL units and scalar min/max for offline SQLite.
    expression = re.sub(r"interval '([0-9.]+) seconds'", r"\1", expression)
    expression = expression.replace("least(", "min(").replace("greatest(", "max(")
    query = f"""
        WITH t(deadline) AS (VALUES (:ticket)), d(expires) AS (VALUES (:rights)),
        z(checked,proposed) AS (VALUES (0,:prep)), y(approved) AS (VALUES (:approval)),
        grant_time(stamp,expiry) AS (VALUES (0,180))
        {expression} FROM t,d,z,y,grant_time
    """
    with closing(sqlite3.connect(":memory:")) as db:
        for prep, approval, ticket, rights, expected in (
            (25, 92, 600, 600, 180),
            (30, 132, 600, 600, 203.065),
            (30, 170, 600, 600, 240),
            (30, 170, 192, 600, 192),
            (30, 170, 600, 191, 191),
        ):
            args = dict(prep=prep, approval=approval, ticket=ticket, rights=rights)
            assert db.execute(query, args).fetchone()[0] == pytest.approx(expected)
