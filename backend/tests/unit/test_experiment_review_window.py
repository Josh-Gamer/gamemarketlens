"""The single-use acquisition window must survive setup, never a stale reader."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from test_experiment_prefix_decision import _case, _decision

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from tools import experiment_review_window as window
from tools.experiment_reference_claim import Observation
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer

START = datetime(2026, 12, 20, 15, 45, tzinfo=UTC)


def test_transfer_must_be_independently_reviewed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    prior = case[2].prior
    link = Transfer(uuid4(), digest("six receipts"))
    grant = Evidence(pin, pin.key, case[2].suffix.target.trial, link)
    grant.fields()
    for wrong in (
        None,
        Transfer(uuid4(), link.history),
        Transfer(link.previous, digest("other history")),
    ):
        with pytest.raises(PermissionError, match="Unreviewed"):
            Observation(pin, prior.now, prior.until, transfer=wrong).check(
                grant, prior.now
            )
    Observation(pin, prior.now, prior.until, transfer=link).check(grant, prior.now)
    for invalid in (
        Transfer(pin.ticket, link.history),
        Transfer(pin.origin, link.history),
        Transfer(pin.request, link.history),
        Transfer(link.previous, "0" * 64),
    ):
        with pytest.raises(PermissionError):
            invalid.check(pin)


def test_only_reviewed_replacement_changes_registration_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    old = case[2].suffix.target
    assert old.acquisition_seconds == 120 and b"acquisition_seconds" not in old.pack()
    assert case[2].prior.registration.acquisition_seconds == 120
    intent = old.continuation
    assert intent is not None
    fresh = old.model_copy(
        update={"continuation": intent.model_copy(update={"acquisition_seconds": 180})}
    )
    assert fresh.seal != old.seal and fresh.acquisition_seconds == 180
    assert Registration.model_validate_json(fresh.pack()) == fresh
    with pytest.raises(ValueError):
        Registration.model_validate_json(
            fresh.pack().replace(
                b'"acquisition_seconds":180', b'"acquisition_seconds":181'
            )
        )
    bound = pin.model_copy(update={"seal": fresh.seal})
    with pytest.raises(PermissionError):
        Evidence(pin, pin.key, old.trial).check(fresh)
    with pytest.raises(PermissionError):
        Evidence(bound, bound.key, old.trial).check(fresh)
    link = Transfer(uuid4(), digest("independent closure"))
    Evidence(bound, bound.key, old.trial, link).check(fresh)
    assert Registration.model_validate_json(old.pack()) == old


def test_amended_runway_preserves_observer_and_lease_deadlines() -> None:
    assert window.runway(
        0.321, 22, 42, False, acquisition_seconds=180
    ) == pytest.approx((5.815, 37.705, 66.248, 6.815, 70.665))
    for rtt, setup, left in ((0.46, 21, 42), (0.321, 35, 42), (0.321, 22, 31)):
        with pytest.raises(TimeoutError):
            window.runway(rtt, setup, left, False, acquisition_seconds=180)
    end = START + timedelta(seconds=120)
    for age in (45, 104, 105, 121, 180):
        point = window.Pending(START, end, START - timedelta(seconds=age))
        with pytest.raises(TimeoutError):
            point.require(draft=False, deadline=end)
        if age < 105:
            point.require(draft=False, deadline=end, acquisition_seconds=180)
        else:
            with pytest.raises(TimeoutError):
                point.require(draft=False, deadline=end, acquisition_seconds=180)


@pytest.mark.parametrize("draft", [False, True])
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "revoked",
        "stale",
        "late",
        "lost",
        "setup",
        "expired",
        "denied",
        "replaced",
        "delay",
        "rollback",
        "silent",
    ],
)
def test_wait_starts_idle_after_qualification(
    monkeypatch: pytest.MonkeyPatch, draft: bool, fault: str
) -> None:
    # 20s setup + 9s before trigger + 17s to record a proposal + 2s observation.
    # Arrival at the old 48s cutoff previously failed despite a live lease.
    elapsed = 61 if fault == "setup" else 20
    signs: list[datetime] = []
    checks: list[int] = []
    db = Mock(spec=Connection)
    wire = db.connection.driver_connection
    db.invalidated = db.closed = wire.closed = wire.broken = wire.autocommit = False
    db.in_nested_transaction.return_value = False

    def transaction(active: bool) -> None:
        db.in_transaction.return_value = active
        wire.info.transaction_status = (
            TransactionStatus.INTRANS if active else TransactionStatus.IDLE
        )

    transaction(True)

    def rollback() -> None:
        if fault == "rollback":
            advance(24)
        transaction(False)

    db.rollback.side_effect = rollback

    def ready(end: datetime) -> None:
        assert checks == [elapsed]
        assert not db.in_transaction()
        assert wire.info.transaction_status is TransactionStatus.IDLE
        signs.append(end)
        if fault == "replaced":
            db.connection.driver_connection = Mock()

    def resume() -> None:
        assert not db.in_transaction()
        transaction(True)

    def check() -> None:
        if fault == "revoked" and elapsed > 25:
            raise PermissionError

    def verify() -> None:
        assert db.in_transaction()
        checks.append(elapsed)
        if fault == "denied":
            raise PermissionError

    def advance(delay: float) -> None:
        nonlocal elapsed
        elapsed += int(delay)

    def observe() -> window.Pending | None:
        assert signs and checks[-1] == elapsed
        if fault == "lost":
            db.invalidated = True
        if elapsed < 48 or fault == "silent":
            return None
        left = 60 if fault == "stale" else 89
        if draft and fault == "delay":
            left = 74
        if fault == "late":
            advance(20)
        result = window.Pending(
            START + timedelta(seconds=elapsed),
            START + timedelta(seconds=left),
            None if draft else START + timedelta(seconds=29),
        )
        if fault == "delay":
            advance(8 if not draft else 13)
        return result

    monkeypatch.setattr(window, "monotonic", lambda: elapsed)
    monkeypatch.setattr(window, "sleep", advance)

    def run() -> window.Pending:
        return window.wait_ready(
            db,
            draft=draft,
            deadline=START + timedelta(seconds=21 if fault == "expired" else 500),
            authorized_until=START + timedelta(seconds=100),
            current=check,
            resume=resume,
            eligible=verify,
            now=lambda: START + timedelta(seconds=elapsed),
            observe=observe,
            ready=ready,
        )

    if fault == "none":
        assert run().observed == START + timedelta(seconds=48)
        assert db.in_transaction() and len(signs) == 1
        assert signs[0] <= START + timedelta(seconds=68)
    else:
        with pytest.raises((PermissionError, TimeoutError)):
            run()
        assert not db.in_transaction()
        early = {"expired", "setup", "denied", "rollback"}
        assert len(signs) == int(fault not in early)


def test_new_lease_and_source_age_are_separate() -> None:
    deadline = START + timedelta(minutes=3)
    full = START + timedelta(seconds=120)
    assert window.lease_seconds(draft=False) == 120
    assert window.lease_seconds(draft=True) == 60
    for seconds in (60, 61, 120):
        draft = window.Pending(START, START + timedelta(seconds=seconds), None)
        if seconds == 60:
            draft.require(draft=True, deadline=deadline)
        else:
            with pytest.raises(TimeoutError):
                draft.require(draft=True, deadline=deadline)
    for seconds in (60, 61, 119, 120):
        live = START + timedelta(seconds=seconds)
        window.Pending(START, live, START).require(draft=False, deadline=deadline)
    for late in (
        START,
        START + timedelta(seconds=35),
        full + timedelta(microseconds=1),
    ):
        with pytest.raises(TimeoutError):
            window.Pending(START, late, START).require(draft=False, deadline=deadline)
    with pytest.raises(TimeoutError):
        window.Pending(START, full, START - timedelta(seconds=45)).require(
            draft=False, deadline=deadline
        )
    with pytest.raises(TimeoutError):
        window.Pending(START, full, START).require(
            draft=False, deadline=START + timedelta(seconds=35)
        )


def test_runway_retains_source_and_handoff_reserves() -> None:
    poll, sign, lease, readback, source = window.runway(0.321, 22, 42, False)
    assert (poll, sign, lease, readback, source) == pytest.approx(
        (5.815, 37.705, 66.248, 6.815, 10.665)
    )
    assert window.runway(0.321, 22, 42, True)[2] == pytest.approx(6.248)
    # A longer worker lease cannot save an acquisition with a late seal.
    for rtt, setup, remaining, draft in (
        (0.39, 22, 42, False),
        (0.46, 21, 42, False),
        (0.321, 35, 42, False),
        (0.321, 22, 31, False),
        (0.321, 35, 41, True),
        (0.61, 19, 42, True),
        (float("nan"), 22, 42, False),
    ):
        with pytest.raises(TimeoutError):
            window.runway(rtt, setup, remaining, draft)


@pytest.mark.parametrize("age", [-1, 45, 119, 120, 121])
def test_insufficient_time_for_readback_never_extends_source_clock(age: int) -> None:
    finish = START + timedelta(seconds=60)
    point = window.Pending(START, finish, START - timedelta(seconds=age))
    with pytest.raises(TimeoutError):
        point.require(draft=False, deadline=finish)
    with pytest.raises(TimeoutError):
        point.require(draft=True, deadline=finish)
