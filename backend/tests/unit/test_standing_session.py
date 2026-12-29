"""No real key, OS credential API, browser, socket or database."""

from __future__ import annotations

import pickle
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from threading import Event, Thread
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from game_market_intel.api.bff_standing_monitor import Pending
from game_market_intel.api.bff_standing_watch import Progress, Work
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.standing_control import Controller
from tools.standing_inventory import Evidence, Lane, Phase, Startup, Unobserved
from tools.standing_render import Reader
from tools.standing_session import EventTask, Review, Scheduler, Session

if TYPE_CHECKING:
    from test_standing_control import Rig
    from test_standing_inventory import KEY
else:
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_inventory import KEY


def scheduler(r: Rig) -> Scheduler:
    t = r.target
    review = Review(
        digest("local receipt"),
        digest(str(r.plan.directory)),
        t.service,
        t.decision,
        t.deployment,
        ("services:read", "deploys:read"),
        r.clock - timedelta(seconds=10),
        t.until,
    )
    return Scheduler(
        replace(r.plan, permissions=review.pin()),
        review,
        sha256((review.pin() + KEY).encode("ascii")).digest(),
        lambda _: r.active,
        lambda *_: True,
        lambda event, cut: r.compose(cut),
        lambda event, work: work,
        lambda stop: None,
        lambda *_: None,
    )


