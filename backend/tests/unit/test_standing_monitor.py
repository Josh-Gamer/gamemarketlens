"""Synthetic combined operator and Owner loop. No network or business trigger."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from sqlalchemy import Connection

from game_market_intel.api.bff_lookup_exchange import result_pin
from game_market_intel.api.bff_search_admission import search_draw
from game_market_intel.api.bff_standing_monitor import (
    Checked,
    Monitor,
    Outcome,
    Pending,
)
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Unsettled

if TYPE_CHECKING:
    from test_standing_audit import Snapshot
    from test_standing_result import _response
    from test_standing_watch import Loop
else:
    from tests.unit.test_standing_audit import Snapshot
    from tests.unit.test_standing_result import _response
    from tests.unit.test_standing_watch import Loop


class Shared:
    def __init__(self, patch: pytest.MonkeyPatch, root: Path) -> None:
        self.loop = h = Loop(patch, root)
        h.view = h.view.model_copy(update={"history": ()})
        item = h.work.item.model_copy(update={"ordinal": 1})
        h.h.raw = item.model_dump_json()
        h.work = replace(
            h.work, item=item, trigger=replace(h.work.trigger, before=h.view.commitment)
        )
        self.seen = 0
        self.fault = ""
        self.output: Outcome | None = None
        self.monitor = Monitor(h.watch, self.owner, lambda work: self.output)

    def run(self) -> Checked | Pending:
        return self.monitor.advance(self.loop.work)

    def start(self) -> None:
        h = self.loop
        h.fault = "lost-ack"
        state = self.run()
        assert isinstance(state, Pending) and state.phase == "offered"
        with authorization_scope(h.h.proof):
            lease = h.h.admit()
            with lease.companion() as current:
                assert current()
        h.closed()
        tail = h.view.history[-1].model_copy(
            update={"ordinal": 1, "wikidata_permits": 1}
        )
        h.view = h.view.model_copy(update={"history": (tail,)})
        state = self.run()
        assert isinstance(state, Pending) and state.phase == "awaiting-result"
        assert not self.seen
        candidates = Snapshot(False).result
        assert isinstance(candidates, tuple)
        result = NameResult.from_matches(_response(*candidates))
        self.output = Outcome(h.h.parent, None, result)

    @contextmanager
    def owner(self) -> Iterator[Connection]:
        self.seen += 1
        s = Snapshot(False)
        h = self.loop
        request = search_draw(h.h.parent)
        op = digest(["provider-draw-v1", h.install.window.pin, str(request)])
        s.draw.request = request
        s.draw.binding = h.work.trigger.intent
        s.draw.operation = op
        s.draw.ends = h.install.ends
        s.draw.deadline = h.install.window.ends
        s.draw.stopped = h.view.stopped
        s.draw.withdrawn = h.view.withdrawn
        s.draw.claimed = h.h.now
        s.draw.expires = h.view.history[0].expires
        s.history[1].cycle = 1
        s.history[1].observation = h.work.observation
        s.history[1].expires = s.draw.expires
        for i, x in enumerate(s.facts):
            x.recorded = x.stamp = h.h.now + timedelta(seconds=i + 1)
            if x.expires is not None:
                x.expires = s.draw.expires
        assert isinstance(s.result, tuple)
        s.facts[8].proof = result_pin(op, s.draw.binding, s.result)
        for call in s.calls:
            call.operation_id = request if call.stage else h.h.parent
            call.request = request if call.stage else None
        if self.fault == "wrong":
            s.facts[8].proof = digest("another projection")
        if self.fault == "missing":
            s.facts.pop(13)
        if self.fault == "charged":
            s.calls.append(s.calls[0])
        if self.fault == "writable":
            s.c.scalar.return_value = False
        draw, history, facts, calls = (MagicMock() for _ in range(4))
        draw.one.return_value = s.draw
        history.all.return_value = s.history[1:]
        facts.all.return_value = s.facts
        calls.all.return_value = s.calls
        s.c.execute.side_effect = [draw, history, facts, calls]
        try:
            yield s.c
        finally:
            s.c.rollback()
            s.c.commit.assert_not_called()
        if self.fault == "moved":
            h.view = h.view.model_copy(update={"withdrawn": True})


def test_no_manual_step_between_draw_and_verified_charge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    session = Shared(monkeypatch, tmp_path)
    session.start()
    h = session.loop
    record = session.run()
    assert isinstance(record, Checked)
    assert record.progress.charged_http == 7 and record.receipt.calls == 5
    assert record.receipt.received == 480 and record.receipt.phases == 15
    assert replace(session.monitor).advance(h.work) == record
    h.view = h.view.model_copy(update={"withdrawn": True, "stopped": True})
    stopped = session.run()
    assert isinstance(stopped, Checked) and stopped.receipt.withdrawn
    assert stopped.seal == record.seal and session.seen == 3
    assert len(h.h.claims) == h.issued == 1
    assert sorted(x.read_text(encoding="ascii") for x in tmp_path.iterdir()) == sorted(
        [record.seal, h.work.proof(h.install)]
    )


@pytest.mark.parametrize(
    "fault",
    ["wrong", "missing", "charged", "writable", "moved", "wrong-lane", "wrong-task"],
)
def test_unconfirmed_result_is_never_a_settlement(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    session = Shared(monkeypatch, tmp_path)
    session.start()
    session.fault = fault
    assert session.output is not None
    if fault == "wrong-lane":
        session.output = replace(session.output, game=2)
    if fault == "wrong-task":
        session.output = replace(session.output, parent=session.loop.install.owner)
    with pytest.raises(Unsettled) as err:
        session.run()
    assert not err.value.args and err.value.__context__ is None
    assert not list(tmp_path.glob("*.settled"))
    assert len(session.loop.h.claims) == session.loop.issued == 1


def test_later_offer_needs_its_own_verified_prior(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    h = Loop(monkeypatch, tmp_path)
    monitor = Monitor(h.watch, MagicMock(), MagicMock())
    with pytest.raises(Unsettled):
        monitor.advance(h.work)
    assert h.issued == 0 and not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "fault", ["", "missing", "other", "released", "withdrawn", "calls", "bytes", "late"]
)
def test_new_cycle_still_requires_original_independent_settlement(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    h = Loop(monkeypatch, tmp_path)
    prior = h.install.window.starts - timedelta(minutes=1)
    previous = tuple(
        row.model_copy(update={"expires": prior}) for row in h.view.history
    )
    h.view = h.view.model_copy(update={"cycle": 2, "history": previous})
    h.install = replace(h.install, cycle=2)
    doc = h.work.item.model_copy(update={"ordinal": 1})
    h.h.raw = doc.model_dump_json()
    t = replace(h.work.trigger, before=h.view.commitment, previous_closed=prior)
    h.work = replace(h.work, item=doc, trigger=t)
    sealed = replace(
        Snapshot(False).run(),
        ordinal=4,
        observation=previous[-1].observation,
        request=t.predecessor,
        proof=t.proof,
        closed=prior,
        stopped=True,
        calls=4,
        received=400,
        reserved=541696,
    )
    if fault == "other":
        sealed = replace(sealed, observation=previous[-2].observation)
    if fault == "released":
        sealed = replace(sealed, proof=digest("other observation"))
    if fault == "withdrawn":
        sealed = replace(sealed, withdrawn=True)
    if fault == "calls":
        sealed = replace(sealed, calls=5)
    if fault == "bytes":
        sealed = replace(sealed, received=sealed.reserved + 1)
    if fault == "late":
        sealed = replace(sealed, closed=prior + timedelta(microseconds=1))
    h.watch = replace(
        h.watch,
        binding=h.install,
        prior_audit=None if fault == "missing" else lambda *_: sealed,
    )
    if fault:
        with pytest.raises(Unsettled):
            h.watch.advance(h.work)
        assert not h.issued and not list(tmp_path.iterdir())
    else:
        status = h.watch.advance(h.work)
        assert status.state == "offered" and status.charged_http == 28 and h.issued == 1
        assert h.watch.advance(h.work) == status
