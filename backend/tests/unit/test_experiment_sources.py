"""Synthetic per-request accounting, without network clients or actual games."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    source_limits,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Call,
    Trace,
    schedule,
)

if TYPE_CHECKING:
    from test_experiment_batch import NOW, pair
    from test_experiment_fresh import records
    from test_experiment_stream import independent
else:
    from tests.unit.test_experiment_batch import NOW, pair
    from tests.unit.test_experiment_fresh import records
    from tests.unit.test_experiment_stream import independent

END = NOW + timedelta(minutes=10)


def observed(calls: tuple[Call, ...]) -> Trace:
    rows = tuple(
        Attempt(
            call=c,
            permit=uuid4(),
            scope=digest([c.provider, c.group]),
            issued=NOW + timedelta(seconds=i),
            observed=NOW + timedelta(seconds=i, milliseconds=100),
            status=200,
            received=c.maximum,
            complete=True,
            cost_nano=0,
        )
        for i, c in enumerate(calls)
    )
    return Trace(
        version="paired-source-receipts-v1",
        owner=uuid4(),
        study=uuid4(),
        sample=uuid4(),
        approval=digest("synthetic"),
        receipts=rows,
    )


def check(
    trace: Trace, calls: tuple[Call, ...], *, seen: frozenset[UUID] = frozenset()
) -> None:
    trace.compare(
        calls,
        expected=trace.key,
        bindings=tuple(digest([c.provider, c.group]) for c in calls),
        seen=set(seen),
        start=NOW,
        end=END,
    )


@pytest.mark.parametrize("size", range(6))
def test_one_token_lifecycle_per_read_and_per_sample(size: int) -> None:
    calls = schedule(size)
    assert len(calls) == 21 + 4 * size
    auth = ("token", "validate", "revoke")
    assert sum(c.stage not in auth for c in calls) == 12 + size
    assert all(sum(c.stage == s for c in calls) == size + 3 for s in auth)
    assert Counter(c.provider for c in calls) == {
        "steam": 5,
        "itad": 4,
        "igdb": 4 * (size + 3),
    }
    if size == 5:
        assert 2 * len(calls) == 82
        assert 2 * sum(c.stage in auth for c in calls) == 48
        assert 2 * sum(c.stage not in auth for c in calls) == 34
    for provider, limits in source_limits().items():
        assert sum(c.maximum for c in calls if c.provider == provider) <= sum(limits)
    for _ in range(2):
        trace = observed(calls)
        reloaded = Trace.model_validate_json(trace.model_dump_json())
        assert reloaded.key == trace.key
        check(reloaded, calls)
        check(
            reloaded.model_copy(update={"receipts": tuple(reversed(trace.receipts))}),
            calls,
        )
    for bad_size in (-1, True, 6):
        with pytest.raises(ValueError):
            schedule(bad_size)


def test_each_missing_or_unknown_revocation_is_preserved() -> None:
    calls = schedule(5)
    trace = observed(calls)
    original = trace.key
    for i, entry in enumerate(trace.receipts):
        if entry.call.stage != "revoke":
            continue
        before = trace.receipts[:i]
        after = trace.receipts[i + 1 :]
        with pytest.raises(ValueError, match="missing"):
            check(trace.model_copy(update={"receipts": before + after}), calls)
        pending = entry.model_copy(
            update={
                "observed": None,
                "status": None,
                "received": None,
                "complete": False,
                "cost_nano": None,
            }
        )
        partial = trace.model_copy(update={"receipts": (*before, pending, *after)})
        with pytest.raises(ValueError, match="occupied"):
            check(partial, calls)
        assert (
            partial.receipts[i].observed is None
            and partial.receipts[i].cost_nano is None
        )
    assert trace.key == original


def test_receipts_are_not_transferable_and_cannot_exceed_a_single_cap() -> None:
    calls = schedule(5)
    trace = observed(calls)
    row = trace.receipts[6]
    assert row.call.stage == "games" and row.call.maximum == 262144
    for change in (
        {"received": 262145},
        {"status": 403},
        {"complete": False},
        {"cost_nano": None},
        {"cost_nano": 1},
        {"cost_nano": False},
        {"received": True},
        {"complete": 1},
        {"issued": NOW},
        {"observed": END + timedelta(seconds=1)},
        {"permit": trace.receipts[3].permit},
        {"scope": digest("other")},
        {"call": trace.receipts[2].call},
    ):
        modified = row.model_copy(update=change)
        with pytest.raises(ValueError):
            check(
                trace.model_copy(
                    update={
                        "receipts": (*trace.receipts[:6], modified, *trace.receipts[7:])
                    }
                ),
                calls,
            )
    with pytest.raises(ValueError, match="repeated"):
        check(trace, calls, seen=frozenset({row.permit}))
    with pytest.raises(ValueError, match="Different"):
        trace.compare(
            calls,
            expected=digest("other"),
            bindings=tuple(r.scope for r in trace.receipts),
            seen=set(),
            start=NOW,
            end=END,
        )


def test_one_late_cleanup_does_not_count_as_an_in_window_success() -> None:
    calls = schedule(0)[:4]
    trace = observed(calls)
    expired = NOW + timedelta(seconds=24)
    last = trace.receipts[-1].model_copy(
        update={"issued": expired, "observed": expired}
    )
    late = trace.model_copy(update={"receipts": (*trace.receipts[:-1], last)})
    with pytest.raises(ValueError, match="expired"):
        check(late, calls)
    assert last.confirmed


def test_trace_binds_owner_approval_study_and_sample() -> None:
    batch = pair()
    data, _ = records(independent())
    data = data.model_copy(
        update={
            "owner": batch.owner,
            "study": batch.rules.study,
            "sample": batch.selections[0].sample,
        }
    )
    trace = observed(schedule(0)[:16]).model_copy(
        update={
            "owner": data.owner,
            "study": data.study,
            "sample": data.sample,
            "approval": batch.approval,
        }
    )
    trace.verify_target(batch, data)
    for change in (
        {"owner": uuid4()},
        {"study": uuid4()},
        {"approval": digest("altered")},
        {"sample": batch.selections[1].sample},
    ):
        with pytest.raises(ValueError, match="Unrelated"):
            trace.model_copy(update=change).verify_target(batch, data)
