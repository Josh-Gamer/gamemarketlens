"""SC172 enrollment, receipt and Worker binding with synthetic books only."""

from __future__ import annotations

import json
from contextlib import nullcontext
from dataclasses import replace
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import uuid4, uuid5

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
)
from game_market_intel.services import experiment_panel_admission as admission
from game_market_intel.services import experiment_panel_queue
from game_market_intel.services.experiment_panel_gate import PanelGate
from game_market_intel.services.experiment_panel_runtime import PanelGrant, PanelRuntime
from game_market_intel.services.experiment_panel_wire import BlindResponses
from game_market_intel.services.experiment_panel_worker import Result
from game_market_intel.services.experiment_sequence import Slice, Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_supervisor import Client

if TYPE_CHECKING:
    import test_experiment_panel_risk as risk
    from test_experiment_panel_admission import _rows
    from test_experiment_panel_queue import _Panel
    from test_experiment_panel_runtime import _grant, _registration, _with_receipt
    from test_experiment_progress import POLICY
else:
    from tests.unit import test_experiment_panel_risk as risk
    from tests.unit.test_experiment_panel_admission import _rows
    from tests.unit.test_experiment_panel_queue import _Panel
    from tests.unit.test_experiment_panel_runtime import (
        _grant,
        _registration,
        _with_receipt,
    )
    from tests.unit.test_experiment_progress import POLICY


def _public() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072).public_key()
    return key.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    ).hex()


@pytest.fixture(scope="module")
def keys() -> tuple[str, str]:
    return _public(), _public()


def _versions(job: _Panel, public: str) -> tuple[PanelGrant, PanelGrant]:
    old = _grant(job).model_copy(
        update=dict(version="independent-panel-v6d", execution=digest("prior draw"))
    )
    new = old.model_copy(
        update=dict(
            version="independent-panel-v6e",
            execution=digest("next draw"),
            audit_public=public,
        )
    )
    return _with_receipt(old), _with_receipt(new)


def test_renewal_execution_and_receipt_pins(keys: tuple[str, str]) -> None:
    job = _Panel(linked=CHOICE)
    packet = _registration(job)
    old, new = _versions(job, keys[0])
    for grant, header in (
        (old, ["panel-execution-v1", old.version, old.execution]),
        (new, ["panel-execution-v2", new.version, new.execution, keys[0]]),
    ):
        wire = grant.model_dump_json()
        assert ("audit_public" in json.loads(wire)) == grant.renewed
        assert PanelGrant.model_validate_json(wire).model_dump_json() == wire
        assert keys[0] not in repr(grant)
        scope = digest(
            [
                header,
                str(grant.owner),
                str(grant.trial),
                grant.release,
                grant.approval,
                CHOICE,
                grant.ledger,
                {"predecessor": json.loads(wire)["predecessor"]},
                [
                    [lane.head, lane.case, lane.signature, lane.closed.isoformat()]
                    for lane in grant.lanes
                ],
                blind_wire.SDK_VERSION,
                blind_wire.POLICY.limit,
            ]
        )
        receipt = grant.receipt
        assert receipt and scope == receipt.scope == grant.preview_scope()
        fields = [
            scope,
            receipt.preview_seal,
            receipt.event_digest,
            grant.seal,
            str(grant.ticket),
            grant.history,
            grant.projection,
        ]
        assert receipt.binding == digest(["panel-replacement-v1", *fields])
        assert grant.queue(packet, job.release) == job.queue
        for i in range(len(fields)):
            changed = fields.copy()
            changed[i] = digest("other authorization")
            wrong = receipt.model_copy(
                update=dict(binding=digest(["panel-replacement-v1", *changed]))
            )
            with pytest.raises(PermissionError):
                grant.model_copy(update=dict(receipt=wrong)).queue(packet, job.release)

    assert old.blocks and not old.renewed and old.audit_public is None
    assert new.blocks and new.renewed and not new.inline and new.receipt
    preview = new.model_copy(
        update=dict(
            preview=True, ticket=uuid4(), seal=new.receipt.preview_seal, receipt=None
        )
    )
    preview_packet = _registration(job)
    preview_packet.seal = preview.seal
    queue = preview.queue(preview_packet, job.release)
    assert preview.preview_scope() == new.receipt.scope != old.preview_scope()
    runtime = PanelRuntime(preview, preview_packet, queue, job.clock)
    pool = Mock()
    with pytest.raises(PermissionError):
        runtime.activate(pool, job.engine, Mock(), Mock(), None, Mock(), Mock(), Mock())
    pool.submit.assert_not_called()
    with pytest.raises(PermissionError):
        admission.position(job.lane(), preview)
    for bad in (
        old.model_copy(update=dict(receipt=new.receipt)),
        old.model_copy(update=dict(audit_public=keys[0])),
        new.model_copy(update=dict(receipt=old.receipt)),
        new.model_copy(update=dict(execution=old.execution)),
        new.model_copy(update=dict(audit_public=keys[1])),
        new.model_copy(update=dict(receipt=None)),
        _with_receipt(new.model_copy(update=dict(audit_public=None))),
        _with_receipt(new.model_copy(update=dict(audit_public="00"))),
    ):
        with pytest.raises((PermissionError, ValueError)):
            bad.queue(packet, job.release)


