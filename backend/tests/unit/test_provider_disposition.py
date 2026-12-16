"""Offline mandates, independent observations and real SQLite reopens."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event

import pytest
from test_experiment_incident import example
from test_provider_expiry import ANOMALY, discovery

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.provider_disposition import (
    Directive,
    Mandate,
    Observation,
    Scheduler,
    Withdrawal,
)
from game_market_intel.services.provider_expiry import (
    Controls,
    Cut,
    Opening,
    rule_pin,
)
from game_market_intel.services.provider_expiry_journal import Entry, Journal

_POLICY = digest("approved compensating controls")
_WORKER = digest("disposition service identity")
_DAY = timedelta(days=1)


@dataclass
class Custodian:
    at: datetime = ANOMALY + _DAY
    signed: dict[str, Directive] = field(default_factory=dict)
    reads: int = 0
    technical_until: datetime | None = None
    interrupt: int | None = None
    issue: str = ""

    def now(self) -> datetime:
        return self.at

    def certified(self, receipt: str) -> Directive:
        if receipt not in self.signed:
            raise PermissionError
        return self.signed[receipt]

    def independent(self, receipt: str, original: Opening) -> Observation:
        self.reads += 1
        if self.reads == self.interrupt:
            raise TimeoutError("never log the underlying exception")
        if receipt not in self.signed or self.issue == "authority":
            raise PermissionError
        current = self.at
        controls = Controls(
            opening=original.key,
            policy=digest("different policy") if self.issue == "controls" else _POLICY,
            observation=digest(["controls", original.key]),
            checked=current - timedelta(seconds=10),
            until=current + 45 * _DAY,
        )
        cut = Cut(
            original=original.key,
            executor=_WORKER,
            at=current + _DAY if self.issue == "clock" else current,
            clock=digest("test clock"),
            uncertainty=4,
            controls=controls,
            major=(digest("saturation"),) if self.issue == "major" else (),
        )
        return Observation(
            latest_directive=next(reversed(self.signed)),
            mandate=digest("substitution") if self.issue == "swap" else receipt,
            technical_until=self.technical_until or current + timedelta(minutes=1),
            cut=cut,
        )

    def record(
        self, scheduler: Scheduler, subject: Opening | Mandate | Withdrawal
    ) -> str:
        command = Directive(
            previous=next(reversed(self.signed), None),
            at=self.at,
            evidence=digest(["signed statement", len(self.signed)]),
            subject=subject,
        )
        self.signed[command.key] = command
        scheduler.publish(command.key)
        return command.key


def rule(o: Opening) -> Mandate:
    return Mandate(
        purpose="internal-60-90",
        scope=rule_pin(o, _POLICY),
        policy=_POLICY,
        accountable=digest("risk owner"),
        reviewer=digest("independent reviewer"),
        executor=_WORKER,
        review=digest("verified review"),
    )


def setup_case(path: Path, c: Custodian, original: Opening) -> tuple[Scheduler, str]:
    scheduler = Scheduler.install(Journal.create(path / "disposition.sqlite3"), c)
    c.record(scheduler, original)
    return scheduler, c.record(scheduler, rule(original))


@pytest.mark.parametrize("study", [True, False])
def test_authority_survives_short_window_and_service_changes(
    tmp_path: Path, study: bool
) -> None:
    event, _, book = example()
    o = Opening.from_study(event, book.view) if study else discovery()
    origin = o.timing.at
    c = Custodian(at=origin + _DAY)
    s, key = setup_case(tmp_path, c, o)
    path = s.journal.path
    # The application authorization, login and original experiment have gone
    # away. Only the risk custodian and durable journal survive each restart.
    c.at = origin + 7 * _DAY
    assert s.tick()[0].audit.extra_hold and c.reads == 0
    c.at = origin + 60 * _DAY
    assert s.tick()[0].audit.extra_hold
    c.at += timedelta(seconds=4)
    review = Scheduler(Journal(path), c).tick()[0]
    assert not review.audit.extra_hold and review.audit.reserved == 1
    # A fresh host with a fresh technical session does not resubmit a grant.
    new_host = Custodian(
        at=origin + 90 * _DAY + timedelta(seconds=4), signed=dict(c.signed)
    )
    restarted = Scheduler(Journal(path), new_host)
    ended = restarted.tick()[0]
    assert ended.disposition == "finished" and ended.next_at is None
    assert not ended.audit.reserved and ended.audit.supplier == "unverified"
    assert ended.audit.origin_at == origin and not book.writes
    assert new_host.reads == 2 and new_host.signed == c.signed
    for entry in restarted.journal.history(o):
        assert entry.cut.rule and entry.cut.rule.authority == key
    assert restarted.tick() == (ended,) and new_host.reads == 2
    serialized = ended.model_dump_json()
    for private in (o.permit, o.accounting, o.event, _WORKER, key, _POLICY):
        assert private not in serialized


def test_signed_scope_survives_downtime_without_cross_binding(tmp_path: Path) -> None:
    c = Custodian()
    first = discovery().model_copy(
        update={"kind": "issue-gap", "application": digest("app")}
    )
    s, _ = setup_case(tmp_path, c, first)
    c.at += 2 * _DAY
    for n, app in enumerate(("app", "another")):
        new = first.model_copy(
            update={
                "application": digest(app),
                "permit": digest(["later permit", n]),
                "event": digest(["later incident", n]),
                "timing": first.timing.model_copy(update={"at": ANOMALY + _DAY}),
                "dispatched": first.dispatched + _DAY,
                "recorded": first.recorded + _DAY,
            }
        )
        c.record(s, new)
    c.at = ANOMALY + 92 * _DAY
    recovered = Scheduler(Journal(s.journal.path), c)
    one, two, unrelated = recovered.tick()
    assert one.disposition == two.disposition == "finished"
    assert two.audit.origin_at - one.audit.origin_at == _DAY
    assert unrelated.disposition == "absent" and unrelated.audit.reserved
    assert c.reads == 4
    assert recovered.dashboard() == (one, two, unrelated) and c.reads == 4


@pytest.mark.parametrize(
    "issue, reason",
    [
        ("reader", "reader"),
        ("authority", "authority"),
        ("controls", "controls"),
        ("technical", "technical"),
        ("clock", "clock"),
        ("swap", "authority"),
    ],
)
def test_verification_interruptions_and_recovery(
    tmp_path: Path, issue: str, reason: str
) -> None:
    o = discovery()
    c = Custodian()
    s, grant = setup_case(tmp_path, c, o)
    c.at += 90 * _DAY
    c.issue = issue
    if issue == "technical":
        c.technical_until = c.at
    if issue == "reader":
        c.interrupt = 2
    blocked = s.tick()[0]
    assert blocked.interruption and blocked.interruption.reason == reason
    assert blocked.next_at == c.at + timedelta(minutes=5)
    assert not s.journal.history(o) and blocked.audit.reserved
    assert "never log" not in blocked.model_dump_json()
    resumed = Scheduler(Journal(s.journal.path), c)
    assert resumed.tick() == (blocked,)
    c.at = blocked.interruption.at
    c.issue = ""
    c.technical_until = c.at + timedelta(minutes=1)
    closed = resumed.tick()[0]
    assert closed.interruption is None and not closed.audit.reserved
    (success,) = resumed.journal.history(o)
    assert success.cut.rule and success.cut.rule.authority == grant


@pytest.mark.parametrize("global_stop", [False, True])
def test_withdrawal_survives_restart_and_replayed_approval(
    tmp_path: Path, global_stop: bool
) -> None:
    c = Custodian()
    o = discovery()
    s, first = setup_case(tmp_path, c, o)
    second = o.model_copy(
        update={
            "event": digest("second"),
            "permit": digest("second permit"),
            "kind": "cleanup-gap",
            "application": digest("app"),
        }
    )
    c.record(s, second)
    c.record(s, rule(second))
    c.at = ANOMALY + 61 * _DAY
    first_panel, other = s.tick()
    assert first_panel.audit.reserved and not first_panel.audit.extra_hold
    assert other.disposition == "active" and c.reads == 4
    c.record(
        s,
        Withdrawal(
            purpose="withdraw-disposition",
            target="all-dispositions" if global_stop else first,
        ),
    )
    c.at += 40 * _DAY
    resumed = Scheduler(Journal(s.journal.path), c)
    resumed.publish(first)
    old, separate = resumed.tick()
    assert old.disposition == "withdrawn" and old.audit.reserved
    assert old.next_at is None and len(resumed.journal.history(o)) == 1
    assert resumed.tick(frozenset((o.key,)))[0] == old
    assert separate.disposition == ("withdrawn" if global_stop else "finished")
    assert c.reads == (4 if global_stop else 6)


def test_withdrawal_after_scan_before_reconcile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = Custodian()
    o = discovery()
    s, approval = setup_case(tmp_path, c, o)
    c.at += 90 * _DAY
    scanned, proceed = Event(), Event()
    original = Journal.reconcile

    def pause(
        self: Journal, opening: Opening, independent: Callable[[Opening], Cut]
    ) -> Entry:
        scanned.set()
        assert proceed.wait(5)
        return original(self, opening, independent)

    monkeypatch.setattr(Journal, "reconcile", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(s.tick)
        try:
            assert scanned.wait(5)
            c.record(s, Withdrawal(purpose="withdraw-disposition", target=approval))
        finally:
            proceed.set()
        assert pending.result(timeout=5)[0].disposition == "withdrawn"
    assert c.reads == 0 and not s.journal.history(o)


def test_serialized_catchup_and_new_material_risk(tmp_path: Path) -> None:
    c = Custodian()
    o = discovery()
    s, _ = setup_case(tmp_path, c, o)
    c.at += 90 * _DAY
    c.issue = "major"
    held = s.tick()[0]
    assert held.audit.follow_up and held.audit.follow_up.reason == "major-risk"
    assert held.audit.reserved and held.audit.independent_holds == 1
    c.at += _DAY
    c.issue = ""
    # A superseded review cannot by itself clear a recorded hazard.
    assert s.tick()[0].audit.reserved
    c.at += _DAY
    updated = rule(o).model_copy(update={"review": digest("new safety review")})
    c.record(s, updated)
    c.at += timedelta(seconds=4)

    def tick(_: int) -> str:
        return Scheduler(Journal(s.journal.path), c).tick()[0].disposition

    reads = c.reads
    with ThreadPoolExecutor(max_workers=3) as pool:
        assert set(pool.map(tick, range(3))) == {"finished"}
    assert c.reads == reads + 2
    assert sum(row.released_once for row in s.journal.history(o)) == 1


def test_reject_unsigned_self_review_rebinding_and_tampering(tmp_path: Path) -> None:
    c = Custodian()
    o = discovery()
    s = Scheduler.install(Journal.create(tmp_path / "commands.sqlite3"), c)
    with pytest.raises(PermissionError):
        s.publish(digest("no evidence"))
    registered = c.record(s, o)
    confused = o.model_copy(update={"accounting": digest("swapped")})
    with pytest.raises(ValueError, match="already bound"):
        c.record(s, confused)
    del c.signed[next(reversed(c.signed))]
    self_review = rule(o).model_copy(update={"reviewer": _WORKER})
    with pytest.raises(PermissionError, match="Independent review"):
        c.record(s, self_review)
    with closing(sqlite3.connect(s.journal.path, isolation_level=None)) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM dispositions")
        db.execute("DROP TRIGGER freeze_disposition")
        db.execute(
            "UPDATE dispositions SET receipt=? WHERE receipt=?",
            (digest("edited"), registered),
        )
    with pytest.raises(ValueError, match="fingerprint"):
        s.dashboard()


def test_change_signal_rechecks_controls_before_next_boundary(tmp_path: Path) -> None:
    c = Custodian()
    o = discovery()
    s, _ = setup_case(tmp_path, c, o)
    c.at += 60 * _DAY
    assert not s.tick()[0].audit.extra_hold
    c.at += _DAY
    c.issue = "major"
    held = s.tick(frozenset((o.key,)))[0]
    assert held.audit.extra_hold and held.audit.reserved
    assert held.audit.follow_up and held.audit.follow_up.reason == "major-risk"
    assert held.audit.origin_at == o.timing.at


@dataclass
class Ticking(Custodian):
    mode: str = "moving"

    def independent(self, receipt: str, original: Opening) -> Observation:
        result = super().independent(receipt, original)
        controls = result.cut.controls
        assert controls is not None
        if self.mode == "moving":
            self.at += timedelta(milliseconds=1)
        if self.mode == "absent":
            return result.model_copy(
                update={"cut": result.cut.model_copy(update={"controls": None})}
            )
        if self.mode == "crossing":
            controls = controls.model_copy(
                update={"until": self.at + timedelta(seconds=5)}
            )
            if self.reads == 2:
                self.at += timedelta(seconds=1)
        if self.mode == "stable":
            controls = controls.model_copy(
                update={
                    "checked": ANOMALY + 30 * _DAY,
                    "until": ANOMALY + 130 * _DAY,
                }
            )
        return result.model_copy(
            update={"cut": result.cut.model_copy(update={"controls": controls})}
        )


def test_forward_clock_does_not_create_a_new_approval(tmp_path: Path) -> None:
    c = Ticking()
    o = discovery()
    s, grant = setup_case(tmp_path, c, o)
    c.at += 60 * _DAY
    assert not s.tick()[0].audit.extra_hold
    c.at += 30 * _DAY
    assert not s.tick()[0].audit.reserved
    one, two = s.journal.history(o)
    assert one.cut.at > one.proposal.at and two.cut.at > two.proposal.at
    assert two.cut.rule and two.cut.rule.authority == grant
    assert one.review_after is two.review_after is None


def test_expiry_before_second_read_completes_stops_release(tmp_path: Path) -> None:
    c = Ticking(mode="crossing")
    o = discovery()
    s, grant = setup_case(tmp_path, c, o)
    c.at += 90 * _DAY
    stopped = s.tick()[0]
    assert stopped.audit.reserved and not s.journal.history(o)
    assert stopped.interruption and stopped.interruption.reason == "controls"
    c.mode = "moving"
    c.at = stopped.interruption.at
    assert not Scheduler(Journal(s.journal.path), c).tick()[0].audit.reserved
    rule_ = s.journal.history(o)[0].cut.rule
    assert rule_ and rule_.authority == grant


@pytest.mark.parametrize("missing", [False, True])
def test_success_drains_failure_once_without_losing_approval(
    tmp_path: Path, missing: bool
) -> None:
    c = Ticking(mode="stable")
    o = discovery()
    s, grant = setup_case(tmp_path, c, o)
    c.at += 60 * _DAY
    assert not s.tick()[0].audit.extra_hold
    c.at += _DAY
    if missing:
        c.mode = "absent"
    else:
        c.interrupt = c.reads + 2
    stopped = s.tick(frozenset((o.key,)))[0]
    assert stopped.interruption and stopped.audit.reserved
    assert len(s.journal.history(o)) == 1
    c.mode = "stable"
    c.at = stopped.interruption.at
    resumed = Scheduler(Journal(s.journal.path), c)
    ok = resumed.tick()[0]
    assert not ok.audit.extra_hold and not ok.interruption
    assert ok.next_at and ok.next_at > c.at
    reads = c.reads
    assert resumed.tick() == (ok,) and c.reads == reads
    assert all(
        e.cut.rule and e.cut.rule.authority == grant for e in s.journal.history(o)
    )


def test_changes_after_internal_retirement_require_dedicated_review(
    tmp_path: Path,
) -> None:
    c = Custodian()
    o = discovery()
    s, _ = setup_case(tmp_path, c, o)
    c.at += 90 * _DAY
    assert not s.tick()[0].audit.reserved
    c.at += _DAY
    c.issue = "major"
    assert not s.tick()[0].audit.reserved and c.reads == 2
    new = s.tick(frozenset((o.key,)))[0]
    assert new.audit.independent_holds == 1 and new.audit.extra_hold
    assert new.audit.origin_at == o.timing.at
    assert new.audit.follow_up and new.audit.follow_up.reason == "major-risk"
    assert sum(item.released_once for item in s.journal.history(o)) == 1


def test_restored_old_copy_cannot_outlive_custodial_withdrawal(tmp_path: Path) -> None:
    c = Custodian()
    o = discovery()
    s, _ = setup_case(tmp_path, c, o)
    backup = tmp_path / "pre-withdrawal.sqlite3"
    with closing(sqlite3.connect(s.journal.path)) as source:
        with closing(sqlite3.connect(backup)) as dest:
            source.backup(dest)
    c.record(s, Withdrawal(purpose="withdraw-disposition", target="all-dispositions"))
    c.at += 90 * _DAY
    recovered = Scheduler(Journal(backup), c)
    stale = recovered.tick()[0]
    assert stale.interruption and stale.interruption.reason == "authority"
    assert stale.audit.reserved and not recovered.journal.history(o)
    recovered.publish(next(reversed(c.signed)))
    assert recovered.tick()[0].disposition == "withdrawn"
