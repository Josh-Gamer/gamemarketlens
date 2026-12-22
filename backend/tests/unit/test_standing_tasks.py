"""SC134 Operator handoff. Only digest-bound work reaches deployment checks."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.standing_inventory import Unobserved
from tools.standing_tasks import read

if TYPE_CHECKING:
    from test_standing_control import Rig
else:
    from tests.unit.test_standing_control import Rig


def fixture(r: Rig) -> tuple[Installation, MagicMock, dict[str, object]]:
    b = replace(r.monitor.watch.binding, intake=(pin("approval"), pin("addition")))
    db = MagicMock()
    db.exec_driver_sql.return_value.scalar_one.return_value = "on"
    data: dict[str, object] = dict(
        parent=str(r.intent.parent),
        login=r.intent.login,
        lane=r.intent.lane,
        intent=r.intent.intent,
        ordinal=1,
        scope=b.window.permission,
        approval=pin("approval"),
        supplement=pin("addition"),
        submitted=r.clock.isoformat(),
        deadline=min(b.window.ends, r.clock + timedelta(seconds=30)).isoformat(),
        received=None,
        receipt=None,
        observation=None,
    )
    db.scalar.return_value = data
    return b, db, data


@pytest.mark.parametrize(
    "field",
    [
        "ordinal",
        "approval",
        "scope",
        "supplement",
        "lane",
        "extra",
        "received",
        "receipt",
        "observation",
        "deadline",
        "parent",
        "login",
    ],
)
def test_invalid_or_torn_read_stays_private(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    b, db, data = fixture(r)
    task = read(db, b, 1)
    assert task is not None and task.parent == r.intent.parent
    assert task.intent not in repr(task) and task.login not in repr(task)
    data[field] = {
        "ordinal": True,
        "received": r.clock.isoformat(),
        "deadline": r.clock.isoformat(),
        "login": "0" * 64,
    }.get(field, pin("different"))
    with pytest.raises(Unsettled) as error:
        read(db, b, 1)
    assert error.value.__context__ is None
    assert not r.reads and not r.shared.loop.issued


def test_empty_is_distinct_from_wrong_session_or_no_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = Rig(monkeypatch, tmp_path)
    b, db, _ = fixture(r)
    db.scalar.return_value = None
    assert read(db, b, 1) is None
    with pytest.raises(Unsettled):
        read(db, replace(b, intake=None), 1)
    db.exec_driver_sql.return_value.scalar_one.return_value = "off"
    with pytest.raises(Unsettled):
        read(db, b, 1)
    db.scalar.assert_called_once()


@pytest.mark.parametrize("wrong", ["parent", "login", "revoked", "deadline", "ok"])
def test_recheck_before_render(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, wrong: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    b, db, data = fixture(r)
    h = r.shared.loop
    h.view = h.view.model_copy(
        update={"approval": pin("approval"), "supplement": pin("addition")}
    )
    reader = MagicMock()
    reader.return_value.__enter__.return_value = db
    db.scalar.side_effect = lambda query, _: (
        h.view.model_dump(mode="json") if "interval_receipt" in str(query) else data
    )
    watch = replace(r.monitor.watch, binding=b, reader=reader)
    r.monitor = replace(r.monitor, watch=watch)
    r.intent = replace(r.intent, ledger=h.view.commitment)
    control = r.open()
    assert control.next_intent() == r.intent
    if wrong == "ok":
        assert not r.reads
        return
    if wrong == "parent":
        data["parent"] = str(uuid4())
    elif wrong == "login":
        data["login"] = pin("other")
    elif wrong == "revoked":
        r.active = False
    else:
        data["deadline"] = r.clock.isoformat()
    with pytest.raises(Unobserved):
        control.prepare(r.intent, r.compose)
    assert r.reads == 0 and not h.issued


@pytest.mark.parametrize("mode", ["lost", "absent", "parent", "observation", "old"])
def test_receiving_monitor_reconciles_only_the_authenticated_task_after_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    from game_market_intel.api.bff_standing_client_audit import ClientResult
    from game_market_intel.api.bff_standing_monitor import Outcome
    from tools.standing_tasks import receiving_monitor

    rig = Rig(monkeypatch, tmp_path)
    b, db, data = fixture(rig)
    work = replace(rig.shared.loop.work, parent=rig.intent.parent)
    binding = replace(b, client_delivery=True)
    assert work.proof(binding) != work.proof(b)
    reader = MagicMock()
    reader.return_value.__enter__.return_value = db
    watch = replace(rig.monitor.watch, binding=b, reader=reader)
    owner = MagicMock(side_effect=AssertionError)
    with pytest.raises(Unsettled):
        receiving_monitor(watch, owner)
    watch = replace(watch, binding=binding)
    now = rig.clock
    if mode != "absent":
        data.update(
            observation=work.observation,
            receipt=pin("confirmed"),
            received=now.isoformat(),
        )
    with pytest.raises(Unsettled):
        receiving_monitor(watch, owner)
    other = MagicMock()
    monitor = receiving_monitor(watch, owner, other=other)
    if mode in ("parent", "observation"):
        data[mode] = str(uuid4()) if mode == "parent" else pin("wrong")
        with pytest.raises(Unsettled):
            monitor.result(work)
    elif mode == "absent":
        assert monitor.result(work) is None
    elif mode == "old":
        old = Outcome(rig.intent.parent, None, ())
        result = MagicMock(client_receipt=None)
        mocked = MagicMock(return_value=result)
        monkeypatch.setattr("game_market_intel.api.bff_standing_monitor.audit", mocked)
        monkeypatch.setattr(type(monitor), "_cut", MagicMock())
        with pytest.raises(Unsettled):
            replace(monitor, owner=MagicMock())._verify(work, MagicMock(), old)
        mocked.assert_called_once()
        assert not list(tmp_path.glob("*.settled"))
    else:
        for _ in range(2):
            restored = receiving_monitor(watch, owner, other=other)
            assert restored.result(work) == Outcome(
                rig.intent.parent, None, ClientResult(pin("confirmed"), now)
            )
    other.assert_not_called()
    for lane in ("identity", "prepared"):
        item = work.item.model_copy(update={"lane": lane})
        with pytest.raises(Unsettled):
            monitor.result(replace(work, item=item))
        routed = replace(work, item=item, trigger=replace(work.trigger, lane=lane))
        if lane == "identity":
            assert monitor.result(routed) is other.return_value
            other.assert_called_once_with(routed)
        else:
            with pytest.raises(Unsettled):
                monitor.result(routed)
    owner.assert_not_called()
    assert not rig.shared.loop.issued and not rig.reads


@pytest.mark.parametrize("delivered", [False, True])
def test_last_task_requires_recovery_or_ends_without_an_extra_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, delivered: bool
) -> None:
    if TYPE_CHECKING:
        from test_standing_intake import debit
    else:
        from tests.unit.test_standing_intake import debit

    r = Rig(monkeypatch, tmp_path)
    b, _, _ = fixture(r)
    h = r.shared.loop
    last = b.window.turns
    assert last == 8
    rows = tuple(
        debit(2, n, n < last or delivered, "name" if n <= 5 else "profile").model_copy(
            update={"expires": r.clock}
        )
        for n in range(1, last + 1)
    )
    h.view = h.view.model_copy(
        update={
            "approval": pin("approval"),
            "supplement": pin("addition"),
            "history": rows,
        }
    )
    r.monitor = replace(r.monitor, watch=replace(r.monitor.watch, binding=b))
    empty = MagicMock(side_effect=AssertionError)
    monkeypatch.setattr("tools.standing_tasks.read", empty)
    if delivered:
        assert r.open().next_intent() is None
    else:
        with pytest.raises(Unobserved):
            r.open().next_intent()
    empty.assert_not_called()
    assert r.reads == 0


@pytest.mark.parametrize(
    "change", ["observation", "receipt", "parent", "login", "early", "ok"]
)
def test_acknowledgement_matches_owner_and_product(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, change: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    b, db, data = fixture(r)
    reader = MagicMock()
    reader.return_value.__enter__.return_value = db
    watch = replace(r.monitor.watch, binding=b, reader=reader)
    r.monitor = replace(r.monitor, watch=watch)
    work = replace(r.shared.loop.work, parent=r.intent.parent)
    expires = work.item.evidence.manifest.order.deadline
    closed = expires - timedelta(seconds=1)
    data.update(
        observation=work.observation,
        receipt=pin("confirmed"),
        submitted=(closed - timedelta(seconds=2)).isoformat(),
        deadline=expires.isoformat(),
        received=closed.isoformat(),
    )
    state = MagicMock()
    state.receipt.closed = closed
    state.receipt.proof = data["receipt"]
    state.receipt.observation = work.observation
    control = r.open()
    if change == "ok":
        control._task(r.intent, work, state)
    else:
        if change == "early":
            data["received"] = (closed - timedelta(seconds=1)).isoformat()
        elif change == "parent":
            data[change] = str(uuid4())
        else:
            data[change] = pin("other")
        with pytest.raises(Unobserved):
            control._task(r.intent, work, state)
    assert not r.shared.loop.issued and not r.reads
