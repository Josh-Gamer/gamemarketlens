"""SC182. Check the empty eighth and preserve the two expired first names."""

from collections.abc import Callable
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    standing_continuation,
    standing_final,
    standing_followon,
    standing_intake,
    standing_reentry,
    standing_reentry_catalog,
    standing_resume,
    standing_return,
    standing_return_catalog,
    standing_return_upgrade,
    standing_successor,
)


def test_return_preserves_earlier_unrenewed_checks() -> None:
    sql = standing_return.storage()
    assert "cycle IN (4,5,6,7,8,9) AND followon IS NOT NULL" in sql
    assert (
        sql.replace("(4,5,6,7,8,9)", "(4,5,6,7,8)").replace(
            "(2,3,4,5,6,7,8,9)", "(2,3,4,5,6,7,8)"
        )
        == standing_reentry.storage()
    )
    assert standing_return_catalog.REVISION == "r6rt0213"
    assert standing_return_catalog.CONTRACT == "gml-security-v182-standing-return"
    assert standing_return_catalog.COUNTS == standing_reentry_catalog.COUNTS
    assert (
        standing_return_upgrade._marker(standing_reentry_catalog.CONTRACT)
        == standing_return_catalog.CONTRACT
    )


def test_keep_two_expired_tasks_and_no_downstream_activity() -> None:
    original = standing_continuation.enable(
        standing_final.enable(standing_followon.enable())
    )
    base = standing_resume.enable(standing_successor.enable(original))
    old = standing_reentry.enable(base)
    sql = standing_return.enable(old)
    assert "prior.n IN (3,4,5,6,7,8) AND f.singleton" in sql
    assert "prior.n=prior.last_cycle" in sql
    assert "prior.closed AND (CASE WHEN prior.n=8 THEN" in sql
    assert "prior.reserved<=interval '800 minutes'" in sql
    assert sql.count("a.deadline-a.starts<=interval '100 minutes'") == 3
    for ceiling in ("10 hours", "700 minutes", "800 minutes", "900 minutes"):
        assert f"prior.reserved+(a.deadline-a.starts)<=interval '{ceiling}'" in sql
    assert "a.deadline<=a.starts+interval '3 hours'" in sql
    assert "count(*)=prior.n-1" in sql
    assert "v.cycle BETWEEN 2 AND prior.n" in sql
    assert "v.cycle=prior.n OR z.recorded<=" in sql
    assert "AND (v.cycle NOT IN (6,7) OR (" in sql
    assert "count(*)=1 AND bool_and(" in sql
    assert "t.ordinal=1 AND t.lane='name' AND t.supersedes IS NULL" in sql
    assert "t.submitted BETWEEN k.recorded AND z.recorded" in sql
    assert "t.deadline<=least(s.deadline,a.starts)" in sql
    assert "execution_permit=v.execution_permit AND v.cycle NOT IN (6,7)" in sql
    tail = "UNION ALL SELECT FROM gmi.provider_observations"
    end = "AND prior.n=prior.last_cycle"
    assert sql.split(tail, 1)[1].split(end)[0] == old.split(tail, 1)[1].split(end)[0]
    assert sql.count("WHERE execution_permit=v.execution_permit") == 6


def test_first_name_matches_both_predecessors_and_has_a_fresh_parent() -> None:
    original = standing_continuation.submit(
        standing_final.submit(standing_intake.service())
    )
    base = standing_resume.submit(standing_successor.submit(original))
    old = standing_reentry.submit(base)
    sql = standing_return.submit(old)
    assert "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9)" in sql
    assert "WHERE execution_permit=p_scope AND cycle IN (8,9)" in sql
    session = sql.index("Invalid task session")
    deadline = sql.index("Task deadline unavailable")
    conflict = sql.index("Task history intent differs")
    assert session < sql.index("cycle=9)") < deadline < conflict
    assert conflict < sql.index("IF (p_deadline<=a.deadline")
    assert "AND t.intent IS DISTINCT FROM p_intent" in sql
    assert "WHERE execution_permit=p_scope AND cycle=7" in sql
    assert "prev.decision=p_decision AND prev.cycle IN (6,7)" in sql
    assert "count(*)=2 AND count(DISTINCT prev.cycle)=2" in sql
    assert "count(DISTINCT t.parent)=2" in sql
    assert "t.intent=p_intent AND t.parent<>p_parent" in sql
    tail = "OR p_lane=(ARRAY['name','profile','name','profile'])[next_slot]"
    assert sql.split(tail, 1)[1] == old.split(tail, 1)[1]


@pytest.mark.parametrize(
    ("rewrite", "fragment"),
    [
        (standing_return.enable, "prior.n IN (3,4,5,6,7) AND f.singleton"),
        (
            standing_return.submit,
            "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8))",
        ),
    ],
)
def test_unexpected_predecessor_stops(
    rewrite: Callable[[str], str], fragment: str
) -> None:
    for value in ("", fragment + fragment):
        with pytest.raises(ValueError, match="predecessor is ambiguous"):
            rewrite(value)


def test_missing_measurement_refuses_before_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = Mock(spec=Connection)
    monkeypatch.setattr(standing_return_catalog, "FULL_BYTES", 0)
    with pytest.raises(ValueError, match="Missing reviewed SC182 measurements"):
        standing_return_catalog.verify_upgrade(connection)
    assert not connection.mock_calls
