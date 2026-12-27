"""SC172 maintenance inputs and transaction boundaries with synthetic accounts."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from functools import partial
from typing import cast
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy import Connection
from sqlalchemy.sql.elements import TextClause

from game_market_intel.storage.postgresql import (
    evaluation_panel_assessment as assessment,
)
from game_market_intel.storage.postgresql import (
    intake_upgrade,
    panel_renewal_catalog,
    panel_renewal_upgrade,
)

_OWNER = UUID(int=50)
_DECISION = "ab" * 32
_FIRST = date(2026, 7, 31)
_SECOND = date(2026, 8, 1)
_ROWS = tuple(
    assessment.Original(
        UUID(int=i),
        day,
        UUID(int=10 + i),
        f"{i:064x}",
        f"{20 + i:064x}",
    )
    for i, day in enumerate((_FIRST, _FIRST, _SECOND, _SECOND, _SECOND), 1)
)


def _expected() -> list[list[str]]:
    return [
        [
            str(UUID(int=n)),
            "2026-07-31" if n <= 2 else "2026-08-01",
            str(UUID(int=10 + n)),
            f"{n:064x}",
            f"{20 + n:064x}",
        ]
        for n in range(1, 6)
    ]


def test_approval_preserves_every_original_in_two_utc_days() -> None:
    approved = json.loads(assessment._approved(_OWNER, _DECISION, _ROWS))
    assert approved == _expected()
    # A same-day permutation has the right shape but must remain detectable
    # by the independent database comparison in original isolation order.
    swapped = (_ROWS[1], _ROWS[0], *_ROWS[2:])
    assert json.loads(assessment._approved(_OWNER, _DECISION, swapped)) != approved
    other = (*_ROWS[:4], replace(_ROWS[4], operation=UUID(int=77)))
    assert json.loads(assessment._approved(_OWNER, _DECISION, other)) != approved


@pytest.mark.parametrize(
    "rows",
    [
        _ROWS[:4],
        _ROWS + (_ROWS[0],),
        (_ROWS[1], *_ROWS[1:]),
        (_ROWS[2], _ROWS[1], _ROWS[0], *_ROWS[3:]),
        (replace(_ROWS[0], day=_SECOND), *_ROWS[1:]),
        (_ROWS[0], replace(_ROWS[1], day=_SECOND), *_ROWS[2:]),
        (*_ROWS[:2], replace(_ROWS[2], day=_FIRST), *_ROWS[3:]),
        (*_ROWS[:4], replace(_ROWS[4], day=_FIRST)),
        (*_ROWS[:4], replace(_ROWS[4], day=date(2026, 8, 2))),
        (replace(_ROWS[0], day=datetime(2026, 7, 31, tzinfo=UTC)), *_ROWS[1:]),
        tuple(replace(r, day=_FIRST) for r in _ROWS),
        tuple(replace(r, day=_SECOND if r.day == _FIRST else _FIRST) for r in _ROWS),
        (replace(_ROWS[0], operation=UUID(int=0)), *_ROWS[1:]),
        (replace(_ROWS[0], operation=_OWNER), *_ROWS[1:]),
        (replace(_ROWS[0], contact=_ROWS[2].operation), *_ROWS[1:]),
        (replace(_ROWS[0], contact=_ROWS[4].contact), *_ROWS[1:]),
        (replace(_ROWS[0], seal=_ROWS[1].isolation), *_ROWS[1:]),
        (replace(_ROWS[0], isolation=_DECISION), *_ROWS[1:]),
        (replace(_ROWS[0], seal="0" * 64), *_ROWS[1:]),
        (replace(_ROWS[0], isolation="A" * 64), *_ROWS[1:]),
        (replace(_ROWS[0], seal=_ROWS[0].seal + "\n"), *_ROWS[1:]),
        (*_ROWS[:4], cast(assessment.Original, object())),
        cast(tuple[assessment.Original, ...], list(_ROWS)),
    ],
)
def test_invalid_originals_stop_before_any_database_access(
    rows: tuple[assessment.Original, ...],
) -> None:
    c = Mock(spec=Connection)
    with pytest.raises(ValueError):
        assessment.assess(c, _OWNER, _DECISION, rows)
    assert not c.mock_calls


@pytest.mark.parametrize(
    ("owner", "decision"),
    [
        (UUID(int=0), _DECISION),
        (_ROWS[2].contact, _DECISION),
        (_OWNER, "0" * 64),
        (_OWNER, _ROWS[4].isolation),
        (_OWNER, _ROWS[3].seal),
        (_OWNER, _DECISION.upper()),
    ],
)
def test_conflicting_authority_never_reaches_the_transaction(
    owner: UUID, decision: str
) -> None:
    c = Mock(spec=Connection)
    with pytest.raises(ValueError):
        assessment.assess(c, owner, decision, _ROWS)
    assert not c.mock_calls


@pytest.mark.parametrize(
    "fault", ["transaction", "catalog", "locks", "active", "binding", "transfer", None]
)
def test_controlled_transfer_binds_once_and_never_commits_or_retries(
    fault: str | None,
) -> None:
    # The full SQL runs in the independent PG18 mirror. Here verify that
    # assess submits exactly the approved 2+3 payload under every guard.
    c = Mock(spec=Connection)
    c.in_transaction.return_value = fault != "transaction"
    seen: list[str] = []
    refused = PermissionError()

    def hit(stage: str) -> None:
        seen.append(stage)
        if fault == stage:
            raise refused

    def guard(stage: str, conn: Connection) -> None:
        assert conn is c
        hit(stage)

    def bind(statement: TextClause, params: dict[str, str]) -> None:
        assert set(statement.compile().params) == set(params)
        assert params["owner"] == str(_OWNER) and params["decision"] == _DECISION
        assert json.loads(params["approved"]) == _expected()
        hit("binding")

    def submit(sql: str, *, execution_options: dict[str, bool]) -> None:
        assert sql == assessment._TRANSFER
        assert execution_options == {"no_parameters": True}
        hit("transfer")

    c.execute.side_effect = bind
    c.exec_driver_sql.side_effect = submit
    with (
        patch.object(panel_renewal_catalog, "admit_catalog", partial(guard, "catalog")),
        patch.object(intake_upgrade, "lock_controls", partial(guard, "locks")),
        patch.object(panel_renewal_upgrade, "require_closed", partial(guard, "active")),
    ):
        if fault == "transaction":
            with pytest.raises(ValueError):
                assessment.assess(c, _OWNER, _DECISION, _ROWS)
        elif fault:
            with pytest.raises(PermissionError) as failure:
                assessment.assess(c, _OWNER, _DECISION, _ROWS)
            assert failure.value is refused
        else:
            assessment.assess(c, _OWNER, _DECISION, _ROWS)
    sequence = ["transaction", "catalog", "locks", "active", "binding", "transfer"]
    assert seen == sequence[1 : sequence.index(fault) + 1 if fault else None]
    assert c.exec_driver_sql.call_count == int(fault in ("transfer", None))
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
