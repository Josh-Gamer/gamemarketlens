"""Exact private term projection. No account or supplier access."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.services.experiment_permissions import Terms
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore

if TYPE_CHECKING:
    from test_experiment_bridge import packet
    from test_experiment_custody import terms
else:
    from tests.unit.test_experiment_bridge import packet
    from tests.unit.test_experiment_custody import terms


def test_fetch_only_from_the_bound_actor_and_trial() -> None:
    session = Mock(spec=Session)
    revalidate = Mock()
    who = uuid4()
    trial = uuid4()
    access = EvaluationStore(session, who, revalidate)
    with pytest.raises(ValueError):
        access.terms(UUID(int=0))
    session.execute.assert_not_called()
    for row in (
        (None, None),
        (b"", b"x"),
        (b"x", None),
        (bytes(65537), b"x"),
        (b"x", bytes(32769)),
    ):
        session.execute.return_value.one.return_value = row
        with pytest.raises(PermissionError):
            access.terms(trial)
    session.execute.return_value.one.return_value = (b"a", b"b")
    assert access.terms(trial) == (b"a", b"b")
    assert session.execute.call_count == 6 and revalidate.call_count == 7
    for call in session.execute.call_args_list:
        sql, params = call.args
        assert str(sql) == (
            "SELECT gmi.read_uniform_research_policy(:owner),"
            "gmi.study_terms(:owner,:trial)"
        )
        assert params == {"owner": who, "trial": trial}


def test_narrow_consistent_projection_and_opaque_rejection() -> None:
    source = terms(packet().order)
    uniform = source.policy.model_dump_json().encode()
    private = [u.model_dump(mode="json") for u in source.private]
    allowances = [a.model_dump(mode="json") for a in source.allowances]

    def packed(**changes: object) -> bytes:
        data = dict(private=private, allowances=allowances, retention=source.retention)
        return json.dumps(data | changes).encode()

    assert Terms.read(uniform, packed()) == source
    for bad in (
        packed(private=private[:-1]),
        packed(private=private[::-1]),
        packed(allowances=allowances[:-1]),
        packed(allowances=allowances[::-1]),
        packed(retention="expired"),
        packed(unexpected="sensitive-sentinel"),
        b"{}",
        bytes(32769),
    ):
        with pytest.raises(
            ValueError, match="^Invalid protected research terms[.]$"
        ) as raised:
            Terms.read(uniform, bad)
        assert raised.value.__context__ is None
    with pytest.raises(ValueError, match="^Invalid protected research terms[.]$"):
        Terms.read(b"sensitive-sentinel", packed())
