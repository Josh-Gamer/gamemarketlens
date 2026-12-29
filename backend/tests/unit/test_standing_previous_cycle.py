"""Recover a stopped second cycle from two synthetic, sealed checkpoints."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_control import Rig
from test_standing_intake import debit, original
from test_standing_queue import setup

from game_market_intel.api.bff_lookup_host import reviewed_scope_pin
from game_market_intel.api.bff_provider_window import Window
from game_market_intel.api.bff_standing_audit import AuditReceipt, Lane
from game_market_intel.api.bff_standing_lanes import LANES
from game_market_intel.api.bff_standing_monitor import Monitor, Outcome
from game_market_intel.api.bff_standing_name import name_fence, owner_pin
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.api.bff_standing_preview import Preview, PreviewReadback
from game_market_intel.api.bff_standing_selection import Selection
from game_market_intel.api.bff_standing_watch import Work
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_checkpoint import cut_path, save
from tools.standing_control import Verified
from tools.standing_enrolment import Prior
from tools.standing_inventory import Evidence, Unobserved
from tools.standing_queue import receive, record_close
from tools.standing_session import EventTask
from tools.standing_tasks import receiving_monitor


def _binding(original: Installation, window: Window) -> Installation:
    pin = reviewed_scope_pin(
        original.trial,
        original.build,
        original.owner,
        original.origin,
        original.application,
        window.permission,
        original.acceptance,
        original.security,
        original.compatibility,
    )
    window = window.model_copy(update={"pin": pin})
    boot = digest(
        [
            "standing-name-boot-v1",
            name_fence(window),
            window.permission,
            owner_pin(original.build, original.trial, original.owner),
            original.build,
            str(original.trial),
        ]
    )
    binding = replace(original, window=window, boot=boot)
    binding.check()
    return binding


def _product(work: Work) -> Outcome:
    """Synthetic legacy reader, independent of the Operator's delivery row."""
    parent = work.parent
    assert parent is not None and work.item.ordinal == 2
    proof = digest(["received", work.item.ordinal])
    scope, query = digest("scope"), digest("query")
    at = work.trigger.previous_closed
    if work.item.lane == "identity":
        result = Selection(parent, 7, query, proof, 1, scope, at, work.trigger.until, 4)
        return Outcome(parent, 7, result)
    assert work.item.lane == "prepared"
    image = Preview(
        parent,
        work.trigger.predecessor,
        7,
        scope,
        query,
        proof,
        at,
        4,
        digest("wire"),
        3,
        digest("safe"),
        2,
        digest("encoded"),
        "artwork",
    )
    return Outcome(parent, 7, PreviewReadback(image, digest("delivery")))