def test_accepted_worker_binds_audit_only_to_its_own_draw(
    keys: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    job = _Panel(linked=CHOICE)
    old, live = _versions(job, keys[0])
    packet = _registration(job)
    queue = live.queue(packet, job.release)
    runtime = PanelRuntime(live, packet, queue, job.clock, durable_launch=True)
    job.value = "accepted"
    job.now = job.worker.lease.until
    item = queue.wake(job.engine, packet, job.release, job.clock)
    assert item is not None
    lane = job.lane()
    transport = BlindResponses(
        Mock(base_url="https://api.openai.com/v1/", max_retries=0),
        Mock(follow_redirects=False, trust_env=False),
        Mock(),
    )
    factory = Mock(return_value=nullcontext(transport))

    def resume(*args: object, **kwargs: object) -> Result:
        client = cast(Client, args[3])
        with client() as wire:
            assert wire is transport
            audit = transport._audit
            assert audit and audit.encoded == keys[0] and audit.ticket == live.ticket
            assert audit.until == min(
                live.deadline, item.start.until, item.ticket_deadline
            )
            audit.check(live.ticket, uuid5(live.ticket, "blind-v1/4"), 27)
            with pytest.raises(PermissionError):
                audit.check(live.ticket, uuid5(live.ticket, "blind-v1/1"), 24)
        return Result("complete")

    pump = Mock(side_effect=resume)
    monkeypatch.setattr(experiment_panel_queue, "resume", pump)

    def run(grant: PanelGrant) -> Result | None:
        bound = replace(lane, study=replace(lane.study, panel=grant))
        return runtime._run(
            job.engine,
            item,
            Mock(return_value=bound),
            factory,
            None,
            None,
            reconnect=True,
        )

    other = _with_receipt(live.model_copy(update=dict(audit_public=keys[1])))
    for foreign in (old, other):
        with pytest.raises(PermissionError):
            run(foreign)
    factory.assert_not_called()
    pump.assert_not_called()
    assert run(live) == Result("complete")
    pump.assert_called_once()
    factory.assert_called_once()
    assert not transport.used


def test_preview_and_gate_require_all_five_assessments(keys: tuple[str, str]) -> None:
    order, target, history = risk.renewed_case()
    history = history.model_copy(
        update=dict(
            ticket=history.ticket.model_copy(update=dict(stopped=history.withdrawn))
        )
    )
    fifth, cell = history.prior_blocks, history.prior_ordered
    assert fifth and cell
    budget = Budget.quoted(order, daily=None)
    old, candidate = _versions(_Panel(linked=CHOICE), keys[0])
    grant = _with_receipt(
        candidate.model_copy(
            update=dict(
                owner=order.owner,
                study=order.rules.study,
                ticket=target.ticket,
                approval=order.approval,
                history=history.pin(
                    risk.HOLD, order, budget, target.ticket, target.deadline
                ),
                deadline=target.deadline,
            )
        )
    )
    frames = _rows()
    names = {
        "excluded",
        "prior_combined",
        "prior_ordered",
        "prior_citation",
        "prior_choice",
        "prior_launch",
        "prior_inline",
        "prior_blocks",
    }
    frames[0][3].update(history.model_dump(mode="json", include=names))
    stamp = admission._split(frames)[0]
    source = history.model_copy(update=dict.fromkeys(names))
    assert stamp.attach(source, grant) == history
    missing = stamp.model_copy(update=dict(prior_blocks=None))
    assert missing.attach(source, old).prior_blocks is None
    with pytest.raises(ValueError):
        stamp.attach(source, old)
    with pytest.raises(ValueError):
        missing.attach(source, grant)
    with pytest.raises(ValueError):
        stamp.attach(source, grant.model_copy(update=dict(ticket=fifth.ticket)))

    prefix = risk.inherited_rows(order, target, cell)
    row = risk.row(order, target, 4, held=0, research=history.research_paid)
    request = Request(nonce=digest("post-assessment draw"), envelope={})
    proposal = Proposal(row.operation, row.sample, 4, row.slot, row.pin, request)
    step = Action("prepare", digest("first new contact"), proposal)
    paid = 234_991_490
    (admit,) = risk.checks(target, prefix, paid, held=0)
    book = (0, paid, 5 * UNIT, 0)
    balances = (book, book, (0, paid, 4 * UNIT))
    checks = (admit.model_copy(update=dict(balances=balances)),)
    part = Slice(target, (), prefix, step.head, checks)
    snap = Snapshot((part,), (), {})
    reg = Mock(order=order, budget=budget, seal=grant.seal)
    panel = Mock(registration=reg, key=target.binding, inline=False, blocks=True)
    statement = Statement(
        reg.seal, budget.key, None, {}, tuple(r.binding() for r in prefix)
    )
    gate = PanelGate(
        grant, panel, history, risk.HOLD, snap, target.opens, target.deadline, reg.seal
    )
    gate._books(snap, statement, step, POLICY, target.opens)
    for contact in history.contacts:
        for replay in (
            replace(proposal, operation=contact.operation),
            replace(proposal, proof=contact.pin),
        ):
            with pytest.raises(PermissionError):
                gate._books(
                    snap,
                    statement,
                    replace(step, proposal=replay),
                    POLICY,
                    target.opens,
                )
    with pytest.raises(PermissionError):
        replace(gate, grant=old)._books(snap, statement, step, POLICY, target.opens)
    for value in (risk.books(5 * UNIT, paid), (book, book, (0, paid, 3 * UNIT))):
        changed = (admit.model_copy(update=dict(balances=value)),)
        short = replace(snap, slices=(replace(part, checks=changed),))
        with pytest.raises(ValueError):
            gate._books(short, statement, step, POLICY, target.opens)