def test_startup_requires_separate_approval(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rig = Rig(monkeypatch, tmp_path)
    s = scheduler(rig)
    t = s.plan.target
    start = Startup(rig.clock - timedelta(minutes=1), rig.clock, digest("launch"))
    expected = replace(t, created=start)
    new = replace(s.plan, target=expected)
    with pytest.raises(Unobserved):
        s.review.check(new, rig.clock)
    review = replace(s.review, startup=expected.witness())
    approved = replace(new, permissions=review.pin())
    review.check(approved, rig.clock)
    with pytest.raises(Unobserved):
        review.check(replace(approved, target=t), rig.clock)
    changed = replace(expected, instance="other")
    with pytest.raises(Unobserved):
        review.check(replace(approved, target=changed), rig.clock)


@pytest.mark.parametrize(
    "fault",
    [
        "scope",
        "root",
        "service",
        "decision",
        "deployment",
        "review",
        "deadline",
        "revoked",
        "missing",
    ],
)
def test_no_loading_on_bad_permission_or_authority(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    s = scheduler(r)
    audit = s.review
    if fault == "scope":
        audit = replace(audit, permissions=(*audit.permissions, "deploys:run"))
    elif fault == "root":
        audit = replace(audit, root=digest("different"))
    elif fault == "service":
        audit = replace(audit, service="srv-other000000")
    elif fault == "decision":
        audit = replace(audit, decision=digest("another"))
    elif fault == "deployment":
        audit = replace(audit, deployment="dep-other000000")
    elif fault == "review":
        s = replace(s, plan=replace(s.plan, permissions=digest("other permission")))
    elif fault == "deadline":
        audit = replace(audit, until=r.clock)
    elif fault == "revoked":
        r.active = False
    else:
        (r.plan.directory / "authority").write_bytes(b"missing")
    if fault != "review":
        s = replace(s, review=audit, plan=replace(s.plan, permissions=audit.pin()))
    owner = Session(s, lambda: r.clock, lambda: True)
    assert not owner.ready()
    with pytest.raises(Unobserved) as error:
        owner.load(KEY)
    assert not error.value.args and not error.value.__context__
    assert owner.stopped and not r.reads


@pytest.mark.parametrize(
    "case", ["exit", "cancel", "expiry", "revoke", "exception", "reuse", "concurrent"]
)
def test_close_and_expiry_are_terminal_even_across_idle_wait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    wake = Event()

    def receive(stop: Event) -> None:
        wake.set()
        if case == "exception":
            raise RuntimeError(KEY)
        if case != "exit":
            assert stop.wait(4)

    s = replace(scheduler(r), receive=receive)
    process = Session(s, lambda: r.clock, lambda: True)
    process.load(KEY)
    assert process.ready()
    reader = process._reader
    assert reader is not None and reader._key is not None
    buffer = reader._key
    with pytest.raises(TypeError):
        pickle.dumps(process)
    if case == "reuse":
        with pytest.raises(Unobserved):
            process.load(KEY)
    else:
        t = Thread(target=process.run)
        t.start()
        try:
            assert wake.wait(4)
            if case == "expiry":
                r.clock = r.target.until
                assert not process.ready()
            elif case == "revoke":
                r.active = False
                assert not process.ready()
            elif case == "cancel":
                process.close()
            elif case == "concurrent":
                process.run()
        finally:
            t.join(5)
            process.close()
        assert not t.is_alive()
    assert process.failed == (case in ("exception", "concurrent"))
    assert process.stopped and not process.ready()
    assert reader._key is None and not any(buffer)
    assert not r.reads and KEY not in repr(process)
    assert all(KEY.encode() not in p.read_bytes() for p in r.plan.directory.iterdir())
    with pytest.raises(Unobserved):
        process.load(KEY)


def test_credential_must_match_independent_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = Rig(monkeypatch, tmp_path)
    s = scheduler(r)
    wrong = "Z" * len(KEY)
    session = Session(s, lambda: r.clock, lambda: True)
    assert session.ready()
    with pytest.raises(Unobserved) as error:
        session.load(wrong)
    assert not error.value.args and not error.value.__context__
    assert session.stopped and session._reader is None and not r.reads


def test_duplicate_loading_does_not_wait_on_the_event_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = Rig(monkeypatch, tmp_path)
    waiting = Event()
    released = Event()

    def receive(stop: Event) -> None:
        waiting.set()
        if stop.wait(4):
            released.set()

    s = replace(scheduler(r), receive=receive)
    session = Session(s, lambda: r.clock, lambda: True)
    session.load(KEY)
    worker = Thread(target=session.run)
    worker.start()
    try:
        assert waiting.wait(3)
        with pytest.raises(Unobserved):
            session.load(KEY)
        assert released.wait(1)
    finally:
        session.close()
        worker.join(5)
    assert session.failed and not worker.is_alive() and not r.reads


@pytest.mark.parametrize("when", ["parent", "compose", "save"])
def test_loss_of_control_during_observation_never_offers_a_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, when: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    dead = Event()
    saved: list[Work] = []

    def sample(reader: Reader, lane: Lane, job: str, phase: Phase) -> Evidence:
        if when == "parent":
            dead.set()
        return replace(reader.journal(), fetch=r.get).sample(r.target, lane, job, phase)

    def compose(_: EventTask, cut: Evidence) -> Work:
        if when == "compose":
            r.active = False
        return r.compose(cut)

    def save(_: EventTask, proposed: Work) -> Work:
        saved.append(proposed)
        dead.set()
        return proposed

    monkeypatch.setattr(Reader, "sample", sample)
    events = iter((EventTask(r.intent, r.monitor, None, None), None))
    s = replace(
        scheduler(r), receive=lambda _: next(events), compose=compose, save=save
    )
    session = Session(s, lambda: r.clock, lambda: not dead.is_set())
    session.load(KEY)
    session.run()
    assert session.stopped and not r.shared.loop.issued
    assert r.reads == (0 if when == "parent" else 2)
    assert len(saved) == int(when == "save")


@pytest.mark.parametrize("fault", ["ok", "save", "revoke", "stop", "secret"])
def test_automated_observer_reuses_one_reader_and_requires_saved_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    session = scheduler(r)
    event = EventTask(r.intent, r.monitor, None, None)
    seen: list[str] = []
    work = r.shared.loop.work
    bindings: list[Reader] = []
    prepare = MagicMock(return_value=work)
    monkeypatch.setattr(Controller, "prepare", prepare)

    def save(item: EventTask, draft: Work) -> Work:
        assert item is event and draft == work
        seen.append("saved")
        if fault == "save":
            return replace(draft, trigger=replace(draft.trigger, proof=digest("other")))
        if fault == "revoke":
            r.active = False
        return draft

    def advance(control: Controller, *_: object) -> Pending:
        bindings.append(control.reader)
        assert control.reader.current(
            "name", r.intent.key(r.monitor.watch.binding), "before"
        )
        seen.append("advanced")
        if fault == "secret":
            raise RuntimeError(KEY)
        return Pending(
            "stopped" if fault == "stop" else "settling",
            Progress("settling", work.observation, r.intent.ledger, 0, 0),
        )

    monkeypatch.setattr(Controller, "advance", advance)
    queue = iter((event, replace(event, work=work), None))
    s = replace(
        session,
        receive=lambda _: next(queue),
        record=lambda *_: seen.append("recorded"),
        save=save,
    )
    owner = Session(s, lambda: r.clock, lambda: True)
    owner.load(KEY)
    owner.run()
    prepare.assert_called_once()
    if fault == "ok":
        assert seen == ["saved", "advanced", "recorded", "advanced", "recorded"]
        assert len(bindings) == 2 and bindings[0] is bindings[1]
    elif fault in ("save", "revoke"):
        assert seen == ["saved"]
    elif fault == "secret":
        assert seen == ["saved", "advanced"]
    else:
        assert seen == ["saved", "advanced", "recorded"]
    assert owner.failed == (fault in ("secret", "save", "stop", "revoke"))
    if fault == "secret":
        assert owner.first_failure is not None
        assert owner.first_failure.stage == "advance"
        assert owner.first_failure.reasons == ("RuntimeError",)
        assert KEY not in repr(owner.first_failure)
    assert owner.stopped and not r.reads and owner._reader is None


@pytest.mark.parametrize("fault", ["none", "record", "combined", "cleanup"])
def test_waiting_receiver_preserves_first_failure_and_releases_lock(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    from game_market_intel.api.bff_standing_monitor import Checked, Monitor
    from tools import standing_session

    if TYPE_CHECKING:
        from test_standing_queue import _client, _closed_task
    else:
        from tests.unit.test_standing_queue import _client, _closed_task

    r, receiver, data, task = _client(monkeypatch, tmp_path)
    job, ack = _closed_task(r, tmp_path)
    data.update(
        observation=job.observation, receipt=ack.proof, received=r.clock.isoformat()
    )
    task.side_effect = lambda n: data if n == 1 else None
    original = Monitor.advance
    observed: list[str] = []
    hits: list[str] = []

    def waiting(
        monitor: Monitor, work: Work, previous: Checked | None = None
    ) -> Pending | Checked:
        return original(replace(monitor, result=lambda _: None), work, previous)

    def record(event: EventTask, state: object) -> None:
        assert event.work == job and isinstance(state, Pending)
        observed.append(state.phase)
        if fault in ("record", "combined"):
            raise RuntimeError(KEY) from AssertionError(KEY)

    monkeypatch.setattr(Monitor, "advance", waiting)
    jobs = scheduler(r)
    jobs = replace(jobs, receive=receiver.intake(jobs.plan), record=record)
    process = Session(jobs, lambda: r.clock, lambda: True)
    process.load(KEY)
    reader = process._reader
    assert reader is not None and reader._key is not None
    buffer = reader._key
    close = process.close

    def fail_close() -> None:
        close()
        hits.append("cleanup")
        raise OSError(KEY)

    def fail_diagnostic(_: BaseException) -> int:
        hits.append("diagnostic")
        raise ValueError(KEY)

    if fault == "combined":
        monkeypatch.setattr(standing_session, "_receiver_line", fail_diagnostic)
    if fault in ("combined", "cleanup"):
        monkeypatch.setattr(process, "close", fail_close)
    monkeypatch.setattr(process._stop, "wait", lambda _: True)
    process.run()

    assert observed == ["awaiting-result"]
    assert process.stopped and process.failed == (fault != "none")
    assert process.cleanup_failed == (fault in ("combined", "cleanup"))
    assert process._lock.acquire(blocking=False)
    process._lock.release()
    assert not any(buffer) and process._reader is None
    assert reader.journal().debits() == 1 and r.reads == 2
    assert not r.shared.loop.issued
    assert not (tmp_path / (job.key + ".verified")).exists()
    if fault == "none":
        assert not hits and process.first_failure is None
        return
    error = standing_session.ReceiverStopped(process)
    first = error.first_failure
    assert first is not None and not error.args and KEY not in repr(first)
    assert error.cleanup_failed == process.cleanup_failed
    if fault == "cleanup":
        assert hits == ["cleanup"] and first.stage == "session-close"
        assert first.reasons == ("OSError",)
    else:
        assert first.stage == "record"
        assert first.reasons == ("AssertionError", "RuntimeError")
        if fault == "combined":
            assert hits == ["diagnostic", "cleanup"] and first.line is None
        else:
            assert not hits and first.line == record.__code__.co_firstlineno + 4


@pytest.mark.parametrize("prior", [False, True])
def test_thread_timeout_always_marks_cleanup_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, prior: bool
) -> None:
    from tools import standing_session

    r = Rig(monkeypatch, tmp_path)
    process = Session(scheduler(r), lambda: r.clock, lambda: True)
    worker = MagicMock(spec=Thread)
    worker.is_alive.return_value = True
    if prior:
        process._fail("record", ValueError(KEY))
    process._cleanup("worker-join", lambda: standing_session._join_worker(worker))
    worker.join.assert_called_once_with(timeout=2)
    error = standing_session.ReceiverStopped(process)
    assert error.cleanup_failed and process.failed
    first = error.first_failure
    assert first is not None and KEY not in repr(first)
    assert first.stage == ("record" if prior else "worker-join")
    assert first.reasons == (("ValueError",) if prior else ("TimeoutError",))
