"""SC156 migration assembly and bounded registration slots, without live data."""

import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import text

from game_market_intel.storage.postgresql import (
    citation_history,
    citation_recovery_upgrade,
    comparison_resume_upgrade,
    dispatch_history,
    dispatch_recovery_upgrade,
    lookup_retry_upgrade,
    observer_retry_upgrade,
    registered_history,
    registered_recovery_upgrade,
    sealed_pair_gateway,
    sealed_pair_upgrade,
)


def test_reader_link_and_prefix_use_the_same_history() -> None:
    link = sealed_pair_gateway.gateway()
    credit = sealed_pair_upgrade._credit(
        "IF packet#>'{continuation,recheck}' IS NOT NULL AND ("
    )
    for upgrade in (
        lookup_retry_upgrade,
        observer_retry_upgrade,
        comparison_resume_upgrade,
        citation_recovery_upgrade,
        dispatch_recovery_upgrade,
    ):
        link = upgrade._link(link)
        credit = upgrade._credit(credit)
    reader = registered_history.HISTORY_QUERY
    for prior in (dispatch_history.HISTORY_QUERY, link, credit):
        assert "registered_retry" not in prior
    before = text(dispatch_history.HISTORY_QUERY).compile().params
    assert text(reader).compile().params == before
    current = registered_recovery_upgrade._link(link)
    prefix = registered_recovery_upgrade._credit(credit)
    for sql in (reader, current, prefix):
        assert sql.count(registered_history.HISTORY) == 1
        assert citation_history.CLOSED in sql and dispatch_history.CLOSED in sql
        assert sql.count(registered_history.CLOSED) == 1
        assert "used.registered_retry OR NOT" in sql
        assert "prior156.third_op=completed.third_op" in sql
        assert "prior156.predecessor=completed.predecessor" in sql
        assert "THEN 28 WHEN" in sql
    assert "d.registered_retry OR NOT" in current
    assert "dispatch_retry,registered_retry)" in current
    assert "proof.registered_retry=((packet#" in prefix
    for unexpected in (current, link + link):
        with pytest.raises(ValueError, match="ambiguous"):
            registered_recovery_upgrade._link(unexpected)


def test_only_stopped_inheritance_with_expired_unsigned_comparison() -> None:
    sql = registered_history.CLOSED
    for condition in (
        "plan156.seal=replacement.pins->>'registered_retry'",
        "replacement.pins ? 'dispatch_retry'",
        "original156.pins=jsonb_set",
        "plan156.withdrawn<=replacement.opens",
        "job156.state='cancelled'",
        "dormant156.activated_at IS NULL",
        "root156.evidence=cited156.proof",
        "root156.recorded>=vote156.approved",
        "strategy156.prior=root156.head",
        "strategy156.checked+interval '180 seconds'<=plan156.withdrawn",
        "signed156.receipt=strategy156.receipt",
        "signed156.inventory=strategy156.inventory",
        "WHERE x.prior=strategy156.prior",
        "x.ticket=second156.ticket AND x.seq<>1",
    ):
        assert condition in sql
    for table in ("positions", "source_calls", "projections", "comparison_tasks"):
        assert f"NOT EXISTS (SELECT FROM gmi.evaluation_{table} x" in sql


def test_distinct_old_and_new_slots_still_reject_reuse() -> None:
    # Exercise the actual portable CHECK and both UNIQUE constraints only.
    ddl = " ".join(registered_recovery_upgrade._STORAGE.split())
    definition = ddl.split("ADD COLUMN ")[1].split(", DROP CONSTRAINT")[0]
    first, third = ddl.split("UNIQUE(")[1:]
    flags = first.split(")", 1)[0].split(",")[1:]
    assert flags[-2:] == ["dispatch_retry", "registered_retry"]
    assert third == "third_op," + ",".join(flags) + ")"
    old = " ".join(dispatch_recovery_upgrade._STORAGE.split())
    assert "UNIQUE(predecessor," + ",".join(flags[:-1]) + ")" in old
    fixed = ",".join(flags[:-2])
    unique = "UNIQUE(" + first.split(", ADD CONSTRAINT", 1)[0] + ", UNIQUE(" + third
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            f"CREATE TABLE links(predecessor,third_op,{fixed},dispatch_retry,"
            f"{definition},{unique})"
        )
        insert = "INSERT INTO links VALUES (?,?," + "1," * (len(flags) - 2) + "?,?)"
        db.execute(insert, (1, 2, True, False))
        db.execute(insert, (1, 2, True, True))
        for row in ((1, 3, True, True), (3, 2, True, True), (4, 5, False, True)):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(insert, row)
        assert db.execute("SELECT count(*) FROM links").fetchone() == (2,)
