"""Synthetic predicates only. Verify transactions and roles separately on PostgreSQL."""

import sqlite3
from contextlib import closing
from itertools import product

from game_market_intel.storage.postgresql import (
    standing_companion_delivery as candidate,
)
from game_market_intel.storage.postgresql import standing_companion_receipts as proof
from game_market_intel.storage.postgresql import standing_delivery as prior
from game_market_intel.storage.postgresql import standing_intake as intake


def test_restore_exact_installed_definitions_and_keep_authority() -> None:
    old = (prior.receive(), prior.present(), prior.confirm())
    restored = candidate.statements(restore=True)
    assert restored == tuple(
        ddl.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1) for ddl in old
    )
    direct, offer, accept = updates = candidate.statements()
    assert candidate._DIRECT in direct
    assert candidate._PRESENT in offer and candidate._PROFILE in offer
    assert candidate._CONFIRM in accept and candidate._CONFIRM_TIMES in accept
    companion = candidate.companion()
    assert "t.lane IN ('identity','prepared')" in companion
    assert proof.SAVE in companion
    assert proof.GUARD in companion and proof.GUARD in accept
    assert proof.SAVE not in offer and proof.SAVE not in accept
    assert f"REVOKE ALL ON FUNCTION gmi.{candidate.COMPANION} FROM PUBLIC" in companion
    assert f"DROP FUNCTION gmi.{candidate.COMPANION}" in candidate.isolated_change(
        restore=True
    )
    assert "provider_companion_receipts" in candidate.isolated_change()
    assert "FOR UPDATE OF m" in proof.GUARD
    assert "INSERT INTO gmi.provider_deliveries" not in offer
    assert "INSERT INTO gmi.provider_confirmations" in accept
    assert "b.challenge=p_challenge" in accept
    assert "b.inserted_xid<>pg_current_xact_id()" in accept
    for ddl in (offer, accept):
        assert candidate._PRESENT_TIMES in ddl
        assert "INTO STRICT cutoff" in ddl and "clock_timestamp()>=cutoff" in ddl
    for original, updated in zip(restored, updates, strict=True):
        assert updated.split("DECLARE")[0] == original.split("DECLARE")[0]
        assert updated.split("$receive$;")[-1] == original.split("$receive$;")[-1]
        assert intake._SERVICE in updated
        assert "t.session_pin=" in updated and "d.session_pin=t.session_pin" in updated
        assert "result.proof=p_receipt" in updated
        assert "r.closed AND NOT r.failed" in updated
        assert "clock_timestamp()<least(t.deadline,o.expires,d.valid_until)" in updated


# Use the actual fragments with SQL NULL semantics. The application supplies
# a profile supplement only for a reviewed profile, never for another lane.
_ROUTES = f"""
SELECT CASE WHEN {candidate._DIRECT} THEN 1 ELSE 0 END,
       CASE WHEN {candidate._PRESENT} THEN 1 ELSE 0 END,
       CASE WHEN {candidate._CONFIRM} THEN 1 ELSE 0 END
FROM (SELECT :lane AS lane) t,
     (SELECT :seal AS original, :saved AS review, :at AS recorded,
             'expected' AS expected) b,
     (SELECT :seal AS p_original, :review AS p_review,
             :challenge AS p_challenge, :client AS p_client) args
"""


def test_exact_routes_and_nullable_review_binding() -> None:
    seal, supplement = "a" * 64, "b" * 64
    lanes = ("name", "profile", "identity", "prepared", "web", "pdf", "other")
    legal = {
        ("name", None, None): "0",
        ("profile", seal, None): "0",
        ("profile", seal, supplement): "1",
        ("profile", seal, "c" * 64): "1",
        ("identity", seal, None): "2",
        ("prepared", seal, None): "3",
    }
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("statement_timestamp", 0, lambda: 10)
        for lane, original, saved, prefix, review, client, at in product(
            lanes,
            (None, seal),
            (None, supplement),
            "0123f",
            (None, supplement, "c" * 64),
            ("expected", "wrong"),
            (10, 11),
        ):
            args = dict(
                lane=lane,
                seal=original,
                saved=saved,
                challenge=prefix + "d" * 63,
                review=review,
                client=client,
                at=at,
            )
            direct, offer, accept = db.execute(_ROUTES, args).fetchone()
            assert direct == (lane in ("web", "pdf"))
            assert offer == (legal.get((lane, original, review)) == prefix)
            assert accept == (
                legal.get((lane, original, saved)) == prefix
                and saved == review
                and client == "expected"
                and at <= 10
            )


def test_recorded_times_cannot_run_backwards() -> None:
    query = f"""
        SELECT {candidate._PRESENT_TIMES} AND {candidate._CONFIRM_TIMES}
        FROM (SELECT 1 AS submitted) t, (SELECT ? AS approved) o,
             (SELECT 3 AS recorded) f, (SELECT ? AS recorded) b,
             (SELECT ? AS recorded) v, (SELECT ? AS recorded) z
    """
    with closing(sqlite3.connect(":memory:")) as db:
        for times in ((1, 3, 3, 3), (2, 4, 5, 6)):
            assert db.execute(query, times).fetchone() == (1,)
        for times in ((0, 4, 5, 6), (2, 2, 4, 5), (2, 4, 3, 5), (2, 4, 5, 4)):
            assert db.execute(query, times).fetchone() == (0,)
