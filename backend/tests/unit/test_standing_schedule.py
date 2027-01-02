"""Independent live cuts with synthetic role transactions. No external access."""

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_enrolment import _candidate, _continued
from test_standing_extension import _charge, _cycle
from test_standing_intake import debit
from test_standing_inventory import KEY, provision

from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_watch import Watch
from game_market_intel.api.bff_trial_identity import IGDB_SOURCE_SECONDS
from tools import standing_checkpoint
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_control import Controller, Intent
from tools.standing_inventory import Evidence, Lane, Phase, Startup, Unobserved
from tools.standing_offer import Composer
from tools.standing_render import Reader
from tools.standing_schedule import Cycle
from tools.standing_session import Intake, Review, Scheduler, Session
from tools.standing_tasks import Task


class Rig:
    def __init__(self, home: Path, *, post_cutoff: bool = False) -> None:
        admission = _candidate(post_cutoff=post_cutoff)
        b = admission.binding
        t = admission.target
        first = admission.plan.amendment.previous
        self.head = _cycle(admission.plan, 2).model_copy(
            update={"deadline": t.until, "ends": b.ends}
        )
        self.at = t.start + timedelta(seconds=30)
        markers = home / "receipts"
        markers.mkdir()
        home = home / "inventory"
        home.mkdir()
        self.journal = provision(home)
        self.review = Review(
            digest("permission check"),
            digest(str(home)),
            t.service,
            t.decision,
            t.deployment,
            ("services:read", "deploys:read"),
            t.start,
            t.until,
            startup=t.witness(),
        )
        self.writer = MagicMock(side_effect=AssertionError)
        self.owner = MagicMock(side_effect=AssertionError)
        self.prior = MagicMock()
        self.authority = MagicMock(return_value=True)
        self.trusted = True
        assert self.head.approval is not None and self.head.supplement is not None
        self.task = Task(
            parent=uuid4(),
            login=digest("login"),
            intent=digest("purpose"),
            lane="profile",
            ordinal=1,
            submitted=self.at - timedelta(seconds=1),
            deadline=self.at + timedelta(minutes=5),
            scope=b.window.permission,
            approval=self.head.approval,
            supplement=self.head.supplement,
            observation=None,
            receipt=None,
            received=None,
        )
        self.intent = Intent(
            self.task.parent,
            self.task.login,
            self.task.intent,
            "profile",
            1,
            self.head.commitment,
        )
        self.job = self.intent.key(b)
        reader = MagicMock()
        c = reader.return_value.__enter__.return_value
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.scalar_one.return_value = "on"
        c.scalar.side_effect = self.read
        watch = Watch(
            b, markers, reader, self.writer, MagicMock(), lambda: self.at, self.prior
        )
        self.cycle = Cycle(
            admission, admission.pin(), first, self.head, watch, self.authority
        )
        self.home = home

    def jobs(
        self,
        cycle: Cycle | None = None,
        directory: Path | None = None,
        *,
        approved: bool = True,
        product_reader: MagicMock | None = None,
    ) -> Scheduler:
        return (cycle or self.cycle).schedule(
            product_reader=product_reader,
            owner=self.owner,
            directory=directory or self.home,
            review=self.review,
            key_binding=sha256((self.review.pin() + KEY).encode("ascii")).digest(),
            trusted=lambda plan: (
                approved and self.trusted and plan.target == self.cycle.admission.target
            ),
            compose=Composer(MagicMock(side_effect=AssertionError)),
            record=MagicMock(side_effect=AssertionError),
        )

    def read(self, sql: object, params: dict[str, object]) -> dict[str, object]:
        if "ordinal" in params:
            assert params["ordinal"] == self.task.ordinal
            return self.task.model_dump(mode="json")
        return self.head.model_dump(mode="json")

    def clean(self) -> None:
        assert self.journal.debits() == 0
        assert not list(self.cycle.watch.directory.iterdir())
        self.owner.assert_not_called()
        self.writer.assert_not_called()


