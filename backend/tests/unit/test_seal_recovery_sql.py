"""SC159. Keep the old unsigned cases separate from one unsealed signature."""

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
    operator_recovery_catalog,
    operator_recovery_upgrade,
    registered_history,
    registered_recovery_upgrade,
    seal_history,
    seal_recovery_upgrade,
    sealed_pair_gateway,
    sealed_pair_upgrade,
)


def test_reader_link_and_prefix_share_the_signed_history() -> None:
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
        operator_recovery_upgrade,
    ):
        link = upgrade._link(link)
        credit = upgrade._credit(credit)
    new = seal_recovery_upgrade
    assert new._marker(operator_recovery_catalog.CONTRACT) == new.CONTRACT
    reader = seal_history.HISTORY_QUERY
    prior = operator_history.HISTORY_QUERY
    assert text(reader).compile().params == text(prior).compile().params
    assert all("seal_retry" not in sql for sql in (prior, link, credit))
    current, prefix = new._link(link), new._credit(credit)
    for sql in (reader, current, prefix):
        assert sql.count(seal_history.HISTORY) == 1
        for body in (
            citation_history.CLOSED,
            dispatch_history.CLOSED,
            registered_history.CLOSED,
            operator_history.CLOSED,
            seal_history.CLOSED,
        ):
            assert sql.count(body) == 1
        assert "THEN 28 WHEN" in sql
        for step in ("registered_retry", "operator_retry", "seal_retry"):
            assert f"used.{step} OR NOT" in sql
        for revision in (156, 158, 159):
            assert f"prior{revision}.third_op=completed.third_op" in sql
            assert f"prior{revision}.predecessor=completed.predecessor" in sql
            assert f"NOT (prior{revision}.samples && next_roster.samples)" in sql
    assert "d.seal_retry OR NOT" in current
    assert "dispatch_retry,registered_retry,operator_retry,seal_retry)" in current
    assert "proof.seal_retry=((packet#" in prefix
    assert "proof.operator_retry=((packet#" in prefix
    for ambiguous in (current, link + link):
        with pytest.raises(ValueError, match="ambiguous"):
            new._link(ambiguous)
    with pytest.raises(ValueError, match="ambiguous"):
        new._credit(prefix)


def test_old_wire_shapes_and_one_collection_checkpoint_only() -> None:
    history = seal_history.HISTORY
    for extra in ("'citation_retry','dispatch_retry',", "'dispatch_retry',", ""):
        keys = extra + "'registered_retry','operator_retry','seal_retry'"
        assert f"-ARRAY[{keys}]" in history
    assert "-ARRAY['operator_retry','seal_retry'] pins," in history
    assert "(fresh#>'{continuation,lookup_retry}')-'seal_retry' pins," in history
    assert history.count("SELECT fresh#>'{continuation,lookup_retry}' pins,") == 1
    assert "WHERE x.prior=strategy158.prior" in operator_history.CLOSED
    sql = seal_history.CLOSED
    assert "158" not in sql and "WHERE x.prior=strategy159.prior" not in sql
    for clause in (
        "link159.operator_retry AND NOT link159.seal_retry",
        "plan159.seal=replacement.pins->>'seal_retry'",
        "plan159.owner_id=replacement.who AND plan159.trial_id=replacement.trial",
        "plan159.withdrawn<=replacement.opens AND replacement.pins ? 'operator_retry'",
        "original159.pins=jsonb_set",
        "replacement.pins-'seal_retry'",
        "pages159.seal=original159.pins->>'dispatch_retry'",
        "job159.state='cancelled' AND job159.finished_at=plan159.withdrawn",
        "cited159.prior=second159.binding AND cited159.rights=link159.rights",
        "vote159.approved>=cited159.proposed",
        "vote159.accepted_tx<>cited159.issued_tx",
        "root159.seq=1 AND root159.kind='collection' AND root159.position=0",
        "root159.evidence=cited159.proof",
        "root159.recorded>=vote159.approved",
        "root159.recorded<cited159.checked+interval '180 seconds'",
        "signed159.receipt=strategy159.receipt",
        "signed159.inventory=strategy159.inventory",
        "x.ticket=second159.ticket AND x.until_at>replacement.opens",
        "x.ticket=second159.ticket AND x.seq<>1",
        "WHERE x.ticket IN (first159.ticket,second159.ticket))=2",
    ):
        assert clause in sql
    for table in (
        "positions",
        "source_calls",
        "source_plan",
        "projections",
        "comparison_tasks",
    ):
        assert f"NOT EXISTS (SELECT FROM gmi.evaluation_{table} x" in sql
    assert "NOT EXISTS (SELECT FROM gmi.source_turns x" in sql


