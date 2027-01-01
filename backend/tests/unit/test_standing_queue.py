"""Authenticated task wakeup, loss of process and acceptance by the product.

No service, supplier, credential store or Render endpoint is used.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from functools import partial
from pathlib import Path
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.api.bff_standing_audit import AuditReceipt, Lane
from game_market_intel.api.bff_standing_monitor import Pending
from game_market_intel.api.bff_standing_name import name_fence, owner_pin
from game_market_intel.api.bff_standing_wait import channel
from game_market_intel.api.bff_standing_watch import Progress, Work
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from tools.standing_checkpoint import save
from tools.standing_control import Controller
from tools.standing_inventory import Unobserved
from tools.standing_queue import Idle, receive, wake_name, wake_profile
from tools.standing_session import ClientReceiver, EventTask, Intake, Session

if TYPE_CHECKING:
    import test_standing_name_adapter as samples
    from test_standing_control import Rig
    from test_standing_intake import debit
    from test_standing_inventory import KEY
    from test_standing_session import scheduler
    from test_standing_tasks import fixture
else:
    from tests.unit import test_standing_name_adapter as samples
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


@pytest.mark.parametrize("case", ["closed", "pending", "withdrawn", "other", "marker"])
def test_watch_rechecks_intake_closed_during_current(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    from game_market_intel.storage.postgresql.standing_history import Unsettled

    r = Rig(monkeypatch, tmp_path)
    data, work, _ = setup(r)
    h = r.shared.loop
    binding = r.monitor.watch.binding
    assert binding.intake is not None
    marker = tmp_path / (work.key + ".offer")
    proof = work.proof(binding).encode()
    marker.write_bytes(proof)
    row = debit(2, 1, False, "name").model_copy(
        update={
            "observation": work.observation,
            "expires": work.item.evidence.manifest.order.deadline,
        }
    )
    h.view = initial = h.view.model_copy(update={"history": (row,)})
    assert not row.closed

    def lost_race(*_: object) -> bool:
        # The original task can finish between the first read and this check.
        final = row.model_copy(
            update={
                "delivered": case != "pending",
                "observation": pin("other") if case == "other" else work.observation,
            }
        )
        if final.delivered:
            data.update(
                observation=final.observation,
                received=r.clock.isoformat(),
                receipt=pin("accepted"),
            )
        h.view = initial.model_copy(
            update={"history": (final,), "withdrawn": case == "withdrawn"}
        )
        if case == "marker":
            marker.write_bytes(pin("other marker").encode())
        return False

    current = MagicMock(side_effect=lost_race)
    writer = MagicMock(side_effect=AssertionError)
    watch = replace(r.monitor.watch, current=current, writer=writer)
    try:
        step = watch.advance(work)
    except Unsettled:
        assert case != "closed"
    else:
        if case == "closed":
            assert step == Progress(
                "verify", work.observation, h.view.commitment, *h.view.reserved
            )
        else:
            assert step.state == "stopped"
    current.assert_called_once_with(work.trigger, initial)
    assert h.view.history[-1].closed == (case != "pending")
    assert h.view.withdrawn == (case == "withdrawn")
    writer.assert_not_called()
    expected = pin("other marker").encode() if case == "marker" else proof
    assert marker.read_bytes() == expected
    assert not r.reads and not h.issued and not h.h.claims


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


@pytest.mark.parametrize(
    ("fault", "stage", "reason"),
    [
        ("target", "target", "rejected"),
        ("enter", "reader_enter", "read"),
        ("interval", "interval", "read"),
        ("withdrawn", "history", "rejected"),
        ("invalid-task", "task", "rejected"),
        ("task-code", "task", "unexpected"),
        ("interval-code", "interval", "unexpected"),
        ("query", "task", "read"),
        ("query-and-cleanup", "task", "read"),
        ("exit", "reader_exit", "read"),
        ("intent", "intent", "unexpected"),
        ("checkpoint", "checkpoint", "rejected"),
        ("recheck", "recheck", "rejected"),
    ],
)
def test_receive_keeps_the_first_safe_stage(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    fault: str,
    stage: str,
    reason: str,
) -> None:
    from tools.standing_control import Intent
    from tools.standing_queue import queue_failure

    r = Rig(monkeypatch, tmp_path)
    data, work, task = setup(r)
    reader = r.monitor.watch.reader
    assert isinstance(reader, MagicMock)
    context = reader.return_value
    observed = []

    def close(cls: object, error: BaseException | None, tb: object) -> bool:
        if error is not None:
            observed.append(queue_failure(error))
        if fault in ("exit", "query-and-cleanup"):
            raise OSError("private cleanup")
        return False

    context.__exit__.side_effect = close
    if fault == "target":
        monkeypatch.setattr(Controller, "_target", MagicMock(side_effect=Unobserved()))
    elif fault == "enter":
        context.__enter__.side_effect = TimeoutError("private entry")
    elif fault == "interval":
        context.__enter__.return_value.scalar.side_effect = OSError("private row")
    elif fault == "withdrawn":
        h = r.shared.loop
        h.view = h.view.model_copy(update={"withdrawn": True})
    elif fault == "invalid-task":
        data["ordinal"] = 2
    elif fault == "task-code":
        task.side_effect = RuntimeError("private task error")
    elif fault == "interval-code":
        context.__enter__.return_value.scalar.side_effect = KeyError("private interval")
    elif fault in ("query", "query-and-cleanup"):
        task.side_effect = OSError("private query")
    elif fault == "intent":
        monkeypatch.setattr(Intent, "key", MagicMock(side_effect=KeyError("private")))
    elif fault == "checkpoint":
        (tmp_path / (work.key + ".offer")).write_bytes(b"unconfirmed")
    elif fault == "recheck":
        monkeypatch.setattr(Controller, "next_intent", MagicMock(return_value=None))
    with pytest.raises(Unobserved) as stopped:
        receive(r.open(), None)
    error = stopped.value
    assert type(error) is Unobserved and not error.args and str(error) == ""
    assert error.__cause__ is None and error.__context__ is None
    assert queue_failure(error) == (stage, reason)
    expected = {"_queue_failure": (stage, reason)}
    if fault == "recheck":
        expected["_queue_cause"] = ("task_missing", "Unobserved")
    assert vars(error) == expected
    if stage in ("history", "task", "interval"):
        assert observed == [(stage, reason)]
    # Checkpoints follow the independent pre-GET intent read.
    reads = 0 if stage in ("target", "reader_enter", "interval", "history") else 1
    assert task.call_count == reads + int(stage == "checkpoint")
    assert not r.reads and not r.shared.loop.issued


@pytest.mark.parametrize("fault", ["empty", "query", "checkpoint", "diagnosis"])
def test_session_preserves_receive_reason_without_the_exception(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    from tools.standing_queue import queue_failure
    from tools.standing_session import ReceiverStopped

    r = Rig(monkeypatch, tmp_path)
    _, work, task = setup(r)
    if fault == "empty":
        task.return_value = None
    elif fault == "query":
        task.side_effect = TimeoutError("private row")
    else:
        (tmp_path / (work.key + ".offer")).write_bytes(b"orphan")
        if fault == "diagnosis":
            monkeypatch.setattr(
                "tools.standing_session._receiver_line",
                MagicMock(side_effect=ValueError("private location")),
            )
    jobs = replace(scheduler(r), receive=Intake(r.monitor, lambda stop: False))
    process = Session(jobs, lambda: r.clock, lambda: True)
    process.load(KEY)
    process.run()
    assert process.stopped and not r.reads and not r.shared.loop.issued
    if fault == "empty":
        assert not process.failed and process.first_failure is None
        task.assert_called_once()
        return
    assert process.failed
    stopped = ReceiverStopped(process)
    first = stopped.first_failure
    assert first is not None and first.stage == "receive"
    assert first.reasons == ("Unobserved",)
    expected = ("task", "read") if fault == "query" else ("checkpoint", "rejected")
    assert first.queue == expected == queue_failure(stopped)
    assert (first.line is None) is (fault == "diagnosis")
    assert not str(stopped) and "private" not in repr(first)


def test_receive_ignores_untrusted_labels() -> None:
    from tools.standing_queue import queue_failure

    error = Unobserved("private")
    assert queue_failure(error) is None
    for invalid in (("query text", "read"), ("task", "raw"), ("task", 1)):
        vars(error)["_queue_failure"] = invalid
        assert queue_failure(error) is None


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


def _pending_companion(r: Rig, lane: Lane) -> tuple[dict[str, object], Work, MagicMock]:
    data, work, _ = setup(r)
    h = r.shared.loop
    b = r.monitor.watch.binding
    window = b.window.model_copy(update={"uses": ("name", "identity", "image")})
    boot = pin(
        [
            "standing-name-boot-v1",
            name_fence(window),
            window.permission,
            owner_pin(b.build, b.trial, b.owner),
            b.build,
            str(b.trial),
        ]
    )
    binding = replace(b, boot=boot, window=window)
    writer = MagicMock()
    watch = replace(r.monitor.watch, binding=binding, writer=writer)
    r.monitor = replace(r.monitor, watch=watch)
    r.target = replace(r.target, boot=boot, scope=window.permission)
    r.plan = replace(r.plan, target=r.target)
    r.intent = replace(r.intent, lane=lane)
    data.update(scope=window.permission)
    for forbidden in ("web", "pdf"):
        data.update(lane=forbidden)
        with pytest.raises(Unobserved):
            receive(r.open(), None)
    data.update(lane=lane)
    purpose = "image" if lane == "prepared" else "identity"
    h.work = replace(
        work,
        trigger=replace(work.trigger, lane=lane),
        item=work.item.model_copy(
            update={"lane": lane, "purpose": purpose, "window": window}
        ),
    )

    # Reconstruct a committed offer, then use the real monitor and checkpoint.
    event = receive(r.open(), None)
    assert isinstance(event, EventTask) and event.intent == r.intent
    job = r.open().prepare(
        r.intent, lambda cut: replace(r.compose(cut), parent=r.intent.parent)
    )
    return data, job, writer


@pytest.mark.parametrize("lane", ["identity", "prepared"])
@pytest.mark.parametrize(
    "fault", ["ok", "not-ready", "parent", "receipt", "game", "observation", "lane"]
)
def test_companion_waits_for_the_committed_product_after_restart(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, lane: Lane, fault: str
) -> None:
    from game_market_intel.api.bff_standing_monitor import Outcome
    from game_market_intel.api.bff_standing_preview import Preview, PreviewReadback
    from game_market_intel.api.bff_standing_selection import Selection
    from game_market_intel.storage.postgresql.standing_history import Unsettled
    from tools.standing_tasks import receiving_monitor

    r = Rig(monkeypatch, tmp_path)
    data, work, writer = _pending_companion(r, lane)
    watch = r.monitor.watch
    watch = replace(watch, binding=replace(watch.binding, client_delivery=True))
    parent = r.intent.parent
    game = 7
    projection = pin("projection")
    item = uuid4() if fault == "parent" else parent
    selection = Selection(
        item,
        game,
        pin("query"),
        projection,
        1,
        pin("scope"),
        r.clock,
        r.target.until,
        4,
    )
    picture = PreviewReadback(
        Preview(
            item,
            uuid4(),
            game,
            pin("scope"),
            pin("query"),
            projection,
            r.clock,
            4,
            pin("wire"),
            3,
            pin("safe"),
            2,
            pin("encoded"),
            "artwork",
        ),
        pin("delivery"),
    )
    result = Outcome(
        parent,
        8 if fault == "game" else game,
        selection if (lane == "identity") != (fault == "lane") else picture,
    )
    other = MagicMock(return_value=result)
    owner = MagicMock(side_effect=AssertionError)
    assert receiving_monitor(watch, owner, other=other).result(work) is None
    other.assert_not_called()
    data.update(
        observation=pin("other") if fault == "observation" else work.observation,
        receipt=pin("different") if fault == "receipt" else projection,
        received=r.clock.isoformat(),
    )
    recovered = receiving_monitor(watch, owner, other=other)
    expected_reads = int(fault != "observation")
    if fault == "ok":
        # Each restart must reconcile the product time with the committed task.
        assert recovered.result(work) == result
        data["received"] = (r.clock + timedelta(microseconds=1)).isoformat()
        assert recovered.result(work) == result
        data["received"] = (r.clock - timedelta(microseconds=1)).isoformat()
        with pytest.raises(Unsettled):
            recovered.result(work)
        expected_reads += 2
        if lane == "identity":
            expires = r.clock + timedelta(microseconds=2)
            short = replace(result, projection=replace(selection, expires=expires))
            other.return_value = short
            data["received"] = (expires - timedelta(microseconds=1)).isoformat()
            assert recovered.result(work) == short
            for late in (expires, expires + timedelta(microseconds=1)):
                data["received"] = late.isoformat()
                with pytest.raises(Unsettled):
                    recovered.result(work)
            expected_reads += 3
    elif fault == "not-ready":
        other.return_value = None
        assert recovered.result(work) is None
    else:
        with pytest.raises(Unsettled):
            recovered.result(work)
    assert other.call_count == expected_reads
    assert not list(tmp_path.glob("*.settled"))
    writer.assert_not_called()
    owner.assert_not_called()
    assert not r.shared.loop.issued and r.reads == 2


@pytest.mark.parametrize("lane", ["identity", "prepared"])
def test_reviewed_companion_client_waits_for_both_receipts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, lane: Lane
) -> None:
    from pydantic import TypeAdapter

    from game_market_intel.api.bff_standing_client_audit import (
        ClientPreview,
        ClientResult,
    )
    from game_market_intel.api.bff_standing_monitor import Outcome
    from game_market_intel.api.bff_standing_observer import Installation
    from game_market_intel.api.bff_standing_preview import Preview, PreviewReadback
    from game_market_intel.storage.postgresql.standing_history import Unsettled
    from tools.standing_tasks import receiving_monitor

    r = Rig(monkeypatch, tmp_path)
    data, work, writer = _pending_companion(r, lane)
    old = replace(r.monitor.watch.binding, client_delivery=True)
    binding = replace(old, companion_delivery=True)
    watch = replace(
        r.monitor.watch,
        binding=binding,
        prior_audit=MagicMock(side_effect=AssertionError),
    )
    assert not old.requires_client(lane) and binding.requires_client(lane)
    assert old.needs_product_reader and not binding.needs_product_reader
    assert b"companion_delivery" not in TypeAdapter(Installation).dump_json(old)
    assert work.proof(binding) != work.proof(old)
    with pytest.raises(Unsettled):
        replace(binding, client_delivery=False).check()
    owner, reader = MagicMock(), MagicMock(side_effect=AssertionError)
    with pytest.raises(Unobserved):
        ClientReceiver(watch, owner, reader)
    with pytest.raises(Unsettled):
        receiving_monitor(watch, owner, other=reader)
    monitor = ClientReceiver(watch, owner).monitor
    assert monitor.result(work) is None
    owner.assert_not_called()
    receipt = pin("original projection")
    data.update(
        observation=work.observation, receipt=receipt, received=r.clock.isoformat()
    )
    parent = r.intent.parent
    client = ClientResult(receipt, r.clock)
    conn = owner.return_value.__enter__.return_value
    conn.invalidated = False
    conn.dialect.name = "postgresql"
    conn.scalar.return_value = False
    with pytest.raises(Unsettled):
        monitor.result(work)
    conn.execute.assert_not_called()
    conn.scalar.return_value = True
    recover = MagicMock(side_effect=AssertionError)
    monkeypatch.setattr(
        "game_market_intel.api.bff_standing_preview.read_product_preview", recover
    )
    if lane == "identity":
        conn.execute.return_value.scalar_one.return_value = 1950
        assert monitor.result(work) == Outcome(parent, 1950, client)
        args = conn.execute.call_args.args[1]
        assert args["lane"] == args["purpose"] == "identity"
        assert args["owner"] == binding.owner and args["receipt"] == receipt
        for bad in (None, True, 0, 2**31):
            conn.execute.return_value.scalar_one.return_value = bad
            with pytest.raises(Unsettled):
                monitor.result(work)
        recover.assert_not_called()
    else:
        image = Preview(
            parent,
            uuid4(),
            1950,
            pin("scope"),
            pin("query"),
            receipt,
            r.clock,
            4,
            pin("wire"),
            3,
            pin("safe"),
            2,
            pin("encoded"),
            "cover",
        )
        product = PreviewReadback(image, pin("original delivery"))
        restored = ClientReceiver(watch, owner).monitor
        row = conn.execute.return_value.one
        row.side_effect = ValueError("no matching draw")
        with pytest.raises(Unsettled):
            restored.result(work)
        recover.assert_not_called()
        row.side_effect = None
        row.return_value = MagicMock(
            game=image.game,
            visual_permit=image.permit,
            visual_proof=image.scope,
            binding=image.query,
        )
        recover.side_effect = None
        recover.return_value = product
        assert restored.result(work) == Outcome(
            parent, image.game, ClientPreview(client, product)
        )
        args = conn.execute.call_args.args[1]
        assert args["lane"] == "prepared" and args["purpose"] == "image"
        assert args["owner"] == binding.owner and args["trial"] == binding.trial
        assert args["origin"] == binding.origin and args["app"] == binding.application
        assert args["build"] == binding.build and args["login"] == data["login"]
        assert args["observation"] == work.observation and args["parent"] == parent
        recover.assert_called_once_with(
            conn,
            scope=binding.window.permission,
            ordinal=work.item.ordinal,
            parent=parent,
            projection=receipt,
            received=r.clock,
        )
        for invalid in (
            replace(image, claim=uuid4()),
            replace(image, permit=uuid4()),
            replace(image, game=7),
            replace(image, scope=binding.window.permission),
            replace(image, query=pin("other query")),
            replace(image, projection=pin("other projection")),
        ):
            recover.return_value = replace(product, download=invalid)
            with pytest.raises(Unsettled):
                restored.result(work)
        recover.side_effect = Unsettled()
        with pytest.raises(Unsettled):
            restored.result(work)
    reader.assert_not_called()
    conn.commit.assert_not_called()
    writer.assert_not_called()
    assert not list(tmp_path.glob("*.settled"))


@pytest.mark.parametrize("lane", ["identity", "prepared"])
@pytest.mark.parametrize("mode", ["enabled", "disabled", "withdrawn"])
def test_recovered_companion_offer_only_wakes_the_matching_listener(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, lane: Lane, mode: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    _, job, writer = _pending_companion(r, lane)
    h = r.shared.loop
    binding = r.monitor.watch.binding
    window = binding.window
    event = receive(r.open(), None)
    assert isinstance(event, EventTask)
    save(event, job)
    (tmp_path / (job.key + ".offer")).write_bytes(job.proof(binding).encode())
    claimed = debit(2, 1, False, lane).model_copy(
        update={
            "observation": job.observation,
            "expires": job.item.evidence.manifest.order.deadline,
        }
    )
    offered = claimed.model_copy(
        update={
            "claimed": False,
            "registered": False,
            "closed_stage": False,
            "igdb_reconciled": False,
            "http": 0,
            "bytes": 0,
        }
    )
    h.view = h.view.model_copy(
        update={"history": (offered,), "withdrawn": mode == "withdrawn"}
    )
    intake = Intake(
        r.monitor,
        MagicMock(side_effect=[True, False]),
        notify_names=True,
        notify_profiles=True,
        notify_identity=mode != "disabled" or lane != "identity",
        notify_prepared=mode != "disabled" or lane != "prepared",
    )
    monkeypatch.setattr("tools.standing_session.Reader", lambda *args: r.open().reader)
    jobs = replace(scheduler(r), receive=intake)
    process = Session(jobs, lambda: r.clock, lambda: True)
    process.load(KEY)
    process.run()
    assert process.stopped and process.failed == (mode == "withdrawn")
    if mode == "enabled":
        writer.assert_called_once()
        execute = writer.return_value.__enter__.return_value.execute
        execute.assert_called_once()
        statement, args = execute.call_args.args
        assert str(statement) == "SELECT pg_notify(:signal, '')"
        assert args == {"signal": channel(window.permission, r.intent.parent)}
        # After a claim a restart may reconcile, but cannot offer or wake again.
        h.view = h.view.model_copy(update={"history": (claimed,)})
        intake = replace(intake, wake=lambda _: False)
        process = Session(replace(jobs, receive=intake), lambda: r.clock, lambda: True)
        process.load(KEY)
        process.run()
        assert process.stopped and not process.failed
        writer.assert_called_once()
    else:
        writer.assert_not_called()
    assert r.reads == 2 and not h.issued and not h.h.claims


def _closed_task(r: Rig, tmp_path: Path) -> tuple[Work, AuditReceipt]:
    h = r.shared.loop
    first = receive(r.open(), None)
    assert isinstance(first, EventTask) and first.intent == r.intent
    job = r.open().prepare(
        first.intent, lambda cut: replace(r.compose(cut), parent=r.intent.parent)
    )
    assert r.reads == 2
    save(first, job)
    (tmp_path / (job.key + ".offer")).write_bytes(
        job.proof(r.monitor.watch.binding).encode()
    )
    row = debit(2, 1, True, r.intent.lane).model_copy(
        update={
            "observation": job.observation,
            "expires": job.item.evidence.manifest.order.deadline,
        }
    )
    h.view = h.view.model_copy(update={"history": (row,)})
    proof = pin("accepted")
    ack = AuditReceipt(
        r.intent.lane,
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
    return job, ack


@pytest.mark.parametrize(
    "fault", ["ok", "revoked", "mismatched_product", "unreceived", "exhausted"]
)
def test_restart_closes_first_against_product_then_finds_second(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    from game_market_intel.api.bff_standing_monitor import Outcome
    from tools.standing_control import Verified

    r = Rig(monkeypatch, tmp_path)
    data, original, task = setup(r)
    h = r.shared.loop
    job, ack = _closed_task(r, tmp_path)
    proof = ack.proof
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

        process: Session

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
    assert not h.issued and r.reads == 4 and original.parent == r.intent.parent


def _client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[Rig, ClientReceiver, dict[str, object], MagicMock]:
    monkeypatch.setattr(samples, "Harness", partial(samples.Harness, profile=True))
    r = Rig(monkeypatch, tmp_path)
    data, _, task = setup(r)
    watch = r.monitor.watch
    receiver = ClientReceiver(
        replace(
            watch,
            binding=replace(watch.binding, client_delivery=True),
            prior_audit=MagicMock(side_effect=AssertionError),
            now=lambda: r.clock,
        ),
        MagicMock(),
    )
    r.monitor = receiver.monitor
    return r, receiver, data, task


def _lose_pair(directory: Path, n: int) -> None:
    start = directory / f"{n}.start"
    event = start.read_text("ascii")
    (directory / (event + ".event")).unlink()
    (directory / f"{n}.done").unlink()
    start.unlink()


@pytest.mark.parametrize("fault", ["inventory", "torn", "missing", "foreign"])
def test_client_before_work_reconciles_both_records(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    r, _, _, _ = _client(monkeypatch, tmp_path)

    def prepare() -> Work:
        return r.open().prepare(
            r.intent, lambda cut: replace(r.compose(cut), parent=r.intent.parent)
        )

    first = prepare()
    assert not (tmp_path / (first.key + ".work")).exists()
    assert prepare() == first and r.reads == 2
    (guard,) = tmp_path.glob("*.cut")
    if fault == "inventory":
        _lose_pair(r.plan.directory, 1)
        assert r.open().reader.journal().debits() == 0
    elif fault == "missing":
        guard.unlink()
    else:
        guard.write_bytes(b"" if fault == "torn" else pin("foreign").encode())
    with pytest.raises(Unobserved):
        prepare()
    assert r.reads == 2 and not r.shared.loop.issued


@pytest.mark.parametrize("fault", ["parent", "rollback", "after_seal"])
def test_client_loses_authority_during_final_read_or_publication(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    r, receiver, data, task = _client(monkeypatch, tmp_path)
    job, ack = _closed_task(r, tmp_path)
    data.update(
        observation=job.observation, receipt=ack.proof, received=r.clock.isoformat()
    )
    task.side_effect = lambda n: data if n == 1 else None
    monkeypatch.setattr(
        "game_market_intel.api.bff_standing_monitor.audit",
        MagicMock(return_value=replace(ack, client_receipt=pin("client"))),
    )
    monkeypatch.setattr("tools.standing_session.Reader", lambda *args: r.open().reader)
    jobs = scheduler(r)
    record = MagicMock()
    jobs = replace(
        jobs,
        receive=receiver.intake(jobs.plan),
        compose=MagicMock(side_effect=AssertionError),
        record=record,
    )
    marker = tmp_path / (job.key + ".verified")
    assert isinstance(receiver.watch.reader, MagicMock)
    read = receiver.watch.reader.return_value.__enter__.return_value.scalar
    original = read.side_effect
    final_read = Event()

    def observe(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)
        if r.reads == 4:
            final_read.set()
        return result

    read.side_effect = observe

    def run(restarted: bool) -> bool:
        def alive() -> bool:
            if restarted:
                return True
            if fault == "after_seal":
                return not marker.exists()
            return not final_read.is_set()

        process = Session(jobs, lambda: r.clock, alive)
        process.load(KEY)
        monkeypatch.setattr(process._stop, "wait", lambda _: True)
        process.run()
        return process.failed

    assert run(False) and final_read.is_set()
    assert marker.exists() == (fault == "after_seal")
    record.assert_not_called()
    assert r.reads == 4 and r.open().reader.journal().debits() == 2
    if fault == "rollback":
        _lose_pair(r.plan.directory, 2)
    for _ in range(2):
        assert run(True) == (fault == "rollback")
        assert marker.exists() == (fault != "rollback")
        assert record.call_count == int(fault == "parent")
        assert r.reads == 4 and not r.shared.loop.issued


def test_client_only_wakes_until_expiry_without_deployment_reads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    r, receiver, _, task = _client(monkeypatch, tmp_path)
    jobs = scheduler(r)
    intake = receiver.intake(jobs.plan)
    assert intake.monitor is receiver.monitor
    assert intake.notifier(r.intent) is wake_name
    assert intake.notifier(replace(r.intent, lane="profile")) is wake_profile
    assert intake.notifier(replace(r.intent, lane="identity")) is None
    assert intake.notifier(replace(r.intent, lane="prepared")) is None
    stop = Event()
    stop.set()
    assert not intake.wake(stop)
    task.return_value = None
    sample = MagicMock(side_effect=AssertionError)
    monkeypatch.setattr("tools.standing_render.Reader.sample", sample)
    delays: list[float] = []

    def wait(seconds: float) -> bool:
        delays.append(seconds)
        assert len(delays) <= 2
        r.clock = r.target.until - timedelta(seconds=0.5 if len(delays) == 1 else 0)
        return False

    process = Session(replace(jobs, receive=intake), lambda: r.clock, lambda: True)
    process.load(KEY)
    monkeypatch.setattr(process._stop, "wait", wait)
    process.run()
    assert process.stopped and not process.failed
    assert delays == [2.0, 0.5] and task.call_count == 2
    sample.assert_not_called()
    assert not r.shared.loop.issued
    with pytest.raises(Unobserved):
        receiver.intake(jobs.plan)


def test_client_requires_bound_review_and_independent_reader(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    r, receiver, _, task = _client(monkeypatch, tmp_path)
    watch = receiver.watch
    jobs = scheduler(r)
    with pytest.raises(Unobserved):
        ClientReceiver(watch, watch.reader)
    with pytest.raises(Unobserved):
        ClientReceiver(replace(watch, prior_audit=None), receiver.owner)
    with pytest.raises(Unobserved):
        old = replace(watch.binding, client_delivery=False)
        ClientReceiver(replace(watch, binding=old), receiver.owner)
    with pytest.raises(Unobserved):
        receiver.intake(replace(jobs.plan, target=replace(r.target, boot=pin("other"))))
    intake = receiver.intake(jobs.plan)
    other = replace(receiver.monitor, result=MagicMock())
    for incorrect in (
        replace(jobs, receive=intake, plan=replace(jobs.plan)),
        replace(jobs, receive=replace(intake, monitor=other)),
        replace(jobs, receive=replace(intake, bound=None)),
        replace(jobs, receive=replace(intake, notify_profiles=False)),
        replace(jobs, receive=replace(intake, notify_identity=True)),
        replace(jobs, receive=Intake(receiver.monitor, intake.wake)),
    ):
        assert not Session(incorrect, lambda: r.clock, lambda: True).ready()
    task.assert_not_called()
    assert not r.reads and not r.shared.loop.issued

    # A legacy callback cannot opt out of the authenticated task checkpoint.
    event = EventTask(r.intent, receiver.monitor, None, None)
    prepare = MagicMock(side_effect=AssertionError)
    monkeypatch.setattr(Controller, "prepare", prepare)
    process = Session(
        replace(jobs, receive=lambda _: event), lambda: r.clock, lambda: True
    )
    process.load(KEY)
    process.run()
    assert process.failed
    prepare.assert_not_called()
    task.assert_not_called()
    assert not r.reads and not r.shared.loop.issued


@pytest.mark.parametrize("lane", ["identity", "prepared"])
def test_mixed_client_keeps_separate_companion_verification(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, lane: Lane
) -> None:
    r = Rig(monkeypatch, tmp_path)
    _, _, writer = _pending_companion(r, lane)
    watch = r.monitor.watch
    watch = replace(
        watch,
        binding=replace(watch.binding, client_delivery=True),
        prior_audit=MagicMock(side_effect=AssertionError),
        now=lambda: r.clock,
    )
    owner = MagicMock()
    with pytest.raises(Unobserved):
        ClientReceiver(watch, owner)
    other = MagicMock(side_effect=AssertionError)
    receiver = ClientReceiver(watch, owner, other)
    jobs = scheduler(r)
    intake = receiver.intake(jobs.plan)
    assert intake.notifier(r.intent) is not None
    assert intake.notifier(replace(r.intent, lane="profile")) is None
    process = Session(replace(jobs, receive=intake), lambda: r.clock, lambda: True)
    assert process.ready()
    assert receiver.monitor.result(r.shared.loop.work) is None
    other.assert_not_called()
    owner.assert_not_called()
    writer.assert_not_called()


@pytest.mark.parametrize("lane", ["name", "profile"])
def test_client_restart_requires_receipt_then_rechecks_without_reissue(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, lane: Lane
) -> None:
    r, receiver, data, task = _client(monkeypatch, tmp_path)
    game = MagicMock(return_value=7)
    if lane == "profile":
        work = r.shared.loop.work
        r.shared.loop.work = replace(
            work,
            trigger=replace(work.trigger, lane=lane),
            item=work.item.model_copy(update={"lane": lane, "purpose": lane}),
        )
        r.intent = replace(r.intent, lane=lane)
        data.update(lane=lane)
        monkeypatch.setattr("tools.standing_tasks.audit_session", lambda _: True)
        assert isinstance(receiver.owner, MagicMock)
        owner = receiver.owner.return_value.__enter__.return_value
        owner.execute.return_value.scalar_one = game
    job, ack = _closed_task(r, tmp_path)
    assert receiver.monitor.result(job) is None
    game.assert_not_called()
    data.update(
        observation=job.observation,
        receipt=ack.proof,
        received=r.clock.isoformat(),
    )
    task.side_effect = lambda n: data if n == 1 else None
    audit = MagicMock()
    record = MagicMock()
    monkeypatch.setattr("game_market_intel.api.bff_standing_monitor.audit", audit)
    monkeypatch.setattr("tools.standing_session.Reader", lambda *args: r.open().reader)
    jobs = scheduler(r)
    jobs = replace(
        jobs,
        receive=receiver.intake(jobs.plan),
        compose=MagicMock(side_effect=AssertionError),
        record=record,
    )
    if lane == "profile":
        game.return_value = None
        process = Session(jobs, lambda: r.clock, lambda: True)
        process.load(KEY)
        monkeypatch.setattr(process._stop, "wait", lambda seconds: True)
        process.run()
        assert process.failed and r.reads == 2
        game.assert_called_once()
        audit.assert_not_called()
        assert not (tmp_path / (job.key + ".settled")).exists()
        game.return_value = 7
    for received in (False, True, True):
        audit.return_value = replace(
            ack, client_receipt=pin("client") if received else None
        )
        process = Session(jobs, lambda: r.clock, lambda: True)
        process.load(KEY)
        monkeypatch.setattr(process._stop, "wait", lambda seconds: True)
        process.run()
        assert process.stopped and process.failed is not received
        assert (tmp_path / (job.key + ".verified")).exists() is received
        assert record.call_count == int(received)
        assert r.reads == (4 if received else 2)
    assert not r.shared.loop.issued and audit.call_count == 3
    assert game.call_count == (4 if lane == "profile" else 0)
    expected = 7 if lane == "profile" else None
    assert all(call.args[1].game == expected for call in audit.call_args_list)