def test_confirmed_continuation_after_old_cutoff_survives_restart(
    tmp_path: Path,
) -> None:
    r = Rig(tmp_path, post_cutoff=True)
    item, previous, reviewed = r.cycle.admission, r.cycle.previous, r.cycle.reviewed
    assert item.followon is not None
    assert item.plan.until_at < r.at < item.target.until < item.followon[1].until_at
    assert item.check(previous, r.journal, reviewed, r.at) == 68
    old = replace(item, followon=None)
    early = _continued(item, previous)
    for candidate, pin in ((item, old.pin()), (old, old.pin()), (early, early.pin())):
        with pytest.raises(Denied):
            candidate.check(previous, r.journal, pin, r.at)

    writer, reader = MagicMock(), MagicMock()
    for c in (writer, reader):
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.one.return_value = (r.at, True)
    original = r.head.model_dump(mode="json")
    writer.scalar.side_effect = [True, True, original]
    item.enrol(writer, previous, r.journal, reviewed)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    reader.scalar.return_value = original
    confirmed = replace(item).confirm(reader, previous, r.journal, reviewed)
    assert confirmed == r.head and confirmed.history == previous.history
    r.cycle = replace(r.cycle, opening=confirmed)
    for n, lane in enumerate(("profile", "name"), 1):
        r.task = r.task.model_copy(
            update={
                "parent": uuid4(),
                "intent": digest(["task", n]),
                "lane": lane,
                "ordinal": n,
                "receipt": None,
                "received": None,
                "observation": None,
            }
        )
        intent = Intent(
            r.task.parent,
            r.task.login,
            r.task.intent,
            r.task.lane,
            n,
            r.head.commitment,
        )
        job = intent.key(item.binding)
        live = r.jobs()
        assert live.plan.active(item.target, r.task.lane, job, "before")
        closed = debit(2, n, True, r.task.lane).model_copy(
            update={"expires": r.task.deadline}
        )
        r.head = r.head.model_copy(update={"history": (*r.head.history, closed)})
        r.task = r.task.model_copy(
            update={
                "receipt": digest(["receipt", n]),
                "received": r.at,
                "observation": closed.observation,
            }
        )
        restarted = r.jobs()
        assert restarted.plan.active(item.target, r.task.lane, job, "after")
        assert not restarted.authority(intent, r.head)
    assert r.head.reserved == (33, 8755200) and previous.reserved == (22, 5836800)
    assert writer.scalar.call_count == 3 and reader.scalar.call_count == 1
    r.at = item.target.until
    with pytest.raises(Denied):
        r.jobs()
    r.clean()


@pytest.mark.parametrize("lane", ["identity", "prepared"])
def test_mixed_schedule_requires_product_result(tmp_path: Path, lane: str) -> None:
    from test_standing_previous_cycle import _binding, _product

    from game_market_intel.storage.postgresql.standing_history import Unsettled

    r = Rig(tmp_path)
    reader = MagicMock(side_effect=_product)
    with pytest.raises(Unobserved):
        r.jobs(product_reader=reader)

    c = r.cycle
    a = _continued(c.admission, c.previous)
    window = a.binding.window.model_copy(
        update={"uses": ("name", "profile", "identity", "image")}
    )
    b = _binding(a.binding, window)
    target = replace(a.target, scope=b.window.permission, boot=b.boot)
    a = replace(a, target=target, binding=b)
    r.review = replace(r.review, startup=target.witness())
    r.head = r.head.model_copy(update={"ends": b.ends})
    r.cycle = replace(
        c,
        admission=a,
        reviewed=a.pin(),
        opening=r.head,
        watch=replace(c.watch, binding=b),
    )
    for invalid in (None, r.owner, r.writer):
        with pytest.raises(Unobserved):
            r.jobs(product_reader=invalid)

    def connected() -> Intake:
        jobs = r.jobs(product_reader=reader)
        intake = jobs.receive
        assert isinstance(intake, Intake) and intake.matches(jobs.plan)
        assert intake.notify_identity and intake.notify_prepared
        return intake

    # Only model the input to the independent audit. No dispatch or Owner seal.
    r.task = r.task.model_copy(
        update={"scope": b.window.permission, "lane": lane, "ordinal": 2}
    )
    work = MagicMock(observation=digest("observation"))
    work.parent = r.task.parent
    work.item.window = b.window
    work.item.ordinal = r.task.ordinal
    work.item.lane = work.trigger.lane = lane
    work.item.intent = work.trigger.intent = r.task.intent
    work.trigger.previous_closed = r.at
    work.trigger.until = target.until
    work.trigger.predecessor = uuid4()
    cutoff = r.at + timedelta(microseconds=1)
    assert cutoff + timedelta(microseconds=1) < min(r.task.deadline, target.until)
    work.item.evidence.manifest.order.deadline = cutoff
    assert connected().monitor.result(work) is None
    reader.assert_not_called()

    r.task = r.task.model_copy(
        update={
            "received": r.at,
            "observation": work.observation,
            "receipt": digest(["received", 2]),
        }
    )
    timely = r.task
    assert connected().monitor.result(work) == _product(work)
    for late in (cutoff, cutoff + timedelta(microseconds=1)):
        r.task = timely.model_copy(update={"received": late})
        with pytest.raises(Unsettled):
            connected().monitor.result(work)
    reader.assert_called_once_with(work)
    r.task = timely.model_copy(update={"receipt": digest("another product")})
    with pytest.raises(Unsettled):
        connected().monitor.result(work)
    r.clean()


