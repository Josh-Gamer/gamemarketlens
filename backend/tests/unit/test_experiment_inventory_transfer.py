"""Reuse the real synthetic draft, scoring and operation serializers across tickets."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_fresh as fresh,
)
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair import (
    experiment_preparation as prep,
)
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.services.experiment_witness import Receipt
from tools.experiment_inventory_rights import renew
from tools.experiment_inventory_transfer import BoundUses, Signed
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer

if TYPE_CHECKING:
    from test_experiment_inventory_renewal import LicensedHistory
    from test_experiment_progress import POLICY, Storage, order
else:
    from tests.unit.test_experiment_inventory_renewal import LicensedHistory
    from tests.unit.test_experiment_progress import POLICY, Storage, order


def rebind_fourth(
    history: LicensedHistory,
    store: Storage,
    authority: Evidence,
    signed: Receipt,
    old_request: prog.Proposal,
    destination: Destination,
    data: fresh.Collection,
    strategy: fresh.StrategyCustody,
    paid: tuple[Answer, Answer],
    retained: prep.RetainedDraft,
) -> None:
    original, prior = destination.original, destination.successor
    link = prior.continuation
    assert link and link.draft and signed.schedule
    old = store.ticket
    released = store.now + timedelta(seconds=1)
    body = signed.model_dump_json().encode()
    pin = sha256(body).hexdigest()
    chain = Transfer(
        link.draft.previous,
        digest("signed history"),
        True,
        uuid4(),
        digest("first"),
        uuid4(),
        digest("second"),
        uuid4(),
        digest("third"),
    )
    previous = Signed(
        prior,
        replace(authority, transfer=chain),
        old.model_copy(update={"stopped": store.now}),
        pin,
        body,
        store.entries[2],
        old_request.operation,
        released,
    )
    _, rubric, decision = previous.verify()
    assert b"inherited_from" not in body
    for wrong in (
        replace(previous, operation=uuid4()),
        replace(previous, authority=authority),
        replace(previous, pin=signed.proof),
        replace(previous, ticket=old),
        replace(previous, inventory=store.entries[1]),
    ):
        with pytest.raises((ValueError, PermissionError)):
            wrong.verify()
    terms = order(
        prior.order.rules.model_copy(update={"study": uuid4()}),
        data.owner,
        uuid4(),
        prior.order.closes + timedelta(seconds=1),
    )
    terms = terms.model_copy(
        update=dict(
            closes=terms.opens + timedelta(minutes=6),
            approval=digest("separate review"),
        )
    )
    reg = history(terms, original, margin=5)
    link = link.model_copy(
        update=dict(
            ticket=uuid4(),
            until=terms.closes,
            allocation=digest("new allocation"),
        )
    )
    reg = reg.model_copy(update={"continuation": link})
    citation, view = history.review(original, reg, retained, decision.common)
    reg = view.suffix.target
    reg.pack()
    updated = Destination(original, reg, data.key, reg.seal)
    bound = digest("successor binding")
    target = Storage(reg.order, 1, bound, registration=reg)
    target.ticket = target.ticket.model_copy(update={"ticket": link.ticket})
    for kind, position, key in prep.reference_marks(updated, bound, strategy.key):
        target.append(kind, position, key.encode(), key)
    assert target.position == 3 and not target.spent
    assert link.draft
    successor = authority.expected.model_copy(
        update=dict(
            request=uuid4(),
            ticket=link.ticket,
            seal=reg.seal,
            head=bound,
            rights=view.approved,
            carry=citation.decisions.carry,
            expires=reg.order.closes,
        )
    )
    transfer = replace(
        chain,
        history=digest("history"),
        rebound_of=old.ticket,
        signed_approval=authority.approval,
    )
    evidence = Evidence(successor, successor.key, reg.trial, transfer)
    before = history.licenses[prior.order.selections[0].evidence_rights]
    after = history.licenses[reg.order.selections[0].evidence_rights]
    assert citation.original.valid_until < before.valid_until == reg.order.opens
    bound_uses = renew(
        previous, before, after, evidence, citation, view, synthetic=True
    )
    current = bound_uses.items
    assert {g.valid_until for g in current} == {reg.order.closes + timedelta(seconds=3)}
    assert len(current) == len(decision.evidence)
    assert len({g.license_sha256 for g in current}) == len(current)
    for invalid in (
        replace(view, approved=authority.expected.rights),
        replace(view, prior=replace(view.prior, now=view.prior.until)),
        replace(view, prior=replace(view.prior, third=None)),
    ):
        with pytest.raises(PermissionError):
            renew(previous, before, after, evidence, citation, invalid, synthetic=True)
    for changed in (
        {"withdrawn": True},
        {"retention_end": reg.order.closes - timedelta(seconds=1)},
        {"right_end": reg.order.closes - timedelta(seconds=1)},
    ):
        first, *rest = citation.decisions.uses
        denied = citation.decisions.model_copy(
            update={"uses": (first.model_copy(update=changed), *rest)}
        )
        with pytest.raises(PermissionError):
            renew(
                previous,
                before,
                after,
                evidence,
                replace(citation, decisions=denied),
                view,
                synthetic=True,
            )
    with pytest.raises(ValueError, match="Unrelated license"):
        renew(
            previous, citation.original, after, evidence, citation, view, synthetic=True
        )

    def propose(
        grants: tuple[EvidenceUse, ...],
        grant: Evidence = evidence,
        receipt: BoundUses = bound_uses,
    ) -> Receipt:
        return previous.rebind(
            reg,
            grant,
            target.ticket,
            (target.entries[0], target.entries[1]),
            replace(receipt, items=grants),
            request=uuid4(),
            observed=target.now,
            until=target.now + timedelta(seconds=5),
        ).receipt

    for field in (
        {"revoked": True},
        {"valid_until": reg.order.closes},
        {"license_sha256": decision.evidence[0].license_sha256},
        {"record": digest("foreign")},
        {"candidate": frozenset({"review"})},
    ):
        with pytest.raises((PermissionError, ValueError)):
            propose((current[0].model_copy(update=field), *current[1:]))
    for bad in (current[:-1], current[::-1], decision.evidence):
        with pytest.raises((PermissionError, ValueError)):
            propose(bad)
    for other in (
        replace(transfer, rebound_of=uuid4()),
        replace(transfer, recheck_of=uuid4()),
        replace(transfer, revisit_of=uuid4()),
        replace(transfer, resume_approval=digest("another decision")),
        replace(transfer, history=chain.history),
    ):
        with pytest.raises(PermissionError):
            propose(current, replace(evidence, transfer=other))
    for wrong_uses in (
        replace(bound_uses, signed=signed.proof),
        replace(bound_uses, seal=prior.seal),
        replace(bound_uses, decision=authority.approval),
        replace(bound_uses, ticket=uuid4()),
    ):
        with pytest.raises(PermissionError):
            propose(current, receipt=wrong_uses)
    receipt = propose(current)
    assert receipt.inherited_from == pin and receipt.schedule
    assert receipt.review.links == signed.review.links

    def resume(approval: str | None) -> prep.Need | prog.Action:
        result = prep.after_root(
            reg,
            target.recover(),
            data,
            strategy,
            paid,
            POLICY,
            synthetic=False,
            destination=updated,
            inventory=approval,
            settled_draft=retained,
        )
        assert isinstance(result, (prep.Need, prog.Action))
        return result

    need = resume(None)
    assert isinstance(need, prep.Need)
    assert isinstance(need.source, Prepared)
    with pytest.raises(ValueError, match="expired source authority"):
        strategy.validate_original(
            need.source.original,
            expected=strategy.key,
            deadline=min(g.expires_at for g in strategy.grants),
        )
    carried = receipt.schedule.rebuild(
        need,
        receipt.review.links,
        successor,
        batch=reg.scope,
        rights=reg.order.selections[0].evidence_rights,
        expected=receipt.approval,
        receipt=receipt,
        linked=True,
        inherited=True,
    )
    assert carried.denominator == decision.denominator
    checkpoint = inv.LinkedInventory(updated, data, strategy, target.ticket).freeze(
        need, carried, expected=carried.key, at=receipt.frozen
    )
    assert checkpoint.proof == receipt.proof
    assert sha256(checkpoint.payload).hexdigest() == receipt.checksum
    restored = prep.Rubric.model_validate_json(checkpoint.payload)
    assert restored.prior.inventory == rubric.prior.inventory
    assert restored.prior.common == rubric.prior.common
    assert restored.criteria == rubric.criteria
    target.mark(checkpoint)
    fourth = resume(carried.key)
    assert isinstance(fourth, prog.Action)
    actual = fourth.proposal
    assert actual.operation == view.operation != old_request.operation
    assert actual.sample == view.sample
    assert actual.position == old_request.position == view.slot == 4
    assert tuple(history.root.rows) == view.prior.records
    assert retained.record == view.prior.third
    assert old_request.request and actual.request
    old_request.request.binding(old_request.operation, 4)
    actual.request.binding(actual.operation, 4)
    wire = dict(old_request.request.envelope)
    wire["metadata"] = dict(wire["metadata"], gml_operation_id=str(actual.operation))
    expected = old_request.request.model_copy(update={"envelope": wire})
    assert expected.model_dump_json().encode() == actual.content
    assert not target.spent and not target.rows
