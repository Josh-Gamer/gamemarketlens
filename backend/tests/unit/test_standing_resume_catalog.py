"""SC180. Compare the generated SQL to the installed SC179 guards."""

from collections.abc import Callable
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    standing_continuation,
    standing_final,
    standing_followon,
    standing_intake,
    standing_resume,
    standing_resume_catalog,
    standing_resume_upgrade,
    standing_successor,
    standing_successor_catalog,
)


def test_resume_is_only_for_the_followon_and_the_next_slot() -> None:
    sql = standing_resume.storage()
    assert "cycle IN (4,5,6,7) AND followon IS NOT NULL" in sql
    assert (
        sql.replace("(4,5,6,7)", "(4,5,6)").replace("(2,3,4,5,6,7)", "(2,3,4,5,6)")
        == standing_successor.storage()
    )
    assert standing_resume_catalog.REVISION == "r6sr0211"
    assert standing_resume_catalog.CONTRACT == "gml-security-v180-standing-resume"
    assert standing_resume_catalog.COUNTS == standing_successor_catalog.COUNTS
    assert (
        standing_resume_upgrade._marker(standing_successor_catalog.CONTRACT)
        == standing_resume_catalog.CONTRACT
    )


def test_admission_preserves_history_and_only_exempts_one_unobserved_task() -> None:
    old = standing_successor.enable(
        standing_continuation.enable(standing_final.enable(standing_followon.enable()))
    )
    sql = standing_resume.enable(old)
    assert "prior.n IN (3,4,5,6) AND f.singleton" in sql
    assert "prior.n=prior.last_cycle" in sql
    assert "prior.closed AND (CASE WHEN prior.n=6 THEN" in sql
    assert "a.deadline-a.starts<=interval '100 minutes'" in sql
    assert "prior.reserved+(a.deadline-a.starts)<=interval '700 minutes'" in sql
    assert "ELSE prior.reserved+(a.deadline-a.starts)<=interval '10 hours'" in sql
    assert "a.deadline<=a.starts+interval '3 hours'" in sql
    assert "count(*)=prior.n-1" in sql
    assert "v.cycle BETWEEN 2 AND prior.n" in sql
    assert "v.cycle=prior.n OR z.recorded<=" in sql
    assert "AND (v.cycle<>6 OR (" in sql
    assert "count(*)=1 AND bool_and(" in sql
    assert "t.ordinal=1 AND t.lane='name' AND t.supersedes IS NULL" in sql
    assert "t.submitted BETWEEN k.recorded AND z.recorded" in sql
    assert "t.deadline<=least(s.deadline,a.starts)" in sql
    assert "WHERE execution_permit=v.execution_permit AND v.cycle<>6" in sql
    tail = "UNION ALL SELECT FROM gmi.provider_observations"
    end = "AND prior.n=prior.last_cycle"
    assert sql.split(tail, 1)[1].split(end)[0] == old.split(tail, 1)[1].split(end)[0]
    assert sql.count("WHERE execution_permit=v.execution_permit") == 6


def test_seventh_intake_requires_the_same_first_intent_but_a_new_operation() -> None:
    old = standing_successor.submit(
        standing_continuation.submit(standing_final.submit(standing_intake.service()))
    )
    sql = standing_resume.submit(old)
    assert "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7)" in sql
    assert "AND (next_slot<>1 OR NOT EXISTS (" in sql
    assert "WHERE execution_permit=p_scope AND cycle=7" in sql
    assert "prev.decision=p_decision AND prev.cycle=6" in sql
    assert "t.intent=p_intent" in sql and "t.parent<>p_parent" in sql
    tail = "OR p_lane=(ARRAY['name','profile','name','profile'])[next_slot]"
    assert sql.split(tail, 1)[1] == old.split(tail, 1)[1]


@pytest.mark.parametrize(
    ("rewrite", "fragment"),
    [
        (standing_resume.enable, "prior.n IN (3,4,5) AND f.singleton"),
        (
            standing_resume.submit,
            "WHERE execution_permit=p_scope AND cycle IN (4,5,6))",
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
    monkeypatch.setattr(standing_resume_catalog, "FULL_BYTES", 0)
    with pytest.raises(ValueError, match="Missing reviewed SC180 measurements"):
        standing_resume_catalog.verify_upgrade(connection)
    assert not connection.mock_calls