def test_scheduler_binds_one_monitor_before_and_after_a_draw(tmp_path: Path) -> None:
    r = Rig(tmp_path)
    s = r.jobs()
    t = s.plan.target
    assert isinstance(s.receive, Intake) and s.receive.matches(s.plan)
    assert s.receive.bound is not None
    assert s.receive.bound[1].monitor is s.receive.monitor
    assert s.receive.notify_names and s.receive.notify_profiles
    assert not s.receive.notify_identity and not s.receive.notify_prepared
    assert s.authority(r.intent, r.head)
    assert s.plan.active(t, "profile", r.job, "before")
    assert not s.plan.active(t, "profile", r.job, "after")
    assert not s.plan.active(t, "name", r.job, "before")
    assert not s.plan.active(t, "profile", digest("changed"), "before")
    assert not s.plan.active(replace(t, cycle=3), "profile", r.job, "before")
    assert not s.authority(replace(r.intent, ledger=digest("other")), r.head)
    session = Session(s, lambda: r.at, lambda: True)
    session.load(KEY)
    assert session.ready()
    session.close()
    closed = _charge()
    pending = closed.model_copy(update={"delivered": False})
    r.head = _cycle(r.cycle.admission.plan, 2, pending)
    assert s.authority(r.intent, r.head)
    assert s.plan.active(t, "profile", r.job, "before")
    assert not s.plan.active(t, "profile", r.job, "after")
    r.head = _cycle(r.cycle.admission.plan, 2, closed)
    assert not s.plan.active(t, "profile", r.job, "after")
    r.task = r.task.model_copy(
        update={
            "receipt": digest("receipt"),
            "received": r.at,
            "observation": closed.observation,
        }
    )
    assert not s.authority(r.intent, r.head)
    assert s.plan.active(t, "profile", r.job, "after")
    reopened = r.jobs()
    assert reopened.plan.active(t, "profile", r.job, "after")
    r.task = r.task.model_copy(update={"observation": digest("wrong")})
    assert not reopened.plan.active(t, "profile", r.job, "after")
    r.clean()


@pytest.mark.parametrize("fault", ["expiry", "revoked", "closed"])
def test_authority_changes_while_reading_the_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    r = Rig(tmp_path)
    r.review = replace(r.review, until=r.at + timedelta(seconds=1))
    s = r.jobs()
    session = Session(s, lambda: r.at, lambda: True)
    session.load(KEY)
    reader = session._reader
    assert reader is not None
    link = MagicMock()
    monkeypatch.setattr(
        "tools.standing_render.HTTPSConnection", MagicMock(return_value=link)
    )

    def changed(*_: object) -> bool:
        if link.connect.called:
            if fault == "expiry":
                r.at = r.review.until
            elif fault == "revoked":
                r.trusted = False
            else:
                reader.close()
        return True

    r.authority.side_effect = changed
    with pytest.raises(Unobserved):
        reader.sample(
            "profile",
            r.job,
            "before",
            start_before=r.task.deadline - timedelta(seconds=IGDB_SOURCE_SECONDS),
        )
    link.connect.assert_called_once()
    link.request.assert_not_called()
    session.close()
    assert (r.home / "1.start").is_file()
    assert not (r.home / "1.done").exists()
    assert not (r.home / "2.start").exists()
    with pytest.raises(Unobserved):
        r.journal.debits()
    r.owner.assert_not_called()
    r.writer.assert_not_called()


def test_scheduled_opening_requires_a_bound_turn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = Rig(tmp_path)
    s = r.jobs()
    link = MagicMock(side_effect=AssertionError)
    monkeypatch.setattr("tools.standing_render.HTTPSConnection", link)
    reader = Reader(s.plan, KEY, s.trusted, lambda: r.at)
    with pytest.raises(Unobserved):
        reader.sample("profile", r.job, "before")
    link.assert_not_called()
    r.clean()


