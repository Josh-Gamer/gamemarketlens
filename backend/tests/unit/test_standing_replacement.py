"""SC189 guards apply to live admission and to both copies of the old ledger."""

import sqlite3
from contextlib import closing

import pytest

from game_market_intel.storage.postgresql import (
    standing_expired,
    standing_successions,
)
from game_market_intel.storage.postgresql import (
    standing_replacement as replacement,
)


def test_original_predicates_survive_the_upgrade() -> None:
    earlier = standing_expired._HISTORY
    admission = standing_successions._SUCCESSION + earlier
    history = replacement._history(earlier)
    live = replacement.enable(admission)
    assert history == replacement.submit(earlier)
    assert live.endswith(history)
    assert live.count("gmi.provider_replacements") == 2
    assert live.count("prior.reserved+(a.deadline-a.starts)") == 1
    assert "a.deadline-a.starts<=interval '100 minutes'" in live
    assert "g.cycle=prior.n+1 AND v.cycle=prior.n" in live
    assert "g.max_minutes" in live
    assert "t.intent=approved.first_intent AND t.intent=g.first_intent" in history
    assert "t.deadline<=s.deadline AND t.deadline<=z.recorded" in history
    assert "approved.inserted_xid<>pg_current_xact_id()" in history
    for update, old, new in (
        (replacement.enable, admission, live),
        (replacement.submit, earlier, history),
    ):
        for malformed in ("", old + old, new):
            with pytest.raises(ValueError, match="predecessor is ambiguous"):
                update(malformed)


@pytest.mark.parametrize(("grant", "scope"), [("g", "a"), ("approved", "s")])
def test_scope_window(grant: str, scope: str) -> None:
    # Millisecond-free seconds on this in-memory fixture. PostgreSQL verifies
    # the actual timestamptz arithmetic, role checks and uniqueness separately.
    check = replacement._window(grant, scope)
    assert check.count("interval '20 minutes'") == 1
    # SQLite requires a nonempty projection in an EXISTS subquery.
    assert check.count("SELECT FROM") == 1
    job = check.replace("interval '20 minutes'", "1200").replace(
        "SELECT FROM", "SELECT 1 FROM"
    )
    query = f"""
        SELECT {job}
        FROM (SELECT 10 AS not_before, 100 AS until_at,
                     'old' AS "authorization") {grant},
             (SELECT ? AS starts, ? AS deadline,
                     2 AS request, 3 AS execution_permit) {scope}
    """
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("pg_current_xact_id", 0, lambda: 99)
        db.executescript("""
            ATTACH DATABASE ':memory:' AS gmi;
            CREATE TABLE gmi.provider_replacements(
                original, not_before, recorded, until_at,
                request, execution_permit, inserted_xid);
        """)

        def allowed(start: int, end: int) -> bool:
            return bool(db.execute(query, (start, end)).fetchone() == (1,))

        assert allowed(10, 100)
        assert not allowed(9, 100)
        assert not allowed(100, 101)
        assert not allowed(110, 800)
        db.execute(
            "INSERT INTO gmi.provider_replacements VALUES ('old',100,110,2000,2,3,98)"
        )
        assert allowed(10, 100)  # original historical metadata remains verifiable
        assert allowed(110, 800)
        assert not allowed(109, 800)
        assert not allowed(110, 801)
        for bad in (
            "original='other'",
            "not_before=99",
            "recorded=111",
            "until_at=1999",
            "request=4",
            "execution_permit=4",
            "inserted_xid=99",
        ):
            db.execute("SAVEPOINT change")
            db.execute(f"UPDATE gmi.provider_replacements SET {bad}")
            assert not allowed(110, 800)
            db.execute("ROLLBACK TO change")
            db.execute("RELEASE change")
            assert allowed(110, 800)
