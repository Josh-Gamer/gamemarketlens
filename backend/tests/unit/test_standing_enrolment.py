"""Cycle-two admission with synthetic deployment evidence and no credentials."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_extension import _LATER, _SECOND, _cycle, _plan, _row
from test_standing_followon import _record
from test_standing_inventory import T, provision

from game_market_intel.api.bff_lookup_host import reviewed_scope_pin
from game_market_intel.api.bff_provider_window import Window
from game_market_intel.api.bff_standing_name import name_fence, owner_pin
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.storage.postgresql.standing_history import Interval
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_enrolment import Admission
from tools.standing_followon import FollowOn
from tools.standing_inventory import Inventory, Startup


@pytest.fixture
def journal(tmp_path: Path) -> Iterator[Inventory]:
    fetch = MagicMock(side_effect=AssertionError("Admission must stay offline."))
    empty = replace(provision(tmp_path), now=lambda: _LATER, fetch=fetch)
    yield empty
    fetch.assert_not_called()
    assert empty.debits() == 0


def _candidate(
    *,
    foreign_owner: bool = False,
    foreign_scope: bool = False,
    foreign_trial: bool = False,
    post_cutoff: bool = False,
) -> Admission:
    template = _plan()
    first = replace(template.amendment, decision=T.decision)
    plan = replace(template, amendment=first, supplement=first.pin)
    view = _cycle(plan, 2)
    now = plan.until_at + timedelta(hours=1) if post_cutoff else _LATER
    window = Window(
        pin=digest("scope pin"),
        authorization=first.decision,
        starts=now - timedelta(seconds=30),
        ends=now + (view.deadline - _LATER),
        purpose="product",
        uses=("name", "profile"),
        identities=(),
        turns=2,
        period_seconds=600,
    )
    trial = uuid4() if foreign_trial else plan.trial
    owner = uuid4() if foreign_owner else first.owner
    origin = plan.origin
    security = digest("cycle security")
    compatibility = digest("cycle compatibility")
    acceptance = digest("cycle acceptance")
    pin = reviewed_scope_pin(
        trial,
        T.build,
        owner,
        uuid4() if foreign_scope else origin,
        first.application,
        window.permission,
        acceptance,
        security,
        compatibility,
    )
    window = window.model_copy(update={"pin": pin})
    boot = digest(
        [
            "standing-name-boot-v1",
            name_fence(window),
            window.permission,
            owner_pin(T.build, trial, owner),
            T.build,
            str(trial),
        ]
    )
    binding = Installation(
        window=window,
        registration=uuid4(),
        trial=trial,
        owner=owner,
        origin=origin,
        cycle=view.cycle,
        ends=plan.until_at + timedelta(days=14) if post_cutoff else plan.until_at,
        application=first.application,
        build=T.build,
        security=security,
        compatibility=compatibility,
        acceptance=acceptance,
        study=first.study,
        gap=first.gap,
        boot=boot,
        intake=(_SECOND, first.pin),
        client_delivery=True,
    )
    target = replace(
        T,
        scope=window.permission,
        boot=boot,
        start=window.starts,
        until=window.ends,
        created=Startup(window.starts, now, digest("boot proof")),
    )
    binding.check()
    target.check(now)
    admission = Admission(plan, _row(plan), binding, target)
    if post_cutoff:
        return _continued(admission, first.previous, new_ceiling=True)
    return admission


def _continued(
    item: Admission, at_install: Interval, *, new_ceiling: bool = False
) -> Admission:
    approved = _LATER - timedelta(seconds=45 if at_install.cycle == 1 else 15)
    until = item.renewal.until_at + timedelta(hours=336)
    plan = FollowOn(
        item.plan,
        item.renewal,
        at_install,
        approved,
        until,
        until if new_ceiling else item.plan.ceiling,
        digest("further approval"),
        digest("further security"),
        digest("further compatibility"),
    )
    return replace(
        item,
        binding=replace(item.binding, ends=plan.until_at),
        followon=(plan, _record(plan)),
    )


def test_admission_rechecks_both_rows_and_rejects_old_pins(journal: Inventory) -> None:
    old = _candidate()
    first = old.plan.amendment.previous
    item = _continued(old, first)
    reviewed = item.pin()
    assert reviewed != old.pin()
    assert item.check(first, journal, reviewed, _LATER) == 68
    assert item.renewal == old.renewal
    opening = _cycle(item.plan, 2).model_copy(update={"ends": item.binding.ends})
    assert not replace(item).activity(first, opening, opening, reviewed, _LATER)
    assert item.followon is not None
    plan, record = item.followon
    for bad in (
        old,
        replace(item, followon=None),
        replace(item, binding=old.binding),
        replace(item, renewal=replace(old.renewal, evidence=digest("swapped receipt"))),
        replace(item, followon=(plan, replace(record, ceiling=plan.until_at))),
    ):
        with pytest.raises(Denied):
            bad.check(first, journal, reviewed, _LATER)
    with pytest.raises(Denied):
        item.check(first, journal, old.pin(), _LATER)
    with pytest.raises(Denied):
        item.check(first, journal, reviewed, item.target.until)


def _reject(item: Admission, journal: Inventory) -> None:
    reviewed = item.pin()
    with pytest.raises(Denied):
        item.check(item.plan.amendment.previous, journal, reviewed, _LATER)


def test_admission_rechecks_without_gets_or_new_debits(journal: Inventory) -> None:
    item = _candidate()
    previous = item.plan.amendment.previous
    original = previous.commitment
    reviewed = item.pin()
    assert item.check(previous, journal, reviewed, _LATER) == 68
    assert replace(item).check(previous, replace(journal), reviewed, _LATER) == 68
    assert previous.commitment == original
    with pytest.raises(Denied):
        item.check(previous, journal, reviewed, item.target.until)
    for changed in (
        previous.model_copy(update={"withdrawn": True}),
        previous.model_copy(update={"stopped": False}),
        previous.model_copy(update={"history": previous.history[:-1]}),
    ):
        with pytest.raises(Denied):
            item.check(changed, journal, reviewed, _LATER)


def test_live_activity_is_distinct_from_empty_admission(journal: Inventory) -> None:
    from test_standing_extension import _charge
    from test_standing_intake import debit

    item = _candidate()
    first = item.plan.amendment.previous
    reviewed = item.pin()
    opening = _cycle(item.plan, 2)
    assert item.check(first, journal, reviewed, _LATER) == 68
    assert not item.activity(first, opening, opening, reviewed, _LATER)
    profile = _charge()
    name = debit(2, 2, True, "name").model_copy(update={"expires": profile.expires})
    current = _cycle(item.plan, 2, profile, name)
    assert first.ends < _LATER < current.deadline
    with pytest.raises(Denied):
        item._compare(first, current, _LATER)
    # Process restart with separately retained cuts. No admission or transport.
    for entry in (name.model_copy(update={"delivered": False}), name):
        cut = _cycle(item.plan, 2, profile, entry)
        reopened = replace(item, renewal=replace(item.renewal))
        assert reopened.activity(first, opening, cut, reviewed, _LATER) == (
            profile,
            entry,
        )
    assert current.reserved == (33, 8755200)
    assert first.reserved == (22, 5836800)
    assert item.plan.amendment.remainder() == ((83, 42151936), (21, 5819392))


def test_live_third_cycle_requires_the_sealed_previous_result(tmp_path: Path) -> None:
    from test_standing_extension import _THIRD, _charge

    from tools.standing_enrolment import Prior

    item = _candidate()
    b = item.binding
    second = _cycle(item.plan, 2).model_copy(update={"stopped": True})
    monitor = MagicMock()
    monitor.watch.binding = b
    monitor.watch.directory = tmp_path
    prior = Prior(monitor, item.target, ())
    opening = _cycle(item.plan, 3)
    w = b.window.model_copy(update={"starts": _LATER, "ends": opening.deadline})
    pin = reviewed_scope_pin(
        b.trial,
        b.build,
        b.owner,
        b.origin,
        b.application,
        w.permission,
        b.acceptance,
        b.security,
        b.compatibility,
    )
    w = w.model_copy(update={"pin": pin})
    boot = digest(
        [
            "standing-name-boot-v1",
            name_fence(w),
            w.permission,
            owner_pin(b.build, b.trial, b.owner),
            b.build,
            str(b.trial),
        ]
    )
    third = replace(
        b,
        cycle=3,
        registration=uuid4(),
        intake=(_THIRD, item.plan.supplement),
        window=w,
        boot=boot,
    )
    target = replace(
        item.target,
        cycle=3,
        start=w.starts,
        until=w.ends,
        scope=w.permission,
        boot=boot,
    )
    live = replace(item, binding=third, target=target, prior=prior)
    reviewed = live.pin()
    assert not live.activity(second, opening, opening, reviewed, _LATER)
    # The stopped second can have been issued either before or after renewal.
    for latest in (second, item.plan.amendment.previous):
        renewed = _continued(live, latest)
        end = renewed.binding.ends
        previous_end = b.ends if latest.cycle == 2 else end
        previous = second.model_copy(update={"ends": previous_end})
        previous_watch = MagicMock()
        previous_watch.watch.binding = replace(b, ends=previous_end)
        previous_watch.watch.directory = tmp_path
        saved = replace(prior, monitor=previous_watch)
        renewed = replace(renewed, prior=saved)
        current = opening.model_copy(update={"ends": end})
        seal = renewed.pin()
        assert not renewed.activity(previous, current, current, seal, _LATER)
        swapped_end = end if latest.cycle == 2 else b.ends
        swapped = previous.model_copy(update={"ends": swapped_end})
        with pytest.raises(Denied):
            renewed.activity(swapped, current, current, seal, _LATER)
    # An empty second cycle still needs the original independent first audit.
    from tools.standing_schedule import Cycle

    watch = MagicMock(binding=third)
    watch.now.return_value = _LATER
    schedule = Cycle(live, reviewed, second, opening, watch, MagicMock())
    assert schedule.predecessor(third, opening) is watch.prior_audit.return_value
    watch.prior_audit.assert_called_once_with(third, opening)
    # Even three matching cuts cannot invent an unsealed second-cycle job.
    wrong = _charge().model_copy(update={"expires": _LATER - timedelta(seconds=1)})
    entries = (*second.history, wrong)
    forged = second.model_copy(update={"history": entries})
    shifted = opening.model_copy(update={"history": entries})
    live._compare(forged, shifted, _LATER)
    with pytest.raises(Denied):
        live.activity(forged, shifted, shifted, reviewed, _LATER)
    with pytest.raises(Denied):
        live.activity(
            second.model_copy(update={"deadline": _LATER}),
            opening,
            opening,
            reviewed,
            _LATER,
        )

    # A journal restored to zero cannot erase a draw before the first offer.
    from tools.standing_checkpoint import cut_path

    path = cut_path(tmp_path, item.target, 1, "before")
    path.write_bytes(digest("unmatched").encode())
    with pytest.raises(Denied):
        live.activity(second, opening, opening, reviewed, _LATER)
    with pytest.raises(Denied):
        prior.proofs(second, third)


def test_live_activity_rejects_drift_and_pending_predecessors() -> None:
    from test_standing_extension import _charge
    from test_standing_intake import debit

    item = _candidate()
    first = item.plan.amendment.previous
    reviewed = item.pin()
    opening = _cycle(item.plan, 2)
    row = _charge()
    cut = _cycle(item.plan, 2, row)
    second = debit(2, 2, True, "name").model_copy(update={"expires": row.expires})
    third = second.model_copy(update={"ordinal": 3, "observation": digest("extra")})
    for invalid in (
        cut.model_copy(update={"stopped": True}),
        cut.model_copy(update={"withdrawn": True}),
        cut.model_copy(update={"approval": digest("changed")}),
        cut.model_copy(update={"history": (*first.history[:-1], row)}),
        cut.model_copy(update={"history": (*first.history, row, row)}),
        cut.model_copy(update={"history": (*first.history, row, second, third)}),
        _cycle(item.plan, 2, row.model_copy(update={"expires": item.target.start})),
        _cycle(item.plan, 2, row.model_copy(update={"delivered": False}), second),
        _cycle(item.plan, 2, row, second.model_copy(update={"search_failed": True})),
        _cycle(
            item.plan,
            2,
            debit(2, 1, True, "identity").model_copy(update={"expires": row.expires}),
        ),
    ):
        with pytest.raises(Denied):
            item.activity(first, opening, invalid, reviewed, _LATER)
    with pytest.raises(Denied):
        item.activity(first, cut, cut, reviewed, _LATER)
    with pytest.raises(Denied):
        item.activity(first, opening, cut, reviewed, cut.deadline)
    with pytest.raises(Denied):
        item.activity(first, opening, cut, digest("other"), _LATER)
    changed = replace(item, renewal=replace(item.renewal, evidence=digest("foreign")))
    with pytest.raises(Denied):
        changed.activity(first, opening, cut, reviewed, _LATER)


def test_review_binds_the_cycle_approval_and_deployment(journal: Inventory) -> None:
    item = _candidate()
    reviewed = item.pin()
    new = digest("another approval")
    changed = replace(item.binding, intake=(new, item.plan.supplement))
    changed.check()
    for other in (
        replace(item, binding=changed),
        replace(item, target=replace(item.target, deployment="dep-other1234")),
        replace(item, binding=replace(item.binding, registration=uuid4())),
    ):
        assert other.pin() != reviewed
        with pytest.raises(Denied):
            other.check(item.plan.amendment.previous, journal, reviewed, _LATER)


def test_wrong_scope_rejected_even_after_rebinding_boot_and_target(
    journal: Inventory,
) -> None:
    # Boot, target and independent admission pin all incorporate the wrong
    # origin. A real draw would recompute the scope using the registered one.
    item = _candidate(foreign_scope=True)
    assert item.target.boot == item.binding.boot
    assert item.target.scope == item.binding.window.permission
    _reject(item, journal)


def test_owner_and_chain_with_consistent_boot_and_target(journal: Inventory) -> None:
    # The other owner's boot and target agree with each other.
    _reject(_candidate(foreign_owner=True), journal)
    _reject(_candidate(foreign_trial=True), journal)
    item = _candidate()
    b = item.binding
    other = digest("different chain")
    for closed in (
        replace(b, client_delivery=False),
        replace(b, client_delivery=False, intake=None),
    ):
        closed.check()
        refused = replace(item, binding=closed)
        with pytest.raises(Denied):
            refused.pin()
        with pytest.raises(Denied):
            refused.check(item.plan.amendment.previous, journal, item.pin(), _LATER)
    for changed in (
        replace(b, application=other),
        replace(b, study=other),
        replace(b, gap=other),
        replace(b, intake=(_SECOND, other)),
        replace(b, ends=b.ends - timedelta(seconds=1)),
    ):
        changed.check()
        _reject(replace(item, binding=changed), journal)
    # Leave the current deployment and journal in agreement, but substitute
    # another original decision and its otherwise valid amendment and receipt.
    prior = replace(item.plan.amendment, decision=other)
    plan = replace(item.plan, amendment=prior, supplement=prior.pin)
    update = replace(b, intake=(_SECOND, prior.pin))
    update.check()
    _reject(replace(item, plan=plan, renewal=_row(plan), binding=update), journal)
    _reject(replace(item, renewal=replace(item.renewal, evidence=other)), journal)


def test_target_and_local_inventory_must_match_this_cycle(journal: Inventory) -> None:
    item = _candidate()
    t = item.target
    other = digest("other")
    for target in (
        replace(t, cycle=3),
        replace(t, decision=other),
        replace(t, scope=other),
        replace(t, build="b" * 40),
        replace(t, boot=other),
        replace(t, start=t.start - timedelta(seconds=1)),
        replace(t, until=t.until + timedelta(seconds=1)),
    ):
        target.check(_LATER)
        refused = replace(item, target=target)
        with pytest.raises(Denied):
            refused.pin()
        with pytest.raises(Denied):
            refused.check(item.plan.amendment.previous, journal, item.pin(), _LATER)
    _reject(replace(item, target=replace(t, service="srv-other1234")), journal)
    for wrong in (
        replace(journal, decision=other),
        replace(journal, service="srv-other1234"),
        replace(journal, directory=journal.directory / "not-provisioned"),
    ):
        _reject(item, wrong)  # Prior checks never read the network.


def test_third_cycle_checks_both_receipts_and_the_original_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_standing_control import Rig
    from test_standing_intake import debit
    from test_standing_queue import setup

    from game_market_intel.api.bff_standing_audit import AuditReceipt
    from game_market_intel.api.bff_standing_monitor import Outcome
    from tools.standing_checkpoint import cut_path, save
    from tools.standing_control import Verified
    from tools.standing_enrolment import Prior
    from tools.standing_queue import receive, record_close
    from tools.standing_session import EventTask

    r = Rig(monkeypatch, tmp_path)
    data, _, _ = setup(r)
    b = replace(r.monitor.watch.binding, client_delivery=True)
    r.monitor = replace(r.monitor, watch=replace(r.monitor.watch, binding=b))
    h = r.shared.loop
    first = receive(r.open(), None)
    assert isinstance(first, EventTask)
    work = r.open().prepare(
        first.intent, lambda cut: replace(r.compose(cut), parent=r.intent.parent)
    )
    save(first, work)
    (tmp_path / (work.key + ".offer")).write_bytes(work.proof(b).encode())
    row = debit(2, 1, True, "name").model_copy(
        update={
            "observation": work.observation,
            "expires": work.item.evidence.manifest.order.deadline,
        }
    )
    h.view = h.view.model_copy(update={"history": (row,)})
    ack = AuditReceipt(
        "name",
        1,
        work.observation,
        work.trigger.command,
        digest("received"),
        15,
        4,
        4096,
        948,
        row.http,
        row.bytes,
        r.clock,
        False,
        False,
        client_receipt=digest("client receipt"),
    )
    data.update(
        observation=work.observation,
        receipt=ack.proof,
        received=r.clock.isoformat(),
    )
    monkeypatch.setattr(
        "game_market_intel.api.bff_standing_monitor.audit", MagicMock(return_value=ack)
    )
    r.monitor = replace(
        r.monitor,
        owner=MagicMock(),
        result=lambda _: Outcome(r.intent.parent, None, MagicMock()),
    )
    state = r.open().advance(first.intent, work)
    assert isinstance(state, Verified)
    assert record_close(replace(first, work=work), state)
    stopped = h.view.model_copy(update={"stopped": True})
    prior = Prior(r.monitor, r.target, (state,))
    window = b.window.model_copy(update={"starts": r.clock})
    following = replace(b, cycle=3, window=window)
    proofs = prior.proofs(stopped, following)
    target = replace(
        r.target,
        cycle=3,
        start=r.clock,
        boot=digest("following boot"),
        scope=following.window.permission,
    )
    journal = r.open().reader.journal()
    remaining = journal.preflight(
        target, r.clock, previous=r.target, verified=proofs, planned=16
    )
    assert remaining == 64

    # The process and callback can disappear with no later work item to
    # retain this Verified. Reopen the last sealed work strictly read-only.
    h.view = stopped
    owner_cut = MagicMock(return_value=replace(ack, stopped=True))
    monkeypatch.setattr("game_market_intel.api.bff_standing_monitor.audit", owner_cut)
    recovered = Prior.recover(replace(r.monitor), r.target, journal, stopped)
    assert recovered.verified[0].seal == state.seal
    assert recovered.proofs(stopped, following) == proofs
    owner_cut.return_value = replace(ack, stopped=True, withdrawn=True)
    with pytest.raises(Denied):
        Prior.recover(r.monitor, r.target, journal, stopped)
    owner_cut.return_value = replace(ack, stopped=True)
    withdrawn = stopped.model_copy(update={"withdrawn": True})
    with pytest.raises(Denied):
        Prior.recover(r.monitor, r.target, journal, withdrawn)
    unused = row.model_copy(
        update={
            "http": 0,
            "bytes": 0,
            "claimed": False,
            "registered": False,
            "closed_stage": False,
            "igdb_reconciled": False,
            "delivered": False,
            "expires": r.clock - timedelta(seconds=1),
            "search_settled": None,
            "search_failed": None,
            "wikidata_permits": None,
        }
    )
    # An expired, unclaimed offer is still missing its deployment pair.
    with pytest.raises(Denied):
        replace(prior, verified=()).proofs(
            stopped.model_copy(update={"history": (unused,)}), following
        )
    wrong = replace(state.result.progress, ledger=digest("foreign history"))
    bad = replace(state, result=replace(state.result, progress=wrong))
    with pytest.raises(Denied):
        replace(prior, verified=(bad,)).proofs(stopped, following)
    # The next slot can consume a deployment pair before the offer exists.
    assert b.window.turns >= 2
    orphan = cut_path(tmp_path, r.target, 2, "before")
    orphan.write_bytes(digest("unmatched").encode())
    with pytest.raises(Denied):
        prior.proofs(stopped, following)
    with pytest.raises(Denied):
        Prior.recover(r.monitor, r.target, journal, stopped)
    orphan.unlink()
    assert prior.proofs(stopped, following) == proofs
    (tmp_path / (work.key + ".verified")).write_bytes(digest("wrong").encode())
    with pytest.raises(Denied):
        prior.proofs(stopped, following)
    with pytest.raises(Denied):
        Prior.recover(r.monitor, r.target, journal, stopped)
    assert r.reads == 4 and not h.issued
