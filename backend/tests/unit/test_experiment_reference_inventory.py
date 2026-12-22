"""Exercise the restricted receipt reader with both real offline arm inputs."""

from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    Collection,
    StrategyCustody,
    common_key,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    RetainedDraft,
)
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
from tools import experiment_common_review as common
from tools.experiment_draft_review import Endorsement, Placement, endorse, inspect
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer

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
    subject: Collection,
    comparison: StrategyCustody,
    origin: Registration | None,
    paid: tuple[Answer, Answer] | None = None,
    receipts: list[Receipt] | None = None,
    decisions: list[Evidence] | None = None,
    retained: RetainedDraft | None = None,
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
    sources = digest(
        ["approved trace", str(retained.ticket.ticket if retained else ticket.ticket)]
    )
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
    b.source_trace.return_value.key = digest("no new calls") if retained else sources
    b.source_trace.return_value.receipts = ()

    def observe() -> Snapshot:
        lane = Slice(
            store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()
        )
        return Snapshot((lane,), (), {})

    b.decode_trace.return_value = b.source_trace.return_value
    b.decode_snapshot.side_effect = lambda _: observe()
    db = Mock()
    b.factory.return_value = MagicMock()
    b.factory.return_value.__enter__.return_value.evaluation = db

    def apply(scope: object, method: str, args: tuple[object, ...]) -> object:
        assert scope is b.approval.scope
        if method == "source_trace":
            return []
        return b.apply(method, *args)

    db.apply.side_effect = apply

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
    authority = Evidence(
        pin,
        pin.key,
        reg.trial,
        Transfer(retained.ticket.ticket, digest("settled"), settled=True)
        if retained
        else None,
    )
    if retained:
        with pytest.raises(PermissionError):
            replace(authority, transfer=None).check(reg)
        with pytest.raises(PermissionError):
            replace(
                authority,
                transfer=Transfer(retained.ticket.ticket, digest("interrupted")),
            ).check(reg)
    reviewed = Placement(
        authority,
        ticket,
        need.head,
        sources,
        approval.collection,
        approval.strategy,
        approval.common,
        approval.links,
        approval.evidence,
    )

    def rebuild(
        value: Placement, draft: Need = need, *, before: bool = False
    ) -> Receipt:
        return value.evaluate(
            reg,
            store.recover(),
            draft,
            sources=sources,
            at=store.now - timedelta(milliseconds=1) if before else store.now,
            subject=subject,
            comparison=comparison,
            origin=origin,
            paid=paid,
            policy=POLICY,
            settled_draft=retained,
        )

    if retained:
        assert store.now == strategy.recorded
        with pytest.raises(PermissionError, match="Unconfirmed third"):
            rebuild(reviewed, before=True)
    assert rebuild(reviewed) == complete
    data = need.source
    assert isinstance(data, Prepared)
    examined = common.Authority(
        digest(ticket.model_dump(mode="json")),
        digest("independent synthetic lease"),
        need.head,
        data.packet["edition_sha256"],
        common.evidence_key_rows(approval.evidence),
        store.now + timedelta(seconds=1),
    )
    graph = data.compile(approval.links)
    visited: list[str] = []

    def choose(question: common.Question) -> common.Decision:
        item = graph.index[question.unit["unit_id"]]
        visited.append(item.key)
        return common.Decision(question.key, item.link, True, True)

    # The old answer has no relation labels. The adjudicated synthetic
    # inventory must reproduce both the common proof and the score denominator.
    outline = common.Outline.capture(data, evidence=approval.evidence)
    independent = common.verify(
        data,
        outline,
        approval.evidence,
        authority=examined,
        clock=lambda: store.now,
        deadline=ticket.deadline,
        current=lambda: examined,
        custodian=choose,
    )
    assert independent.links == approval.links
    assert independent.personal == len(visited)
    assert independent.automatic + len(visited) == len(approval.links)
    assert independent.assisted == 0
    kept = independent.key

    def accept(
        result: common.Verified,
        fresh: common.Authority = examined,
        at: datetime = store.now,
    ) -> Placement:
        return Placement.reviewed(
            authority,
            ticket,
            need,
            sources,
            subject,
            comparison,
            result,
            approval.evidence,
            expected=kept,
            current=lambda: fresh,
            clock=lambda: at,
        )

    assert accept(independent) == reviewed
    with pytest.raises(PermissionError):
        accept(independent, at=examined.until)
    for other_result in (
        replace(independent, links=independent.links[::-1]),
        replace(
            independent, authority=replace(examined, head=digest("different head"))
        ),
        replace(independent, audit=digest("other assessment")),
    ):
        with pytest.raises(PermissionError):
            accept(other_result)
    with pytest.raises(PermissionError):
        accept(independent, replace(examined, lease=digest("replacement")))
    with pytest.raises(PermissionError):
        accept(independent, replace(examined, until=store.now))
    for index in range(3):
        marks = list(data.pins)
        marks[index] = digest("different upstream")
        wrong_packet = replace(data, pins=(marks[0], marks[1], marks[2]))
        with pytest.raises(PermissionError, match="lineage"):
            rebuild(
                replace(reviewed, common=common_key(wrong_packet, reviewed.links)),
                replace(need, source=wrong_packet),
            )
    for other in (
        replace(reviewed, links=reviewed.links[::-1]),
        replace(reviewed, head=digest("wrong draft")),
        replace(reviewed, sources=digest("unreviewed source")),
        replace(reviewed, common=digest("different original")),
        replace(reviewed, strategy=digest("other comparison")),
        replace(reviewed, evidence=reviewed.evidence[:-1]),
        replace(reviewed, ticket=ticket.model_copy(update={"stopped": store.now})),
    ):
        assert other != reviewed
        with pytest.raises((PermissionError, ValueError)):
            rebuild(other)
    request = Endorsement(
        authority, ticket, uuid4(), complete, store.now + timedelta(seconds=1)
    )
    key = request.key
    args = request.parameters(reg, key)
    operator, owner = Mock(), Mock()
    actor = digest("operator")
    owner.exec_driver_sql.return_value.scalar_one.return_value = "on"
    lookup = owner.execute.return_value.one_or_none
    bounds = (ticket.opens, ticket.deadline)
    lookup.return_value = (*bounds, None, False)
    with pytest.raises(PermissionError, match="Inactive"):
        inspect(owner, reg, request, approved=key, actor=actor)
    lookup.return_value = (*bounds, None, True)
    assert not inspect(owner, reg, request, approved=key, actor=actor)
    statement, params = owner.execute.call_args.args
    assert "document" not in params
    # PostgreSQL resolves relation names even in unused boolean branches.
    # A legacy ticket must still be inspectable on the predecessor schema.
    lookup_sql = str(statement)
    if retained is None:
        assert "gmi.evaluation_drafts" not in lookup_sql
        assert "e.kind='response' AND e.position=3" in lookup_sql
    else:
        assert "gmi.evaluation_drafts" in lookup_sql
        assert "e.kind='strategy' AND e.position=2" in lookup_sql
        assert "gmi.evaluation_positions" in lookup_sql
        assert "e.kind='response'" not in lookup_sql
    for alternate_request in (
        replace(request, request=uuid4()),
        replace(request, until=store.now),
        replace(request, receipt=saved),
    ):
        with pytest.raises(PermissionError):
            alternate_request.parameters(reg, key)
    with pytest.raises(PermissionError):
        endorse(
            operator,
            reg,
            request,
            approved=key,
            observed=request.until,
            audit_until=request.until,
        )
    operator.execute.assert_not_called()
    operator.execute.return_value.scalar_one_or_none.return_value = True
    operator.exec_driver_sql.return_value.scalar_one.return_value = store.now
    endorse(
        operator,
        reg,
        request,
        approved=key,
        observed=store.now,
        audit_until=request.until,
    )
    operator.execute.assert_called_once()
    assert (
        operator.execute.call_args.args[1]["document"]
        == complete.model_dump_json().encode()
    )
    lookup.return_value = (
        *bounds,
        ticket.ticket,
        request.request,
        need.head,
        complete.proof,
        complete.checksum,
        args["pin"],
        actor,
        True,
        True,
        True,
    )
    assert inspect(owner, reg, request, approved=key, actor=actor)
    earlier = ticket.deadline - timedelta(seconds=1)
    wrong_ticket = replace(
        request, ticket=ticket.model_copy(update={"deadline": earlier})
    )
    with pytest.raises(PermissionError, match="bounds"):
        inspect(owner, reg, wrong_ticket, approved=wrong_ticket.key, actor=actor)
    with pytest.raises(PermissionError):
        inspect(owner, reg, request, approved=key, actor=digest("stranger"))
    owner.exec_driver_sql.return_value.scalar_one.return_value = "off"
    with pytest.raises(PermissionError, match="Read-only"):
        inspect(owner, reg, request, approved=key, actor=actor)
    operator.execute.assert_called_once()
    if retained:
        b.source_trace.return_value.receipts = (Mock(),)
        with pytest.raises(PermissionError, match="no live source receipts"):
            read(complete)
        b.source_trace.return_value.receipts = ()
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
    if decisions is not None:
        decisions.append(authority)
    return result