@pytest.mark.parametrize("period", [False, True])
@pytest.mark.parametrize(
    ("delay", "offset", "reads", "compositions"),
    [
        ("authority", 0, 0, 0),
        ("reserve", 0, 0, 0),
        ("connect", 0, 0, 0),
        ("connect", 1, 0, 0),
        ("slow-watch", 0, 0, 0),
        ("slow-reader", 0, 0, 0),
        ("first", 0, 1, 0),
        ("second", 0, 2, 0),
        ("connect", -1, 2, 1),
    ],
)
def test_opening_reserves_a_full_turn_across_slow_checks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    period: bool,
    delay: str,
    offset: int,
    reads: int,
    compositions: int,
) -> None:
    r = Rig(tmp_path, post_cutoff=True)
    s = r.jobs()
    assert isinstance(s.receive, Intake)
    watch = s.receive.monitor.watch
    window = watch.binding.window
    if period:
        r.at = window.lease_end(r.at) - timedelta(seconds=100)
        r.task = r.task.model_copy(
            update={"submitted": r.at, "deadline": r.at + timedelta(minutes=5)}
        )
    end = min(window.lease_end(r.at), r.task.deadline)
    latest = end - timedelta(seconds=IGDB_SOURCE_SECONDS)
    r.at = latest - timedelta(microseconds=2)
    # Only advance() moves simulated time. Real certificate setup must not
    # consume the two synthetic microseconds before the mocked connection.
    monkeypatch.setattr("tools.standing_render.monotonic", lambda: 10.0)
    monkeypatch.setattr("tools.standing_observation.monotonic", lambda: 10.0)
    last = next(row for row in reversed(r.head.history) if row.claimed)
    assert last.lane == "profile" or last.lane == "name"
    r.prior.return_value = AuditReceipt(
        last.lane,
        last.ordinal,
        last.observation,
        uuid4(),
        digest("closed"),
        15,
        4 + (last.wikidata_permits or 0),
        16,
        10,
        last.http,
        last.bytes,
        last.expires,
        True,
        False,
    )
    reached: list[str] = []
    link = MagicMock()
    target = s.plan.target
    assert isinstance(target.created, Startup)
    stamp = target.created.earliest.isoformat()

    initial = r.at

    def advance(stage: str) -> None:
        if stage == "connect" and delay in ("slow-watch", "slow-reader"):
            stage = delay
        if delay == stage and not reached:
            reached.append(stage)
            if delay != "slow-reader":
                r.at = latest + timedelta(microseconds=offset)

    def observer_time() -> datetime:
        if delay == "slow-reader" and reached:
            return latest
        return initial if delay == "slow-watch" else r.at

    def respond() -> MagicMock:
        response = MagicMock()
        msg = response.__enter__.return_value
        msg.status = 200
        msg.getheader.side_effect = {"Content-Type": "application/json"}.get
        row: dict[str, object]
        if link.request.call_count == 1:
            advance("first")
            row = {
                "deploy": {
                    "id": target.deployment,
                    "status": "live",
                    "commit": {"id": target.build},
                    "startedAt": stamp,
                    "finishedAt": stamp,
                }
            }
        else:
            advance("second")
            row = {
                "id": target.instance,
                "status": "RUNNING",
                "ready": True,
                "createdAt": stamp,
            }
        msg.read.return_value = json.dumps([row]).encode()
        return response

    class Probe(Reader):
        def sample(
            self,
            lane: Lane,
            job: str,
            phase: Phase,
            *,
            start_before: datetime | None = None,
            reserve: Callable[[], None] | None = None,
        ) -> Evidence:
            def slow(*_: object) -> bool:
                advance("authority")
                return True

            def witness() -> None:
                assert reserve is not None
                reserve()
                advance("reserve")

            r.authority.side_effect = slow
            return super().sample(
                lane, job, phase, start_before=start_before, reserve=witness
            )

    link.connect.side_effect = lambda: advance("connect")
    link.getresponse.side_effect = respond
    monkeypatch.setattr(
        "tools.standing_render.HTTPSConnection", MagicMock(return_value=link)
    )
    reader = Probe(s.plan, KEY, s.trusted, observer_time)
    control = Controller(s.receive.monitor, reader, s.authority)
    compose = MagicMock(side_effect=Unobserved)
    assert control.next_intent() == r.intent
    with pytest.raises(Unobserved):
        control.prepare(r.intent, compose)
    reader.close()
    assert reached == [delay] and link.request.call_count == reads
    assert compose.call_count == compositions
    if delay == "authority":
        assert not list(watch.directory.iterdir())
    else:
        opening = standing_checkpoint.cut_path(watch.directory, target, 1, "before")
        assert list(watch.directory.iterdir()) == [opening]
        standing_checkpoint.guard_cut(s.receive.monitor, target, r.intent, "before", 1)
    r.owner.assert_not_called()
    r.writer.assert_not_called()
    if delay == "authority":
        r.clean()
    elif delay == "reserve":
        link.connect.assert_not_called()
        assert r.journal.debits() == 0
        assert not (r.home / "1.start").exists()
    elif reads < 2:
        assert (r.home / "1.start").is_file() and not (r.home / "1.done").exists()
        with pytest.raises(Unobserved):
            r.journal.debits()
    else:
        assert r.journal.debits() == 1
        if period:
            r.at = end + timedelta(microseconds=1)
            again = r.jobs()
            assert isinstance(again.receive, Intake)
            reader2 = Reader(again.plan, KEY, again.trusted, lambda: r.at)
            restarted = Controller(again.receive.monitor, reader2, again.authority)
            assert restarted.next_intent() == r.intent
            original = reader2.recorded("profile", r.job, "before")
            assert original and restarted._fresh(original)
            with pytest.raises(Unobserved):
                restarted.prepare(r.intent, compose)
            reader2.close()
            assert compose.call_count == compositions and link.request.call_count == 2
            assert r.journal.debits() == 1


