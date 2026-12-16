"""Synthetic independent evidence, clock and local journal only."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from test_experiment_incident import example

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import provider_expiry_journal as journal
from game_market_intel.services.provider_expiry import (
    Approval,
    Bound,
    Controls,
    Cut,
    Opening,
    Proof,
    Timing,
    evaluate,
    review_at,
    rule_pin,
)
from game_market_intel.services.provider_liability import DiscoveryGap

START = datetime(2026, 1, 1, tzinfo=UTC)
ANOMALY = START + timedelta(seconds=26)
DUE = ANOMALY + timedelta(days=60)
# A synthetic documented limit, not a real supplier lifetime.
LIMIT = timedelta(days=71)
EXPIRY = START + LIMIT + timedelta(seconds=12 + 3 + 5)
SAFE = EXPIRY + timedelta(seconds=4, microseconds=1)


def discovery() -> Opening:
    gap = DiscoveryGap(
        version="discovery-cleanup-unconfirmed-v1",
        trial=digest("trial"),
        parent=digest("failed task"),
        permit=digest("unobserved grant"),
        accounting=digest("book"),
        dispatched=START,
        recovery_recorded=START + timedelta(minutes=2),
        parent_state="failed-closed",
        issuance="unknown",
        cleanup="unconfirmed",
        attribution="possibly-shared",
        maximum_nano=0,
    )
    return Opening.from_discovery(
        gap,
        timing=Timing(
            basis="first-anomaly",
            at=ANOMALY,
            source=digest("first error observation"),
            verification=digest("independent original-clock review"),
        ),
    )


def finding(o: Opening) -> Proof:
    return Proof(
        opening=o.key,
        token="twitch-client-credentials-app",
        basis="lifetime-bound",
        reference=digest("covered permit"),
        verified=o.recorded + timedelta(days=1),
        bound=Bound(
            timing=digest("attested queue and issuance ceiling"),
            rules=digest("applicable rules"),
            applies_from=o.dispatched - timedelta(days=1),
            applies_until=o.dispatched + timedelta(days=1),
            processing=12,
            historical_skew=3,
            maximum_lifetime=int(LIMIT.total_seconds()),
            margin=5,
        ),
    )


def checked(o: Opening, now: datetime, proof: Proof) -> Cut:
    auth = Approval(
        proof=proof.key,
        authority=digest("authority"),
        review=digest("independent review"),
        accountable=digest("owner"),
        reviewer=digest("reviewer"),
        executor=digest("executor"),
        starts=proof.verified,
        until=o.dispatched + timedelta(days=75),
    )
    return Cut(
        original=o.key,
        executor=auth.executor,
        at=now,
        clock=digest("trusted clock"),
        uncertainty=4,
        proof=proof,
        approval=auth,
        current=auth.key,
    )


def test_missing_controls_have_bounded_reassessment(tmp_path: Path) -> None:
    o = discovery()
    assert review_at(o) == DUE and o.application is None
    db = journal.Journal.create(tmp_path / "test.sqlite3")
    missing = Cut(
        original=o.key,
        executor=digest("executor"),
        at=DUE - timedelta(seconds=1),
        clock=digest("clock"),
        uncertainty=0,
    )
    assert not db.due(o, missing.at)
    assert db.reconcile(o, lambda _: missing).result.next_at == DUE
    assert journal.Journal(db.path).due(o, DUE)
    entry = db.reconcile(o, lambda _: missing.model_copy(update={"at": DUE}))
    assert entry.result.status == "missing-proof" and not entry.result.released
    failure = entry.follow_up
    assert failure and failure.reason == "controls" and failure.owner == "operator"
    assert failure.scope == "event" and failure.path == "restore-and-reverify-controls"
    assert failure.at == DUE + timedelta(days=1)
    assert not db.due(o, DUE) and db.due(o, failure.at)
    changed = checked(o, SAFE, finding(o))
    assert db.reconcile(o, lambda _: changed).result.released == 1
    assert len(db.history(o)) == 3


def test_only_strict_upper_bound_after_clock_margin(tmp_path: Path) -> None:
    o = discovery()
    proof = finding(o)
    db = journal.Journal.create(tmp_path / "test.sqlite3")
    for now in (DUE, EXPIRY, EXPIRY + timedelta(seconds=4)):
        cut = checked(o, now, proof)
        held = db.reconcile(o, lambda _: cut)
        assert held.result.latest_expiry == EXPIRY
        assert held.result.status == "not-yet"
        assert held.result.next_at == SAFE
        assert not db.due(o, now)
    assert db.due(o, SAFE)
    released = db.reconcile(o, lambda _: checked(o, SAFE, proof))
    assert released.result.status == "contained" and not db.due(o, SAFE)
    with pytest.raises(ValueError, match="regressed"):
        db.reconcile(o, lambda _: checked(o, DUE, proof))


def test_coverage_and_independence() -> None:
    o = discovery()
    proof = finding(o)
    bound = proof.bound
    assert bound
    for change in (
        {"applies_until": START + timedelta(seconds=15)},
        {"applies_from": START},
        {"rules": bound.timing},
    ):
        bad = proof.model_copy(update={"bound": bound.model_copy(update=change)})
        assert evaluate(o, checked(o, SAFE, bad)).status == "coverage"
    missing = proof.model_copy(update={"bound": None})
    assert evaluate(o, checked(o, SAFE, missing)).status == "missing-bound"
    cut = checked(o, SAFE, proof)
    auth = cut.approval
    assert auth
    for mismatch in (
        {"current": None},
        {"executor": auth.reviewer},
        {"at": auth.until - timedelta(seconds=4)},
        {"conflicts": (digest("contrary rule"),)},
        {"proof": proof.model_copy(update={"opening": digest("wrong event")})},
        {"proof": proof.model_copy(update={"reference": digest("substitute")})},
    ):
        assert not evaluate(o, cut.model_copy(update=mismatch)).released
    same = auth.model_copy(update={"reviewer": auth.executor})
    bad_cut = cut.model_copy(update={"approval": same, "current": same.key})
    assert evaluate(o, bad_cut).status == "unauthorized"
    with pytest.raises(PermissionError):
        evaluate(o.model_copy(update={"permit": digest("another permit")}), cut)


def direct(o: Opening, basis: str) -> Proof:
    return finding(o).model_copy(
        update={
            "basis": basis,
            "bound": None,
            "effective": o.recorded,
            "covers_from": o.dispatched,
            "covers_until": o.recorded + timedelta(seconds=1),
            "finality": digest("independent terminal receipt"),
        }
    )


@pytest.mark.parametrize("basis", ["issuer-no-grant", "independent-no-egress"])
def test_instant_or_recovery_receipt_does_not_prove_finality(basis: str) -> None:
    event, _, book = example()
    for o in (Opening.from_study(event, book.view), discovery()):
        proof = direct(o, basis)
        now = o.recorded + timedelta(days=2)
        for segment in (
            {"covers_from": o.dispatched + timedelta(microseconds=1)},
            {"covers_until": o.recorded},
            {"covers_until": proof.verified + timedelta(seconds=1)},
            {"covers_from": None},
            {"covers_until": None},
        ):
            bad = proof.model_copy(update=segment)
            assert evaluate(o, checked(o, now, bad)).status == "coverage"
        if o.kind == "discovery":
            missing = proof.model_copy(update={"finality": None})
            assert evaluate(o, checked(o, now, missing)).status == "coverage"


@pytest.mark.parametrize(
    "basis",
    [
        "issuer-no-grant",
        "independent-no-egress",
        "issuer-invalid",
        "issuer-revoked",
        "issuer-expired",
    ],
)
def test_independent_events_and_original_ledgers(tmp_path: Path, basis: str) -> None:
    event, _, book = example()
    old = book.view
    study = Opening.from_study(event, old)
    ordinary = discovery()
    db = journal.Journal.create(tmp_path / "test.sqlite3")
    subjects = (ordinary, study)
    for n, o in enumerate(subjects, 1):
        proof = direct(o, basis)
        cut = checked(o, o.recorded + timedelta(days=2), proof)
        assert cut.at < review_at(o)
        item = db.reconcile(o, lambda _: cut)
        released = 0
        for subject in subjects:
            released += sum(r.released_once for r in db.history(subject))
        assert released == n
        assert journal.Journal(db.path).reconcile(o, lambda _: cut) == item
        assert db.history(o) == (item,)
        conflict = cut.model_copy(update={"conflicts": (digest("conflict"),)})
        held = db.reconcile(o, lambda _: conflict)
        assert not held.result.released and held.result.status == "conflict"
    assert old == book.view and len(old.records) == 2
    assert event.closure.unknown == 1 and not event.closure.reusable
    assert old.trace.receipts[-1].status is None and book.writes == 0


def aging(o: Opening, elapsed: timedelta) -> Cut:
    controls = Controls(
        opening=o.key,
        policy=digest("compensating policy"),
        observation=digest(["independently checked", o.key]),
        checked=o.recorded,
        until=o.timing.at + timedelta(days=130),
    )
    rule = Approval(
        proof=rule_pin(o, controls.policy),
        authority=digest("approved 60 and 90 day policy"),
        review=digest("separate policy review"),
        accountable=digest("owner"),
        reviewer=digest("reviewer"),
        executor=digest("executor"),
        starts=o.dispatched - timedelta(days=1),
        until=o.dispatched + timedelta(days=150),
    )
    return Cut(
        original=o.key,
        executor=rule.executor,
        at=o.timing.at + elapsed,
        controls=controls,
        clock=digest("independent clock"),
        uncertainty=4,
        rule=rule,
        rule_current=rule.key,
        restrictions=(digest("new incident"), digest("independent limit")),
    )


def test_separate_policy_clocks_and_restart_without_receipts(tmp_path: Path) -> None:
    db = journal.Journal.create(tmp_path / "policy.sqlite3")
    event, _, book = example()
    study = Opening.from_study(event, book.view)
    ordinary = discovery()
    tick = timedelta(microseconds=1)
    first = timedelta(days=60, seconds=4)
    second = timedelta(days=90, seconds=4)
    for o in (ordinary, study):
        start = aging(o, first - tick)
        assert db.reconcile(o, lambda _: start).result.extra_hold
        assert not db.due(o, start.at)
        assert db.due(o, start.at + tick)
        review = db.reconcile(o, lambda _: aging(o, first))
        assert not review.result.extra_hold and not review.result.released
        assert review.result.internal == "reviewed-60"
        assert not db.due(o, o.timing.at + second - tick)
        assert db.due(o, o.timing.at + second)
        assert not evaluate(o, aging(o, second - tick)).released
    assert study.dispatched != ordinary.dispatched
    for o, delay in ((study, second), (ordinary, second + timedelta(days=3))):
        reopened = journal.Journal(db.path)
        current = aging(o, delay)
        retired = reopened.reconcile(o, lambda _: current)
        assert retired.result.status == "missing-proof"
        assert not retired.result.supplier_resolved
        assert retired.result.internal == "retired-90"
        assert retired.result.released and not retired.result.extra_hold
        assert retired.result.restrictions == current.restrictions
        assert retired.before.internal == "reviewed-60" and retired.reserve_delta == -1
        assert not reopened.due(o, current.at)
        summary = reopened.summary(o, current.at)
        assert summary.origin_at == o.timing.at and summary.review_at == review_at(o)
        assert summary.confidence == "audit-only" and summary.basis == "first-anomaly"
        assert summary.supplier == "unverified" and not summary.reserved
        assert summary.independent_holds == 2 and not summary.extra_hold
        assert summary.checked_at == current.at and not summary.check_due
        serialized = summary.model_dump_json()
        for private in (o.permit, o.event, o.accounting, o.timing.source):
            assert private not in serialized
        assert "capacity" not in serialized
        assert db.reconcile(o, lambda _: current) == retired
        assert sum(row.released_once for row in db.history(o)) == 1
        if o == study:
            assert not db.history(ordinary)[-1].result.released
    assert not book.writes and event.closure.unknown == 1


def test_catch_up_both_boundaries_requires_review_and_live_pin(tmp_path: Path) -> None:
    o = discovery()
    db = journal.Journal.create(tmp_path / "restart.sqlite3")
    later = aging(o, timedelta(days=103))
    assert db.due(o, later.at)
    absent = later.model_copy(update={"rule_current": None})
    assert evaluate(o, absent).extra_hold
    rule = later.rule
    assert rule
    for invalid in (
        {"proof": digest("another event")},
        {"reviewer": rule.executor},
        {"until": later.at + timedelta(seconds=4)},
    ):
        bad = rule.model_copy(update=invalid)
        cut = later.model_copy(update={"rule": bad, "rule_current": bad.key})
        assert evaluate(o, cut).extra_hold
    item = db.reconcile(o, lambda _: later)
    assert item.result.internal == "retired-90"
    moved = o.timing.model_copy(update={"at": o.recorded})
    shifted = o.model_copy(update={"timing": moved})
    with pytest.raises(ValueError, match="Inconsistent"):
        db.history(shifted)
    withdrawn = db.reconcile(o, lambda _: absent)
    assert withdrawn.result.extra_hold and not withdrawn.result.released
    assert withdrawn.before == item.result and withdrawn.reserve_delta == 1
    assert withdrawn.follow_up and withdrawn.follow_up.reason == "authority"
    assert db.history(o) == (item, withdrawn)


def test_original_anomaly_or_verified_issue_not_dispatch() -> None:
    event, _, book = example()
    study = Opening.from_study(event, book.view)
    assert study.timing.at == event.failed > event.issued
    assert discovery().timing.at == ANOMALY > START
    bound = Timing(
        basis="latest-issue",
        at=event.failed + timedelta(minutes=1),
        source=digest("queue and transport bound"),
        verification=digest("confirmed upper bound"),
    )
    known = Opening.from_study(event, book.view, latest=bound)
    assert review_at(known) == bound.at + timedelta(days=60)
    assert known.timing.confidence == "bounded"
    for timestamp in (event.issued, bound.at, event.failed.replace(tzinfo=None)):
        bad = study.timing.model_copy(update={"at": timestamp})
        with pytest.raises(ValueError):
            review_at(study.model_copy(update={"timing": bad}))


def test_same_policy_future_gaps_separate_clocks_and_controls(tmp_path: Path) -> None:
    db = journal.Journal.create(tmp_path / "future.sqlite3")
    gap = discovery()
    newer = gap.model_copy(
        update={
            "kind": "issue-gap",
            "permit": digest("newer"),
            "event": digest("newer event"),
            "application": digest("shared app"),
        }
    )
    independent = newer.model_copy(
        update={"permit": digest("other"), "event": digest("other event")}
    )
    first = aging(newer, timedelta(days=91))
    second = aging(independent, timedelta(days=91))
    assert first.rule == second.rule
    crossed = second.model_copy(update={"controls": first.controls})
    assert evaluate(independent, crossed).blocked_by == "controls"
    serious = digest("operation-bound incident")
    affected = first.model_copy(update={"major": (serious,)})
    held = db.reconcile(newer, lambda _: affected)
    assert held.result.extra_hold and not held.result.released
    assert held.follow_up and held.follow_up.reason == "major-risk"
    assert held.follow_up.scope == "shared-application"
    assert held.follow_up.at == first.at + timedelta(days=1)
    limited = second.model_copy(update={"restrictions": (serious,)})
    clean = db.reconcile(independent, lambda _: limited)
    assert clean.result.released and not clean.result.supplier_resolved
    assert serious in clean.result.restrictions
    assert db.history(newer) == (held,)


def test_no_reassignment_or_credit_on_new_supplier_evidence(tmp_path: Path) -> None:
    o = discovery()
    db = journal.Journal.create(tmp_path / "audit.sqlite3")
    cut = aging(o, timedelta(days=91))
    ended = db.reconcile(o, lambda _: cut)
    assert ended.reserve_delta == -1 and ended.released_once
    later = checked(o, cut.at + timedelta(seconds=12), direct(o, "issuer-expired"))
    assert later.approval
    renewed = later.approval.model_copy(update={"until": later.at + timedelta(days=1)})
    signed = later.model_copy(update={"approval": renewed, "current": renewed.key})
    fact = db.reconcile(o, lambda _: signed)
    assert fact.result.supplier_resolved and not fact.released_once
    assert fact.reserve_delta == 0 and fact.before == ended.result
    assert sum(row.reserve_delta for row in db.history(o)) == -1


@pytest.mark.parametrize("reason", ["expired", "conflict", "withdrawn"])
def test_independent_readback_can_reblock(tmp_path: Path, reason: str) -> None:
    db = journal.Journal.create(tmp_path / "verification.sqlite3")
    o = discovery()
    cut = checked(o, SAFE, finding(o))
    auth = cut.approval
    assert auth
    if reason == "expired":
        changed = cut.model_copy(update={"at": auth.until - timedelta(seconds=4)})
    elif reason == "conflict":
        changed = cut.model_copy(update={"conflicts": (digest("conflict"),)})
    else:
        changed = cut.model_copy(update={"current": None})
    observations = iter((cut, changed))
    result = db.reconcile(o, lambda _: next(observations))
    assert not result.result.released and result.result.extra_hold
    (hold,) = db.history(o)
    assert hold == result and hold.proposal == cut and hold.cut == changed
    assert hold.reserve_delta == 0 and not hold.released_once
    stale = cut.model_copy(update={"at": changed.at})
    assert not db.reconcile(o, lambda _: stale).result.released
    assert sum(item.released_once for item in db.history(o)) == 0


@pytest.mark.parametrize("early", [False, True])
def test_interrupted_confirmation_preserves_due_hold(
    tmp_path: Path, early: bool
) -> None:
    db = journal.Journal.create(tmp_path / "interrupted.sqlite3")
    o = discovery()
    cut = checked(o, SAFE, finding(o)) if early else aging(o, timedelta(days=91))
    readings = iter((cut,))

    def unavailable(_: Opening) -> Cut:
        value = next(readings, None)
        if value is None:
            raise TimeoutError
        return value

    with pytest.raises(TimeoutError):
        db.reconcile(o, unavailable)
    reopened = journal.Journal(db.path)
    pending = reopened.summary(o, cut.at)
    assert not reopened.history(o) and pending.extra_hold and pending.reserved == 1
    assert pending.check_due
    confirmed = reopened.reconcile(o, lambda _: cut)
    assert confirmed.released_once and confirmed.reserve_delta == -1
    assert reopened.reconcile(o, lambda _: cut) == confirmed
    assert reopened.history(o) == (confirmed,)


def test_subsequent_incidents_need_the_same_direct_coverage() -> None:
    for kind in ("issue-gap", "cleanup-gap"):
        o = discovery().model_copy(update={"kind": kind, "application": digest("app")})
        valid = direct(o, "issuer-invalid")
        assert evaluate(o, checked(o, SAFE, valid)).supplier_resolved
        bad = valid.model_copy(
            update={"effective": o.dispatched}
            if kind == "issue-gap"
            else {"finality": None}
        )
        assert evaluate(o, checked(o, SAFE, bad)).status == "coverage"


@pytest.mark.parametrize("days", [60, 90])
def test_boundary_between_reads_preserves_rule(tmp_path: Path, days: int) -> None:
    o = discovery()
    db = journal.Journal.create(tmp_path / "boundary.sqlite3")
    limit = timedelta(days=days, seconds=4)
    after = aging(o, limit)
    before = aging(o, limit - timedelta(microseconds=1))
    ticks = iter((before, after))
    held = db.reconcile(o, lambda _: next(ticks))
    assert held.review_after is None and not held.result.released
    assert held.result.extra_hold == (days == 60)
    assert db.due(o, after.at)
    actual = journal.Journal(db.path).reconcile(o, lambda _: after)
    assert actual.cut.rule == before.rule and not actual.result.extra_hold
    assert actual.result.released == int(days == 90)


def test_independent_mandate_expires_during_internal_review(tmp_path: Path) -> None:
    o = discovery()
    db = journal.Journal.create(tmp_path / "mandates.sqlite3")
    at = o.dispatched + timedelta(days=75, seconds=-4)
    rule = aging(o, at - o.timing.at)
    after = checked(o, at, finding(o)).model_copy(
        update={
            "rule": rule.rule,
            "rule_current": rule.rule_current,
            "controls": rule.controls,
        }
    )
    before = after.model_copy(update={"at": at - timedelta(microseconds=1)})
    assert evaluate(o, before).supplier_resolved
    assert evaluate(o, after).internal == "reviewed-60"
    ticks = iter((before, after))
    held = db.reconcile(o, lambda _: next(ticks))
    assert not held.result.supplier_resolved and not held.released_once
    assert held.reserve_delta == 0 and db.due(o, at)
    stable = db.reconcile(o, lambda _: after)
    assert stable.result.internal == "reviewed-60" and not stable.result.released
    assert not stable.result.supplier_resolved


def test_concurrent_reopening_and_tamper(tmp_path: Path) -> None:
    o = discovery()
    db = journal.Journal.create(tmp_path / "test.sqlite3")
    cut = checked(o, SAFE, finding(o))

    def tick(_: int) -> str:
        return journal.Journal(db.path).reconcile(o, lambda _: cut).key

    with ThreadPoolExecutor(max_workers=4) as workers:
        assert len(set(workers.map(tick, range(8)))) == 1
    assert len(db.history(o)) == 1
    with pytest.raises(FileExistsError):
        journal.Journal.create(db.path)
    with closing(sqlite3.connect(db.path, isolation_level=None)) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit")
        conn.execute("DROP TRIGGER immutable")
        conn.execute("UPDATE audit SET released=0")
    with pytest.raises(ValueError, match="Inconsistent"):
        db.history(o)


@pytest.mark.parametrize("saved", [True, False])
def test_lost_commit_ack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool
) -> None:
    o = discovery()
    db = journal.Journal.create(tmp_path / "test.sqlite3")
    attempts: list[int] = []

    def lost(conn: sqlite3.Connection) -> None:
        attempts.append(1)
        if saved:
            conn.commit()
        raise TimeoutError

    monkeypatch.setattr(journal, "_commit", lost)
    cut = checked(o, SAFE, finding(o))
    if saved:
        assert db.reconcile(o, lambda _: cut).result.released == 1
    else:
        with pytest.raises(ValueError, match="Unconfirmed"):
            db.reconcile(o, lambda _: cut)
    assert attempts == [1] and len(db.history(o)) == int(saved)
