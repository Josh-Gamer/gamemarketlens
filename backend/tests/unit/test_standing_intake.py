"""The supplement follows the existing decision across installations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import get_args

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.storage.postgresql.standing_history import (
    Entry,
    Interval,
    Lane,
    Unsettled,
)
from game_market_intel.storage.postgresql.standing_observation import UNITS

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def debit(
    cycle: int, ordinal: int, delivered: bool | None, lane: Lane = "profile"
) -> Entry:
    name = lane == "name"
    _, _, _, _, http, size = next(row for row in UNITS if row[0] == lane)
    return Entry(
        cycle=cycle,
        ordinal=ordinal,
        observation=pin([cycle, ordinal]),
        lane=lane,
        repair=False,
        expires=NOW,
        claimed=True,
        registered=True,
        delivered=delivered,
        http=http,
        bytes=size,
        closed_stage=True,
        igdb_reconciled=True,
        search_settled=True if name else None,
        search_failed=False if name else None,
        wikidata_permits=2 if name else None,
    )


def read(cycle: int, amended: bool, *entries: Entry) -> Interval:
    value = Interval(
        cycle=cycle,
        approval=pin(["review", cycle]) if amended else None,
        supplement=pin("existing decision") if amended else None,
        history=entries,
        deadline=NOW + timedelta(minutes=20),
        ends=NOW + timedelta(days=2),
        stopped=False,
        withdrawn=False,
    )
    return Interval.model_validate_json(value.model_dump_json())


def original() -> tuple[Entry, ...]:
    return (
        debit(1, 1, None, "name"),
        debit(1, 2, None),
        debit(1, 3, None, "name"),
        debit(1, 4, None),
    )


def test_supplement_never_restarts_the_allowance() -> None:
    first = read(1, False, *original())
    assert first.reserved == (22, 5836800)
    blob = first.model_dump_json()
    assert all(k not in blob for k in ("supplement", "approval", "delivered"))
    assert first.commitment == pin(first.model_dump(mode="json"))
    with pytest.raises(Unsettled):
        read(2, False, *original()).next_slot("profile", NOW)

    second = read(2, True, *original())
    assert second.next_slot("profile", NOW) == 1
    after = read(2, True, *original(), debit(2, 1, True))
    assert after.next_slot("profile", NOW) == 2
    third = read(3, True, *after.history)
    assert third.next_slot("profile", NOW) == 1
    full = read(3, True, *third.history, debit(3, 1, True))
    assert full.reserved == (30, 6920192)
    with pytest.raises(Unsettled):
        full.next_slot("profile", NOW)
    assert full.next_slot("name", NOW) == 2
    with pytest.raises(ValidationError):
        read(3, True, *full.history, debit(3, 2, True))


def test_history_remembers_the_rules_when_each_charge_was_made() -> None:
    # A later grant cannot legitimize an earlier overdraft.
    with pytest.raises(ValidationError):
        read(3, True, *original(), debit(2, 1, None))
    with pytest.raises(ValidationError):
        read(2, True, *original(), debit(2, 1, None))
    # A later scope without a supplement must still recognize past debits.
    past = read(3, False, *original(), debit(2, 1, True))
    assert past.reserved == (26, 6378496)
    assert past.next_slot("identity", NOW) == 1
    with pytest.raises(Unsettled):
        past.next_slot("profile", NOW)
    with pytest.raises(ValidationError):
        read(1, True)
    with pytest.raises(ValidationError):
        read(1, False, debit(1, 1, True))


def test_missing_receipt_never_authorizes_the_next_observation() -> None:
    view = read(3, True, *original(), debit(2, 1, False))
    assert view.reserved == (26, 6378496)
    for lane in get_args(Lane.__value__):
        with pytest.raises(Unsettled):
            view.next_slot(lane, NOW)
    row = debit(2, 1, True)
    with pytest.raises(ValidationError):
        Entry.model_validate(row.model_dump() | {"repair": True})


def test_complete_ceiling_distinguishes_original_recovery_reserve() -> None:
    normal = reserve = (0, 0)
    for lane in get_args(Lane.__value__):
        _, _, previous, repair, http, size = next(r for r in UNITS if r[0] == lane)
        count = Interval.limit(lane, True)
        assert count == previous + (2 if lane == "profile" else 0)
        normal = (normal[0] + count * http, normal[1] + count * size)
        reserve = (reserve[0] + repair * http, reserve[1] + repair * size)
    combined = (normal[0] + reserve[0], normal[1] + reserve[1])
    assert normal == (105, 47988736)
    assert reserve == (21, 5819392)
    assert combined == (126, 53808128)