def test_fresh_authority_and_stopped_predecessor(tmp_path: Path) -> None:
    r = Rig(tmp_path)
    s = r.jobs()
    t = s.plan.target
    b = r.cycle.admission.binding
    assert r.cycle.predecessor(b, r.head) is r.prior.return_value
    r.prior.assert_called_once_with(b, r.head)
    r.authority.return_value = False
    assert not s.plan.active(t, "profile", r.job, "before")
    assert not s.authority(r.intent, r.head)
    r.authority.return_value = True
    r.task = r.task.model_copy(update={"login": digest("other")})
    assert not s.plan.active(t, "profile", r.job, "before")
    r.at = r.task.deadline
    r.task = r.task.model_copy(update={"login": r.intent.login})
    assert not s.plan.active(t, "profile", r.job, "before")
    r.head = r.head.model_copy(update={"withdrawn": True})
    with pytest.raises(Denied):
        s.plan.active(t, "profile", r.job, "before")
    with pytest.raises(Denied):
        r.jobs()
    r.clean()


def test_idle_scan_and_wake_leave_both_ledgers_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tools import standing_tasks

    r = Rig(tmp_path)
    session = Session(r.jobs(), lambda: r.at, lambda: True)
    session.load(KEY)
    empty = MagicMock(return_value=None)
    wait = MagicMock(side_effect=[False, True])
    monkeypatch.setattr(standing_tasks, "read", empty)
    monkeypatch.setattr(session._stop, "wait", wait)
    session.run()
    assert session.stopped and not session.failed
    assert empty.call_count == wait.call_count == 2
    for call in empty.call_args_list:
        assert call.args[1:] == (r.cycle.watch.binding, 1)
    r.authority.assert_not_called()
    r.clean()


def test_no_substituting_admission_or_opening(tmp_path: Path) -> None:
    r = Rig(tmp_path)
    c = r.cycle
    for changed in (
        replace(c, reviewed=digest("other")),
        replace(c, previous=c.previous.model_copy(update={"stopped": False})),
        replace(c, opening=_cycle(c.admission.plan, 2, _charge())),
        replace(c, watch=replace(c.watch, binding=_candidate().binding)),
    ):
        with pytest.raises((Denied, Unobserved)):
            r.jobs(changed)
    with pytest.raises(Unobserved):
        r.jobs(approved=False)
    for directory in (c.watch.directory, tmp_path):
        with pytest.raises(Unobserved):
            r.jobs(directory=directory)
    nested = r.journal.directory / "unexpected"
    nested.mkdir()
    try:
        wrapped = replace(c, watch=replace(c.watch, directory=nested))
        with pytest.raises(Unobserved):
            r.jobs(wrapped)
    finally:
        nested.rmdir()
    r.clean()
