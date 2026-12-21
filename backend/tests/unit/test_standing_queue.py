"""Authenticated task wakeup, loss of process and acceptance by the product.

No service, supplier, credential store or Render endpoint is used.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.api.bff_standing_monitor import Pending
from game_market_intel.api.bff_standing_watch import Progress, Work
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from tools.standing_checkpoint import save
from tools.standing_control import Controller
from tools.standing_inventory import Unobserved
from tools.standing_queue import Idle, receive
from tools.standing_session import EventTask, Intake, Session

if TYPE_CHECKING:
    from test_standing_control import Rig
    from test_standing_intake import debit
    from test_standing_inventory import KEY
    from test_standing_session import scheduler
    from test_standing_tasks import fixture
else:
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_intake import debit
    from tests.unit.test_standing_inventory import KEY
    from tests.unit.test_standing_session import scheduler
    from tests.unit.test_standing_tasks import fixture


def setup(r: Rig) -> tuple[dict[str, object], Work, MagicMock]:
    b, db, data = fixture(r)
    h = r.shared.loop
    h.view = h.view.model_copy(
        update={"approval": pin("approval"), "supplement": pin("addition")}
    )
    reader = MagicMock()
    reader.return_value.__enter__.return_value = db
    task = MagicMock(return_value=data)
    db.scalar.side_effect = lambda query, params: (
        h.view.model_dump(mode="json")
        if "interval_receipt" in str(query)
        else task(params["ordinal"])
    )
    r.monitor = replace(
        r.monitor, watch=replace(r.monitor.watch, binding=b, reader=reader)
    )
    r.intent = replace(r.intent, ledger=h.view.commitment)
    work = replace(
        h.work,
        parent=r.intent.parent,
        trigger=replace(h.work.trigger, before=r.intent.ledger),
    )
    data["deadline"] = work.item.evidence.manifest.order.deadline.isoformat()
    data["submitted"] = (r.clock - timedelta(seconds=2)).isoformat()
    return data, work, task


@pytest.mark.parametrize(
    "case",
    [
        "new",
        "before",
        "offered",
        "complete",
        "closed",
        "login",
        "other",
        "missing",
        "torn",
        "conflict",
        "unproven",
    ],
)
def test_startup_uses_the_current_operator_record_and_exact_checkpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    data, work, task = setup(r)
    h = r.shared.loop
    task.return_value = None
    assert receive(r.open(), None) == Idle(False)
    task.return_value = data
    event = receive(r.open(), None)
    assert event == EventTask(r.intent, r.monitor, None, None)
    if case == "new":
        assert not r.reads and not h.issued
        return
    assert isinstance(event, EventTask)
    assert save(event, work) == work
    if case != "before":
        (tmp_path / (work.key + ".offer")).write_bytes(
            work.proof(r.monitor.watch.binding).encode()
        )
        if case != "unproven":
            row = debit(2, 1, case == "complete", "name").model_copy(
                update={
                    "observation": work.observation,
                    "expires": work.item.evidence.manifest.order.deadline,
                }
            )
            h.view = h.view.model_copy(update={"history": (row,)})
    if case == "complete":
        data.update(
            received=r.clock.isoformat(),
            observation=work.observation,
            receipt=pin("accepted"),
        )
    if case == "login":
        data.update(login=pin("changed session"))
    if case == "other":
        data.update(parent=str(uuid4()))
    if case == "closed":
        h.view = h.view.model_copy(update={"withdrawn": True, "stopped": True})
    if case == "missing":
        task.return_value = None
    if case == "torn":
        (tmp_path / (work.key + ".work")).write_bytes(b"interrupted")
    if case == "conflict":
        data.update(
            received=r.clock.isoformat(),
            observation=pin("other"),
            receipt=pin("accepted"),
        )
    if case in {"before", "offered", "complete", "closed"}:
        restored = receive(r.open(), None)
        assert isinstance(restored, EventTask)
        assert restored.work == work and restored.work is not work
        assert restored.intent == event.intent
    else:
        with pytest.raises(Unobserved):
            receive(r.open(), None)
    assert not r.reads and not h.issued


@pytest.mark.parametrize("send_wake", [False, True])
def test_event_only_wakes_the_session_and_cannot_submit_another_task(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, send_wake: bool
) -> None:
    notice = MagicMock()
    monkeypatch.setattr("tools.standing_queue.wake_name", notice)
    r = Rig(monkeypatch, tmp_path)
    data, work, task = setup(r)
    h = r.shared.loop
    task.return_value = None
    prepared = MagicMock(return_value=work)
    monkeypatch.setattr(Controller, "prepare", prepared)
    observed: list[str] = []

    def advance(control: Controller, *args: object) -> Pending:
        assert args == (r.intent, work, None)
        assert (tmp_path / (work.key + ".work")).is_file()
        if not observed:
            (tmp_path / (work.key + ".offer")).write_bytes(
                work.proof(r.monitor.watch.binding).encode()
            )
            row = debit(2, 1, False, "name").model_copy(
                update={
                    "observation": work.observation,
                    "expires": work.item.evidence.manifest.order.deadline,
                }
            )
            h.view = h.view.model_copy(update={"history": (row,)})
        observed.append(work.observation)
        if send_wake:
            return Pending(
                "offered",
                Progress("offered", work.observation, h.view.commitment, 0, 0),
            )
        return Pending(
            "settling", Progress("settling", work.observation, h.view.commitment, 0, 0)
        )

    monkeypatch.setattr(Controller, "advance", advance)
    signals = iter([True, True, False])

    def wake(stop: Event) -> bool:
        assert not stop.is_set()
        task.return_value = data
        return next(signals)

    jobs = replace(
        scheduler(r),
        receive=Intake(
            r.monitor, wake, notify_names=send_wake, notify_profiles=not send_wake
        ),
        save=MagicMock(side_effect=AssertionError),
    )
    process = Session(jobs, lambda: r.clock, lambda: True)
    process.load(KEY)
    process.run()
    assert process.stopped and not process.failed
    assert observed == [work.observation] * 2
    assert notice.call_count == int(send_wake)
    prepared.assert_called_once()
    assert r.reads == 0 and not h.issued


@pytest.mark.parametrize(
    "fault", ["ok", "revoked", "mismatched_product", "unreceived", "exhausted"]
)
def test_restart_closes_first_against_product_then_finds_second(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    from game_market_intel.api.bff_standing_audit import AuditReceipt
    from game_market_intel.api.bff_standing_monitor import Outcome
    from tools.standing_control import Verified

    r = Rig(monkeypatch, tmp_path)
    data, original, task = setup(r)
    h = r.shared.loop
    first = receive(r.open(), None)
    assert isinstance(first, EventTask)
    job = r.open().prepare(
        first.intent, lambda cut: replace(r.compose(cut), parent=r.intent.parent)
    )
    assert r.reads == 2
    save(first, job)
    (tmp_path / (job.key + ".offer")).write_bytes(
        job.proof(r.monitor.watch.binding).encode()
    )
    row = debit(2, 1, True, "name").model_copy(
        update={
            "observation": job.observation,
            "expires": job.item.evidence.manifest.order.deadline,
        }
    )
    h.view = h.view.model_copy(update={"history": (row,)})
    proof = pin("accepted")
    ack = AuditReceipt(
        "name",
        1,
        job.observation,
        job.trigger.command,
        proof,
        15,
        4,
        4096,
        948,
        row.http,
        row.bytes,
        r.clock,
        False,
        False,
    )
    if fault != "unreceived":
        data.update(
            observation=job.observation,
            receipt=pin("other") if fault == "mismatched_product" else proof,
            received=r.clock.isoformat(),
        )
    # Only the isolated DB response and the independent Owner projection
    # are substituted. Reuse the real control, monitor and deployment ledger.
    another = uuid4()
    second = dict(
        data,
        parent=str(another),
        ordinal=2,
        observation=None,
        receipt=None,
        received=None,
        intent=pin("next name"),
    )
    task.side_effect = lambda n: data if n == 1 else second
    audit = MagicMock(return_value=ack)
    monkeypatch.setattr("game_market_intel.api.bff_standing_monitor.audit", audit)
    r.monitor = replace(
        r.monitor,
        owner=MagicMock(),
        result=lambda _: Outcome(r.intent.parent, None, MagicMock()),
    )
    prior = None
    for _ in range(2):
        control = r.open()
        event = receive(control, None)
        assert isinstance(event, EventTask) and event.work == job
        if fault in ("mismatched_product", "unreceived"):
            with pytest.raises(Unobserved):
                control.advance(event.intent, event.work, event.previous)
            assert r.reads == 2
            return
        prior = control.advance(event.intent, event.work, event.previous)
        assert isinstance(prior, Verified)
        assert prior.result.receipt == ack
        assert r.reads == 4
    assert audit.call_count == 2 and isinstance(prior, Verified)
    if fault == "revoked":
        r.active = False
    elif fault == "exhausted":
        monkeypatch.setattr(type(h.view), "limit", staticmethod(lambda *args: 1))
    if fault != "ok":
        with pytest.raises(Unobserved):
            receive(r.open(), prior)
    else:
        follow = receive(r.open(), prior)
        assert isinstance(follow, EventTask) and follow.previous == prior
        assert (
            follow.intent.parent == another
            and follow.intent.ordinal == 2
            and follow.work is None
        )
        assert h.view.commitment == follow.intent.ledger

        trace: list[str] = []

        def wake(stop: Event) -> bool:
            trace.append("wake")
            return False

        def next_job(
            control: Controller, intent: object, compose: object, previous: object
        ) -> Work:
            assert intent == follow.intent and previous == prior
            trace.append("second")
            process.close()
            return job

        monkeypatch.setattr(
            "tools.standing_session.Reader", lambda *args: r.open().reader
        )
        monkeypatch.setattr(Controller, "prepare", next_job)
        jobs = replace(
            scheduler(r),
            receive=Intake(r.monitor, wake),
            record=lambda ev, state: trace.append("closed"),
        )
        for _ in range(2):
            process = Session(jobs, lambda: r.clock, lambda: True)
            process.load(KEY)
            process.run()
            assert process.stopped and not process.failed
        assert trace == ["closed", "second", "second"]
        marker = tmp_path / (job.key + ".verified")
        assert marker.read_text(encoding="ascii") == prior.seal
        marker.write_bytes(pin("different receipt").encode())
        process = Session(jobs, lambda: r.clock, lambda: True)
        process.load(KEY)
        process.run()
        assert process.failed and trace == ["closed", "second", "second"]
    assert not h.issued and r.reads == 4 and original.parent == first.intent.parent
