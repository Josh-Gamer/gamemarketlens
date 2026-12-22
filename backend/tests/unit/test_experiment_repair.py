"""Synthetic fourth-position authorization. No real packet, original or transport."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import uuid4, uuid5

import pytest

from game_market_intel.api.bff_study_config import (
    MANIFEST,
    PIN,
    REGISTRATION,
    RELEASE,
    REPAIR,
    Deployment,
)
from game_market_intel.api.bff_study_host import (
    KEY_ORDER_PROFILE,
    REVISIT_PROFILE,
    _repair_profile,
)
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_repair import InventoryRepair, Repair

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def repair() -> Repair:
    return Repair(
        version="retained-fourth-repair-v1",
        schema_revision="r6rv0174",
        issuer="a" * 40,
        execution="b" * 40,
        manifest=sha256(b"approved").hexdigest(),
        seal="a" * 64,
        inventory="1" * 64,
        anchor="2" * 64,
        request="3" * 64,
        authorization="4" * 64,
        security="5" * 64,
        compatibility="6" * 64,
        readback="7" * 64,
        reserved=2100,
        observed=NOW,
        until=NOW + timedelta(hours=2),
    )


def test_operator_pin_covers_both_versions_and_independent_review() -> None:
    patch = repair()
    env = {
        PIN: patch.key,
        MANIFEST: "approved",
        REGISTRATION: "registered",
        RELEASE: patch.execution,
        REPAIR: patch.model_dump_json(),
    }
    deployment = Deployment.load(env)
    assert deployment and deployment.repair == patch
    assert deployment.manifest_pin == patch.manifest
    for changed in (
        {RELEASE: patch.issuer},
        {RELEASE: "d" * 40},
        {MANIFEST: "changed"},
        {PIN: patch.manifest},
        {REPAIR: env[REPAIR] + " "},
        {REPAIR: env[REPAIR].replace(patch.security, patch.compatibility)},
        {REPAIR: env[REPAIR][:-1] + ',"extend":true}'},
    ):
        assert Deployment.load(env | changed) is None
    del env[REPAIR]
    assert Deployment.load(env) is None


def registration(patch: Repair | InventoryRepair) -> Mock:
    reg = Mock(seal=patch.seal, deployment=patch.issuer)
    reg.order.opens = NOW - timedelta(minutes=2)
    reg.order.closes = patch.until
    reg.targets = (Mock(sample=uuid4()), Mock(sample=uuid4()))
    reg.continuation.ticket = uuid4()
    return reg


def test_retained_revocation_after_decoding_blocks_wire(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.research_reports.quality_pair.experiment_journal import (
        Journal,
    )
    from game_market_intel.research_reports.quality_pair.experiment_progress import (
        Action,
    )
    from game_market_intel.services import experiment_linked_worker as linked

    approval = "b" * 64
    worker, inv, pin = Mock(), Mock(), Mock()
    reg = registration(repair())
    b = worker.bridge
    ticket = worker.ticket
    b.registration = reg
    b.approval.scope.seal = reg.seal
    b.clock.return_value = NOW
    ticket.lane = 1
    ticket.opens = NOW - timedelta(seconds=2)
    ticket.deadline = worker.lease.until = NOW + timedelta(minutes=1)
    ticket.stopped = None
    worker.lease.head = "0" * 64
    ticket.references.return_value = (uuid4(), uuid4(), uuid4())
    mark = Mock(content=b"scope")
    journal = Journal(
        ticket=ticket,
        checkpoints=(Mock(), Mock(), mark),
        steps=(Mock(),),
        head=worker.lease.head,
        references=ticket.references.return_value,
    )
    action = Mock(spec=Action, head=journal.head, kind="reserved", proposal=Mock())
    action.proposal.operation = uuid4()
    action.proposal.sample = reg.targets[0].sample
    action.proposal.position = action.proposal.slot = 4
    observed = Mock(proof=mark.evidence, checksum=sha256(mark.content).hexdigest())
    monkeypatch.setattr(linked, "reviewed", Mock(return_value=observed))
    monkeypatch.setattr(linked, "attempt", Mock(return_value=0))
    active = True

    def dispatch(*args: object, **kwargs: object) -> None:
        def revoked(*args: object) -> str:
            nonlocal active
            active = False
            return approval

        inv.approved.side_effect = revoked
        b.apply.side_effect = lambda *_: active
        check = kwargs["check"]
        assert callable(check)
        check()
        pytest.fail("Revocation during approval read was missed")

    inv.approved.return_value = approval
    monkeypatch.setattr(linked, "dispatch", dispatch)
    with pytest.raises(PermissionError, match="Inactive"):
        linked.perform(
            worker,
            inv,
            Mock(),
            Mock(slices=(Mock(),)),
            journal,
            pin,
            ticket.deadline,
            Mock(),
            Mock(return_value=action),
            Mock(),
        )
    assert not active
    worker.prepare.assert_not_called()


def test_issuer_is_distinct_from_the_current_build() -> None:
    patch = repair()
    reg = registration(patch)
    approval, permit, auth = Mock(), Mock(), Mock()
    bridge = Bridge(
        Mock(),
        reg,
        approval,
        Mock(),
        lambda: patch.execution,
        auth,
        lambda: NOW,
        permit,
        repair=patch,
    )
    bridge.current()
    approval.check.assert_called_once_with(reg, NOW, patch.issuer)
    assert bridge.release() == patch.execution
    for bad in (
        replace(bridge, release=lambda: patch.issuer),
        replace(bridge, clock=lambda: patch.until),
        replace(bridge, repair=patch.model_copy(update={"until": NOW + timedelta(1)})),
        replace(
            bridge, repair=patch.model_copy(update={"until": NOW + timedelta(hours=1)})
        ),
        replace(bridge, clock=lambda: NOW - timedelta(seconds=1)),
        replace(bridge, permit=None),
        replace(bridge, repair=patch.model_copy(update={"seal": "c" * 64})),
        replace(
            bridge, repair=patch.model_copy(update={"security": patch.compatibility})
        ),
    ):
        with pytest.raises(PermissionError):
            bad.current()
    with pytest.raises(ValueError):
        bridge.apply("register", b"new")
    permit.side_effect = PermissionError
    with pytest.raises(PermissionError):
        bridge.current()
    auth.side_effect = PermissionError
    with pytest.raises(PermissionError):
        bridge.apply("seen")
    approval.match.assert_not_called()


def test_repair_requires_the_existing_held_prefix_even_on_following_lanes() -> None:
    patch = repair()
    reg = registration(patch)
    signed = Mock(kind="inventory", position=3, head=patch.inventory)
    held = Mock(
        kind="request",
        position=4,
        prior=signed.head,
        head=patch.anchor,
        checksum=patch.request,
        recorded=NOW,
        evidence="d" * 64,
    )
    posting = Mock(reason="reserve", held_change=patch.reserved)
    row = Mock(
        slot=4,
        operation=uuid5(reg.continuation.ticket, "control-v1/4"),
        sample=reg.targets[0].sample,
        issued=NOW,
        dispatched=None,
        request=held.checksum,
        pin=held.evidence,
        postings=(posting,),
    )
    part = Mock(entries=(Mock(), Mock(), signed, held), records=(row,))
    part.ticket = Mock(lane=1, ticket=reg.continuation.ticket, deadline=patch.until)
    with pytest.raises(PermissionError):
        patch.verify(reg, Mock(slices=()))
    snapshot = Mock(slices=(part,))
    patch.verify(reg, snapshot)
    for obj, key, value in (
        (held, "prior", patch.seal),
        (signed, "head", patch.anchor),
        (held, "head", patch.request),
        (row, "operation", uuid4()),
        (row, "sample", reg.targets[1].sample),
        (row, "request", patch.anchor),
        (row, "dispatched", NOW),
        (row, "issued", patch.until),
        (posting, "held_change", 1),
        (part.ticket, "ticket", uuid4()),
    ):
        original = getattr(obj, key)
        setattr(obj, key, value)
        with pytest.raises(PermissionError):
            patch.verify(reg, snapshot)
        setattr(obj, key, original)
    row.dispatched = NOW + timedelta(seconds=1)
    snapshot.slices = (part, Mock(), Mock())
    patch.verify(reg, snapshot)


def test_only_the_verified_inventory_can_resume_before_inputs() -> None:
    old = repair()
    patch = InventoryRepair.model_validate(
        old.model_dump(exclude={"anchor", "reserved", "request"})
        | {
            "version": "reviewed-inventory-repair-v1",
            "schema_revision": "r6ko0177",
            "product": "8" * 64,
            "checksum": "9" * 64,
        }
    )
    env = {
        PIN: patch.key,
        MANIFEST: "approved",
        REGISTRATION: "unchanged",
        RELEASE: patch.execution,
        REPAIR: patch.model_dump_json(),
    }
    config = Deployment.load(env)
    assert config and config.repair == patch and config.manifest_pin == old.manifest
    assert _repair_profile(patch) == KEY_ORDER_PROFILE
    assert _repair_profile(old) == REVISIT_PROFILE
    for change in (
        {RELEASE: patch.issuer},
        {PIN: old.key},
        {REPAIR: env[REPAIR].replace(patch.schema_revision, old.schema_revision)},
        {REPAIR: env[REPAIR].replace(patch.checksum, patch.product)},
    ):
        assert Deployment.load(env | change) is None
    reg = registration(patch)
    link = reg.continuation
    link.recovery.product = patch.product
    assert patch.current(reg, patch.execution, NOW) == patch.issuer
    with pytest.raises(PermissionError):
        patch.current(reg, patch.execution, patch.until)
    signed = Mock(
        kind="inventory",
        position=3,
        head=patch.inventory,
        checksum=patch.checksum,
        recorded=NOW - timedelta(seconds=1),
    )
    ticket = Mock(
        lane=1,
        ticket=link.ticket,
        opens=reg.order.opens,
        deadline=patch.until,
        stopped=None,
    )
    prefix = (
        Mock(kind="collection", position=0),
        Mock(kind="strategy", position=2),
        signed,
    )
    part = Mock(ticket=ticket, entries=prefix, records=())
    snapshot = Mock(slices=(part,))
    patch.verify(reg, snapshot)
    after = NOW + timedelta(seconds=1)
    inputs = Mock(kind="inputs", position=7, prior=signed.head, recorded=after)
    part.entries = (*prefix, inputs)
    patch.verify(reg, snapshot)
    row = Mock(slot=13, issued=after, sample=reg.targets[0].sample)
    part.records = (row,)
    ticket.stopped = after
    snapshot.slices = (part, Mock())
    assert len(part.entries) == 4
    patch.verify(reg, snapshot)
    for obj, key, value in (
        (reg, "deployment", patch.execution),
        (reg, "seal", patch.inventory),
        (ticket, "ticket", uuid4()),
        (ticket, "stopped", NOW),
        (part, "entries", prefix),
        (signed, "head", patch.product),
        (signed, "checksum", patch.product),
        (signed, "recorded", after),
        (link.recovery, "product", patch.checksum),
        (link, "recovery", None),
        (inputs, "position", 3),
        (inputs, "recorded", NOW),
        (inputs, "prior", patch.product),
        (row, "slot", 12),
        (row, "issued", NOW),
        (row, "sample", reg.targets[1].sample),
    ):
        original = getattr(obj, key)
        setattr(obj, key, value)
        with pytest.raises(PermissionError):
            patch.verify(reg, snapshot)
        setattr(obj, key, original)
