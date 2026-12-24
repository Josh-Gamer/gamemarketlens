"""Recover a stopped second cycle from two synthetic, sealed checkpoints."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_control import Rig
from test_standing_intake import debit, original
from test_standing_queue import setup

from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_watch import Work
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_checkpoint import save
from tools.standing_control import Verified
from tools.standing_enrolment import Prior
from tools.standing_inventory import Evidence
from tools.standing_queue import receive, record_close
from tools.standing_session import EventTask
from tools.standing_tasks import receiving_monitor


def _seal(
    rig: Rig,
    data: dict[str, object],
    audit: MagicMock,
    previous: Verified | None,
) -> Verified:
    control = rig.open()
    event = receive(control, previous)
    assert isinstance(event, EventTask) and event.previous == previous
    rig.intent = intent = event.intent
    watch = rig.monitor.watch

    def compose(cut: Evidence) -> Work:
        draft = replace(rig.compose(cut), parent=intent.parent)
        if previous is None:
            return draft
        prior = previous.result.receipt
        trigger = replace(
            draft.trigger,
            command=uuid4(),
            intent=intent.intent,
            predecessor=prior.request,
            proof=prior.proof,
            previous_closed=prior.closed,
        )
        item = draft.item.model_copy(
            update={
                "ordinal": intent.ordinal,
                "intent": intent.intent,
                "previous": prior.request,
                "result": prior.proof,
            }
        )
        return Work(trigger, item, intent.parent)

    work = save(event, control.prepare(intent, compose, previous))
    # Model the committed offer and task. No call to a business provider.
    (watch.directory / (work.key + ".offer")).write_bytes(
        work.proof(watch.binding).encode()
    )
    row = debit(2, intent.ordinal, True, "name").model_copy(
        update={
            "observation": work.observation,
            "expires": work.item.evidence.manifest.order.deadline,
        }
    )
    loop = rig.shared.loop
    loop.view = loop.view.model_copy(update={"history": (*loop.view.history, row)})
    receipt = AuditReceipt(
        "name",
        intent.ordinal,
        work.observation,
        work.trigger.command,
        digest(["received", intent.ordinal]),
        15,
        4 + (row.wikidata_permits or 0),
        4096,
        948,
        row.http,
        row.bytes,
        rig.clock,
        False,
        False,
        client_receipt=digest(["client", intent.ordinal]),
    )
    audit.return_value = receipt
    data.update(
        observation=work.observation,
        receipt=receipt.proof,
        received=rig.clock.isoformat(),
    )
    state = control.advance(intent, work, previous)
    assert isinstance(state, Verified)
    assert record_close(replace(event, work=work), state)
    return state


@pytest.mark.parametrize("fault", ["missing", "wrong", "missing-work"])
def test_recover_checks_first_marker_and_work_before_returning_prior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    rig = Rig(monkeypatch, tmp_path)
    loop = rig.shared.loop
    start = rig.target.start
    prefix = tuple(
        row.model_copy(update={"expires": start - timedelta(minutes=5 - row.ordinal)})
        for row in original()
    )
    loop.view = loop.view.model_copy(update={"history": prefix})
    first, _, tasks = setup(rig)
    second = dict(first, ordinal=2, parent=str(uuid4()), intent=digest("second"))
    tasks.side_effect = {1: first, 2: second}.__getitem__
    binding = replace(rig.monitor.watch.binding, client_delivery=True)
    writer = MagicMock(side_effect=AssertionError)
    watch = replace(rig.monitor.watch, binding=binding, writer=writer)
    other = MagicMock(side_effect=AssertionError)
    rig.monitor = receiving_monitor(watch, MagicMock(), other=other)
    audit = MagicMock()
    monkeypatch.setattr("game_market_intel.api.bff_standing_monitor.audit", audit)

    tail = prefix[-1]
    trigger = replace(loop.work.trigger, previous_closed=tail.expires)
    loop.work = replace(loop.work, trigger=trigger)
    sealed = AuditReceipt(
        "profile",
        tail.ordinal,
        tail.observation,
        trigger.predecessor,
        trigger.proof,
        15,
        4,
        tail.bytes,
        948,
        tail.http,
        tail.bytes,
        tail.expires,
        True,
        False,
    )
    first_watch = replace(watch, prior_audit=lambda *_: sealed)
    rig.monitor = replace(rig.monitor, watch=first_watch)
    one = _seal(rig, first, audit, None)
    rig.monitor = replace(rig.monitor, watch=watch)
    two = _seal(rig, second, audit, one)
    loop.view = stopped = loop.view.model_copy(update={"stopped": True})
    assert stopped.history[:4] == prefix and len(stopped.history) == 6
    assert rig.reads == 8
    audit.return_value = replace(two.result.receipt, stopped=True)
    fetch = MagicMock(side_effect=AssertionError)
    journal = replace(rig.open().reader.journal(), fetch=fetch)
    assert journal.debits() == 4

    # No callback or in-memory predecessor is supplied after the restart.
    monitor = receiving_monitor(watch, MagicMock(), other=other)
    prior = Prior.recover(monitor, rig.target, journal, stopped)
    assert prior.verified[0] == one and prior.verified[0] is not one
    assert tuple(v.seal for v in prior.verified) == (one.seal, two.seal)
    assert prior.verified[1].result.receipt.stopped
    following = replace(
        binding, cycle=3, window=binding.window.model_copy(update={"starts": rig.clock})
    )
    assert prior.proofs(stopped, following) == (
        ("name", one.intent.key(binding), one.opening, one.closing),
        ("name", two.intent.key(binding), two.opening, two.closing),
    )

    from game_market_intel.storage.postgresql.standing_history import Unsettled

    last = prior.verified[-1]
    receipt = last.result.receipt
    after = replace(watch, binding=following, prior_audit=lambda *_: receipt)
    head = stopped.model_copy(update={"cycle": 3, "stopped": False})
    assert after._check_prior_cycle(1, head) == receipt
    absent = replace(receipt, client_receipt=None)
    with pytest.raises(Unsettled):
        replace(after, prior_audit=lambda *_: absent)._check_prior_cycle(1, head)
    # A well-formed client digest still has to match the sealed original.
    forged = replace(receipt, client_receipt=digest("unrelated delivery"))
    wrong = replace(last, result=replace(last.result, receipt=forged))
    with pytest.raises(Denied):
        replace(prior, verified=(one, wrong)).proofs(stopped, following)

    # A later .work file cannot replace a missing first checkpoint or seal.
    path = tmp_path / (one.work.key + ".verified")
    if fault == "wrong":
        path.write_bytes(two.seal.encode())
    else:
        if fault == "missing-work":
            path = path.with_suffix(".work")
        path.unlink()
    with pytest.raises(Denied):
        Prior.recover(monitor, rig.target, journal, stopped)
    if fault == "wrong":
        assert path.read_bytes() == two.seal.encode()
    else:
        assert not path.exists()
    assert loop.view == stopped and journal.debits() == 4
    assert rig.reads == 8 and not loop.issued and not loop.h.claims
    writer.assert_not_called()
    other.assert_not_called()
    fetch.assert_not_called()