def _seal(
    rig: Rig,
    data: dict[str, object],
    audit: MagicMock,
    previous: Verified | None,
    preview: MagicMock | None = None,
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
            lane=intent.lane,
            intent=intent.intent,
            predecessor=prior.request,
            proof=prior.proof,
            previous_closed=prior.closed,
        )
        item = draft.item.model_copy(
            update={
                "ordinal": intent.ordinal,
                "lane": intent.lane,
                "purpose": LANES[intent.lane],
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
    row = debit(2, intent.ordinal, True, intent.lane).model_copy(
        update={
            "observation": work.observation,
            "expires": work.item.evidence.manifest.order.deadline,
        }
    )
    loop = rig.shared.loop
    loop.view = loop.view.model_copy(update={"history": (*loop.view.history, row)})
    result = None if intent.lane == "name" else _product(work).projection
    if preview is not None and intent.lane == "prepared":
        preview.return_value = result
    receipt = AuditReceipt(
        intent.lane,
        intent.ordinal,
        work.observation,
        work.trigger.command,
        digest(["received", intent.ordinal]),
        15,
        5 if intent.lane == "prepared" else 4 + (row.wikidata_permits or 0),
        4096,
        948,
        row.http,
        row.bytes,
        rig.clock,
        False,
        False,
        selection=result.seal if isinstance(result, Selection) else None,
        preview=result.download.seal if isinstance(result, PreviewReadback) else None,
        client_receipt=(
            digest(["client", intent.ordinal])
            if watch.binding.requires_client(intent.lane)
            else None
        ),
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


@pytest.mark.parametrize("fault", ["missing", "wrong", "missing-work", "prior-cut"])
def test_recover_checks_first_marker_and_work_before_returning_prior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    _recover(tmp_path, monkeypatch, "name", fault)


@pytest.mark.parametrize("lane", ["identity", "prepared"])
@pytest.mark.parametrize("browser", [False, True])
def test_recover_product_before_companion_cycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lane: Lane, browser: bool
) -> None:
    _recover(tmp_path, monkeypatch, lane, "missing", browser=browser)


def _recover(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lane: Lane,
    fault: str,
    *,
    browser: bool = False,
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
    binding = replace(
        rig.monitor.watch.binding, client_delivery=True, companion_delivery=browser
    )
    if lane == "prepared":
        window = binding.window.model_copy(update={"uses": ("name", "image")})
        binding = _binding(binding, window)
        first["scope"] = binding.window.permission
        rig.target = replace(
            rig.target, scope=binding.window.permission, boot=binding.boot
        )
        rig.plan = replace(rig.plan, target=rig.target)
        item = loop.work.item.model_copy(update={"window": binding.window})
        loop.work = replace(loop.work, item=item)
    second = dict(
        first, lane=lane, ordinal=2, parent=str(uuid4()), intent=digest("second")
    )
    tasks.side_effect = {1: first, 2: second}.__getitem__
    writer = MagicMock(side_effect=AssertionError)
    watch = replace(rig.monitor.watch, binding=binding, writer=writer)
    # Only the database projections are synthetic. Both cycles use the normal
    # monitor, task readback, local checkpoint files and policy checks.
    preview = MagicMock()
    monkeypatch.setattr(
        "game_market_intel.api.bff_standing_preview.read_product_preview", preview
    )

    def receiver(product_reader: MagicMock) -> Monitor:
        owner = MagicMock()
        if not browser:
            return receiving_monitor(watch, owner, other=product_reader)
        conn = owner.return_value.__enter__.return_value
        conn.invalidated = False
        conn.dialect.name = "postgresql"
        conn.scalar.return_value = True
        draw = conn.execute.return_value
        draw.scalar_one.return_value = 7
        draw.one.side_effect = lambda: SimpleNamespace(
            game=7,
            visual_permit=one.work.trigger.command,
            visual_proof=digest("scope"),
            binding=digest("query"),
        )
        return receiving_monitor(watch, owner)

    other = MagicMock(side_effect=_product)
    rig.monitor = receiver(other)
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
    two = _seal(rig, second, audit, one, preview)
    if fault == "prior-cut":
        assert rig.open().advance(two.intent, two.work, one) == two
        path = cut_path(tmp_path, rig.target, 1, "after")
        path.unlink()
        audits = audit.call_count
        with pytest.raises(Unobserved):
            rig.open().advance(two.intent, two.work, one)
        assert audit.call_count == audits and rig.reads == 8 and not path.exists()
        loop.view = loop.view.model_copy(update={"stopped": True})
        audit.return_value = replace(two.result.receipt, stopped=True)
        product = MagicMock(side_effect=rig.monitor.result)
        resumed_monitor = replace(rig.monitor, result=product)
        with pytest.raises(Denied):
            Prior.recover(
                resumed_monitor, rig.target, rig.open().reader.journal(), loop.view
            )
        product.assert_not_called()
        assert audit.call_count == audits and rig.reads == 8 and not path.exists()
        return
    loop.view = stopped = loop.view.model_copy(update={"stopped": True})
    assert stopped.history[:4] == prefix and len(stopped.history) == 6
    assert rig.reads == 8
    audit.return_value = replace(two.result.receipt, stopped=True)
    fetch = MagicMock(side_effect=AssertionError)
    journal = replace(rig.open().reader.journal(), fetch=fetch)
    assert journal.debits() == 4

    # Restart with a fresh reader and no in-memory predecessor.
    reader = MagicMock(side_effect=_product)
    monitor = receiver(reader)
    prior = Prior.recover(monitor, rig.target, journal, stopped)
    assert prior.verified[0] == one and prior.verified[0] is not one
    assert tuple(v.seal for v in prior.verified) == (one.seal, two.seal)
    assert prior.verified[1].result.receipt.stopped
    assert binding.intake is not None
    approval = digest("third cycle")
    following = _binding(
        replace(
            binding,
            cycle=3,
            registration=uuid4(),
            intake=(approval, binding.intake[1]),
            companion_delivery=True,
        ),
        binding.window.model_copy(update={"starts": rig.clock}),
    )
    assert prior.proofs(stopped, following) == (
        ("name", one.intent.key(binding), one.opening, one.closing),
        (lane, two.intent.key(binding), two.opening, two.closing),
    )

    from game_market_intel.storage.postgresql.standing_history import Unsettled

    last = prior.verified[-1]
    receipt = last.result.receipt
    head = stopped.model_copy(
        update={
            "cycle": 3,
            "stopped": False,
            "approval": approval,
            "deadline": following.window.ends,
            "ends": following.ends,
        }
    )
    after = replace(watch, binding=following, prior_audit=lambda *_: receipt)
    if lane == "name":
        reader.assert_not_called()
        assert after._check_prior_cycle(1, head) == receipt
        absent = replace(receipt, client_receipt=None)
        with pytest.raises(Unsettled):
            replace(after, prior_audit=lambda *_: absent)._check_prior_cycle(1, head)
    else:
        assert binding.requires_client(lane) is browser
        assert following.requires_client(lane)
        assert head.history[-1].delivered
        assert (receipt.client_receipt is not None) is browser
        delivery = prior.delivery(stopped, following, head)
        assert delivery.installation == binding and delivery.receipt == receipt
        resumed = replace(after, prior_audit=lambda b, v: prior.delivery(stopped, b, v))
        assert resumed._check_prior_cycle(1, head) == receipt
        # Neither a bare receipt nor the new policy can attest to the old draw.
        with pytest.raises(Unsettled):
            after._check_prior_cycle(1, head)
        swapped = replace(
            delivery, installation=replace(binding, companion_delivery=not browser)
        )
        with pytest.raises(Unsettled):
            replace(after, prior_audit=lambda *_: swapped)._check_prior_cycle(1, head)
        changed = replace(delivery, checked=replace(delivery.checked, parent=uuid4()))
        with pytest.raises(Unsettled):
            replace(after, prior_audit=lambda *_: changed)._check_prior_cycle(1, head)
        with pytest.raises(Denied):
            prior.delivery(stopped, replace(following, origin=uuid4()), head)
        if browser:
            dropped = replace(
                delivery.checked, receipt=replace(receipt, client_receipt=None)
            )
            downgrade = replace(swapped, checked=dropped)
            with pytest.raises(Unsettled):
                replace(after, prior_audit=lambda *_: downgrade)._check_prior_cycle(
                    1, head
                )
        stale = head.model_copy(update={"approval": binding.intake[0]})
        with pytest.raises(Denied):
            prior.delivery(stopped, following, stale)
    # A well-formed client digest still has to match the sealed original.
    forged = replace(receipt, client_receipt=digest("unrelated delivery"))
    wrong = replace(last, result=replace(last.result, receipt=forged))
    with pytest.raises(Denied):
        replace(prior, verified=(one, wrong)).proofs(stopped, following)

    # Missing local evidence stops recovery before a second product read.
    assert preview.call_count == (2 if browser and lane == "prepared" else 0)
    before = (audit.call_count, preview.call_count)
    path = tmp_path / (one.work.key + ".verified")
    if fault == "wrong":
        path.write_bytes(two.seal.encode())
    else:
        if fault == "missing-work":
            path = path.with_suffix(".work")
        path.unlink()
    with pytest.raises(Denied):
        Prior.recover(monitor, rig.target, journal, stopped)
    if lane != "name":
        with pytest.raises(Denied):
            prior.delivery(stopped, following, head)
    if fault == "wrong":
        assert path.read_bytes() == two.seal.encode()
    else:
        assert not path.exists()
    assert loop.view == stopped and journal.debits() == 4
    assert (audit.call_count, preview.call_count) == before
    assert rig.reads == 8 and not loop.issued and not loop.h.claims
    writer.assert_not_called()
    for independent in (other, reader):
        if lane == "name" or browser:
            independent.assert_not_called()
        else:
            independent.assert_called_once_with(two.work)
    fetch.assert_not_called()
