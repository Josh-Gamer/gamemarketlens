"""Exercise the restricted receipt reader with both real offline arm inputs."""

from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.services.experiment_reference_inventory import (
    OperatorInventory,
    Schedule,
)
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_witness import Receipt

if TYPE_CHECKING:
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_progress import POLICY, Storage


def endorsed(
    reg: Registration,
    store: Storage,
    need: Need,
    approval: inv.Approval,
    mark: Checkpoint,
    *,
    receipts: list[Receipt] | None = None,
) -> inv.Approval:
    """The synthetic Operator alone provides the complete item inventory."""
    ticket = store.ticket
    root, strategy = store.recover().checkpoints
    link = reg.continuation
    assert link
    pin = Decision(
        request=uuid4(),
        owner=reg.order.owner,
        origin=link.origin,
        ticket=link.ticket,
        operations=link.operations,
        old=link.original_seal,
        seal=reg.seal,
        release=reg.deployment,
        head=ticket.binding if ticket.lane == 1 else digest("first"),
        basis=digest("test basis"),
        rights=digest("test permissions"),
        carry=digest("test funding"),
        expires=reg.order.closes,
    )
    sources = digest(["approved trace", str(ticket.ticket)])
    schedule = Schedule.capture(pin, approval, pin.expires, sources=sources)
    review = Review(
        version="paired-placement-review-v1",
        policy=inv.POLICY,
        batch=reg.scope,
        sample=reg.targets[ticket.lane - 1].key,
        head=need.head,
        upstream=digest(
            ["cited-draft-v1", reg.seal, root.evidence, strategy.evidence, need.head]
        ),
        links=approval.links,
    )
    saved = Receipt(
        version="paired-reviewed-inventory-v2",
        registration=reg.seal,
        ticket=ticket.ticket,
        root=root.evidence,
        review=review,
        approval=approval.key,
        frozen=store.now,
        proof=mark.proof,
        checksum=sha256(mark.payload).hexdigest(),
    )
    body = saved.model_dump_json().encode()
    assert b'"schedule"' not in body
    assert Receipt.read(body, sha256(body).hexdigest()) == saved
    b = Mock()
    b.registration = reg
    b.approval.scope.seal = reg.seal
    b.approval.scope.release = reg.deployment
    b.approval.scope.owner = reg.order.owner
    b.clock.return_value = store.now
    b.policy = POLICY
    b.source_trace.return_value.key = sources

    def observe() -> Snapshot:
        lane = Slice(
            store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()
        )
        return Snapshot((lane,), (), {})

    b.snapshot.side_effect = observe

    def read(value: Receipt, *, revoke: bool = False) -> inv.Approval:
        raw = value.model_dump_json().encode()
        response = sha256(raw).digest() + raw
        b.apply.side_effect = [
            True,
            response,
            not revoke,
            True,
            response,
            True,
        ]
        reader = OperatorInventory(b, ticket, pin)
        result = reader.proposal(pin, need)
        b.apply.side_effect = [True, response, True]
        assert reader.approved(pin, need.head) == approval.key
        return result

    with pytest.raises(PermissionError, match="per-item"):
        read(saved)
    complete = saved.model_copy(update={"schedule": schedule})
    assert read(complete) == approval
    for changed in (
        {"root": digest("different collection")},
        {"review": review.model_copy(update={"upstream": digest("wrong version")})},
        {"proof": digest("other proof")},
        {"checksum": digest("other bytes")},
    ):
        with pytest.raises(PermissionError):
            read(complete.model_copy(update=changed))
    with pytest.raises(PermissionError, match="Inactive"):
        read(complete, revoke=True)
    with pytest.raises(PermissionError, match="Unrelated"):
        read(complete.model_copy(update={"ticket": uuid4()}))
    wrong = review.model_copy(update={"sample": digest("foreign")})
    with pytest.raises(PermissionError, match="per-item"):
        read(complete.model_copy(update={"review": wrong}))
    items = schedule.items
    assert len(items) > 1
    variants: tuple[dict[str, object], ...] = (
        {"decision": digest("other claim")},
        {"sources": digest("other trace")},
        {"items": items[:-1]},
        {"items": items[:-1] + (items[0],)},
        {"items": items[::-1]},
        {"collection": digest("other root")},
        {"strategy": digest("other strategy")},
        *(
            dict[str, object](items=(items[0].model_copy(update=change), *items[1:]))
            for change in (
                {"record": digest("different record")},
                {"permission": digest("other right")},
                {"until": pin.expires},
            )
        ),
    )
    for changes in variants:
        with pytest.raises((PermissionError, ValueError)):
            read(
                saved.model_copy(
                    update={"schedule": schedule.model_copy(update=changes)}
                )
            )
    for update in (
        {"revoked": True},
        {"candidate": frozenset({"display"})},
        {"control": frozenset({"export"})},
        {"valid_until": pin.expires - timedelta(seconds=1)},
    ):
        altered = approval.evidence[0].model_copy(update=update)
        bad = approval.model_copy(
            update={"evidence": (altered, *approval.evidence[1:])}
        )
        with pytest.raises(ValueError):
            Schedule.capture(pin, bad, pin.expires, sources=sources)
    result = read(complete)

    def restored(value: Receipt) -> str:
        raw = value.model_dump_json().encode()
        b.apply.side_effect = [True, sha256(raw).digest() + raw, True]
        return OperatorInventory(b, ticket, pin).approved(pin, need.head)

    with pytest.raises(PermissionError, match="reconstructed"):
        restored(complete)
    # Store a copy of the checkpoint in a separate recovering journal.
    from copy import copy

    store = copy(store)
    store.entries = list(store.entries)
    store.now += timedelta(seconds=2)
    store.mark(mark)
    assert store.entries[-1].recorded > complete.frozen
    b.clock.return_value = store.now
    assert restored(complete) == result.key
    payload = complete.model_dump_json().encode()
    b.apply.side_effect = [True, sha256(payload).digest() + payload, True]
    witness = OperatorInventory(b, ticket, pin).confirmed(pin, need.head)
    assert witness.frozen == complete.frozen < store.now
    broken = items[0].model_copy(update={"permission": "0" * 64})
    wrong_items = schedule.model_copy(update={"items": (broken, *items[1:])})
    for bad_receipt in (
        complete.model_copy(update={"schedule": wrong_items}),
        complete.model_copy(update={"proof": digest("different")}),
        complete.model_copy(update={"checksum": digest("other checksum")}),
        complete.model_copy(update={"frozen": store.now}),
        complete.model_copy(update={"review": wrong}),
    ):
        with pytest.raises(PermissionError):
            restored(bad_receipt)
    if receipts is not None:
        receipts.append(complete)
    return result