def test_signed_comparison_at_the_actual_time_and_binding_boundaries() -> None:
    # Use the actual joins with integer seconds in a portable in-memory fixture.
    sql = seal_history.CLOSED
    start = sql.index("JOIN gmi.evaluation_source_proposals strategy159")
    end = sql.index("JOIN gmi.evaluation_plans pages159", start)
    joins = sql[start:end].replace("gmi.", "").replace("interval '180 seconds'", "180")
    sources = """
        WITH second159(ticket,deadline) AS (VALUES (2,:deadline)),
        plan159(withdrawn,deadline) AS (VALUES (:withdrawn,400)),
        root159(head,recorded) AS (VALUES (50,90)),
        link159(rights) AS (VALUES (60)),
        evaluation_source_proposals(
            ticket,kind,prior,rights,checked,proposed,issued_tx
        ) AS (VALUES (:ticket,:kind,:prior,:rights,:checked,110,7)),
        evaluation_source_endorsements(prior,approved,accepted_tx) AS (
            SELECT :vote,:approved,:accepted WHERE :signed
        )
        SELECT count(*) FROM second159 CROSS JOIN plan159
            CROSS JOIN root159 CROSS JOIN link159
    """
    query = sources + joins
    valid: dict[str, int | str] = {
        "ticket": 2,
        "kind": "strategy",
        "prior": 50,
        "rights": 60,
        "checked": 100,
        "signed": 1,
        "vote": 50,
        "approved": 279,
        "accepted": 8,
        "deadline": 350,
        "withdrawn": 280,
    }
    with closing(sqlite3.connect(":memory:")) as db:
        assert db.execute(query, valid).fetchone() == (1,)
        assert db.execute(query, valid | {"approved": 110}).fetchone() == (1,)
        invalid: tuple[dict[str, int | str], ...] = (
            {"signed": 0},
            {"vote": 51},
            {"ticket": 1},
            {"kind": "collection"},
            {"prior": 51, "vote": 51},
            {"rights": 61},
            {"checked": 89, "approved": 111},
            {"accepted": 7},
            {"approved": 109},
            {"approved": 280, "withdrawn": 300},
            {"deadline": 279},
            {"withdrawn": 279, "approved": 278},
        )
        for bad in invalid:
            assert db.execute(query, valid | bad).fetchone() == (0,), bad


def test_single_slot_after_operator_close_and_transaction_rollback() -> None:
    ddl = " ".join(seal_recovery_upgrade._STORAGE.split())
    definition = ddl.split("ADD COLUMN ")[1].split(", DROP CONSTRAINT")[0]
    first, third = ddl.split("UNIQUE(")[1:]
    flags = first.split(")", 1)[0].split(",")[1:]
    assert flags[-2:] == ["operator_retry", "seal_retry"]
    assert third == "third_op," + ",".join(flags) + ")"
    old = "".join(operator_recovery_upgrade._STORAGE.split())
    for name, field in (("predecessor", "predecessor"), ("third", "third_op")):
        assert f"DROP CONSTRAINT evaluation_drafts_operator_{name}_key" in ddl
        assert f"UNIQUE({field}," + ",".join(flags[:-1]) + ")" in old
    fixed = ",".join(flags[:-2])
    unique = "UNIQUE(" + first.split(", ADD CONSTRAINT", 1)[0] + ", UNIQUE(" + third
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            f"CREATE TABLE links(predecessor,third_op,{fixed},operator_retry,"
            f"{definition},{unique})"
        )
        common = "?,?," + "1," * (len(flags) - 2)
        db.execute(
            f"INSERT INTO links(predecessor,third_op,{fixed},operator_retry)"
            f" VALUES ({common}?)",
            (1, 2, True),
        )
        insert = f"INSERT INTO links VALUES ({common}?,?)"
        db.execute(insert, (1, 2, False, False))
        db.commit()
        db.execute(insert, (1, 2, True, True))
        db.rollback()
        totals = "SELECT sum(seal_retry),count(*) FROM links"
        assert db.execute(totals).fetchone() == (0, 2)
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
        assert db.execute(totals).fetchone() == (1, 3)
