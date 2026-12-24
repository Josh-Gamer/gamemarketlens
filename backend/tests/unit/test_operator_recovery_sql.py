"""SC158. Exercise the installed SQL chain and both one-use constraints."""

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
    operator_history,
    operator_recovery_upgrade,
    registered_history,
    registered_recovery_upgrade,
    sealed_pair_gateway,
    sealed_pair_upgrade,
    standing_extension_catalog,
)


def test_upgrade_preserves_prior_checks_on_reader_gateway_and_credit() -> None:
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
        registered_recovery_upgrade,
    ):
        link = upgrade._link(link)
        credit = upgrade._credit(credit)
    # SC157 only changed the standing intake and version markers.
    new = operator_recovery_upgrade
    assert new._marker(standing_extension_catalog.CONTRACT) == new.CONTRACT
    reader = operator_history.HISTORY_QUERY
    prior = registered_history.HISTORY_QUERY
    assert text(reader).compile().params == text(prior).compile().params
    assert all("operator_retry" not in sql for sql in (prior, link, credit))
    current = new._link(link)
    prefix = new._credit(credit)
    for sql in (reader, current, prefix):
        assert sql.count(operator_history.HISTORY) == 1
        for body in (
            citation_history.CLOSED,
            dispatch_history.CLOSED,
            registered_history.CLOSED,
            operator_history.CLOSED,
        ):
            assert sql.count(body) == 1
        assert "THEN 28 WHEN" in sql
        for step in ("registered_retry", "operator_retry"):
            assert f"used.{step} OR NOT" in sql
        for revision in (156, 158):
            assert f"prior{revision}.third_op=completed.third_op" in sql
            assert f"prior{revision}.predecessor=completed.predecessor" in sql
            assert f"NOT (prior{revision}.samples && next_roster.samples)" in sql
    assert "d.operator_retry OR NOT" in current
    assert "dispatch_retry,registered_retry,operator_retry)" in current
    assert "proof.operator_retry=((packet#" in prefix
    assert "proof.registered_retry=((packet#" in prefix
    for ambiguous in (current, link + link):
        with pytest.raises(ValueError, match="ambiguous"):
            new._link(ambiguous)
    with pytest.raises(ValueError, match="ambiguous"):
        new._credit(prefix)


def test_history_projects_only_keys_missing_from_each_older_packet() -> None:
    history = operator_history.HISTORY
    keys = "'citation_retry','dispatch_retry','registered_retry','operator_retry'"
    assert f"-ARRAY[{keys}] pins" in history
    assert "-ARRAY['dispatch_retry','registered_retry','operator_retry']," in history
    assert "-ARRAY['registered_retry','operator_retry'] pins," in history
    assert "(fresh#>'{continuation,lookup_retry}')-'operator_retry' pins," in history
    assert history.count("SELECT fresh#>'{continuation,lookup_retry}' pins,") == 1
    sql = operator_history.CLOSED
    assert "156" not in sql
    for clause in (
        "link158.registered_retry AND NOT link158.operator_retry",
        "plan158.seal=replacement.pins->>'operator_retry'",
        "plan158.owner_id=replacement.who AND plan158.trial_id=replacement.trial",
        "plan158.withdrawn<=replacement.opens",
        "replacement.pins ? 'registered_retry'",
        "original158.pins=jsonb_set",
        "replacement.pins-'operator_retry'",
        "pages158.seal=original158.pins->>'dispatch_retry'",
        "job158.state='cancelled' AND job158.finished_at=plan158.withdrawn",
        "root158.evidence=cited158.proof",
        "root158.recorded>=vote158.approved",
        "strategy158.prior=root158.head",
        "strategy158.checked+interval '180 seconds'<=plan158.withdrawn",
        "signed158.receipt=strategy158.receipt",
        "signed158.inventory=strategy158.inventory",
        "WHERE x.prior=strategy158.prior",
        "x.ticket=second158.ticket AND x.until_at>replacement.opens",
        "x.ticket=second158.ticket AND x.seq<>1",
    ):
        assert clause in sql
    for table in ("positions", "source_calls", "projections", "comparison_tasks"):
        assert f"NOT EXISTS (SELECT FROM gmi.evaluation_{table} x" in sql


def test_old_slots_stay_unique_and_one_successor_requires_registration() -> None:
    # Only the portable column definition and both unique keys run on SQLite.
    ddl = " ".join(operator_recovery_upgrade._STORAGE.split())
    definition = ddl.split("ADD COLUMN ")[1].split(", DROP CONSTRAINT")[0]
    first, third = ddl.split("UNIQUE(")[1:]
    flags = first.split(")", 1)[0].split(",")[1:]
    assert flags[-2:] == ["registered_retry", "operator_retry"]
    assert third == "third_op," + ",".join(flags) + ")"
    old = "".join(registered_recovery_upgrade._STORAGE.split())
    for name, field in (("predecessor", "predecessor"), ("third", "third_op")):
        assert f"DROP CONSTRAINT evaluation_drafts_registered_{name}_key" in ddl
        assert f"UNIQUE({field}," + ",".join(flags[:-1]) + ")" in old
    fixed = ",".join(flags[:-2])
    unique = "UNIQUE(" + first.split(", ADD CONSTRAINT", 1)[0] + ", UNIQUE(" + third
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            f"CREATE TABLE links(predecessor,third_op,{fixed},registered_retry,"
            f"{definition},{unique})"
        )
        common = "?,?," + "1," * (len(flags) - 2)
        db.execute(
            f"INSERT INTO links(predecessor,third_op,{fixed},registered_retry)"
            f" VALUES ({common}?)",
            (1, 2, True),
        )
        insert = f"INSERT INTO links VALUES ({common}?,?)"
        db.execute(insert, (1, 2, False, False))
        db.execute(insert, (1, 2, True, True))
        for row in (
            (1, 3, True, True),
            (3, 2, True, True),
            (1, 2, True, False),
            (1, 2, False, False),
            (4, 5, False, True),
        ):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(insert, row)
        counts = db.execute("SELECT sum(operator_retry),count(*) FROM links")
        assert counts.fetchone() == (1, 3)
