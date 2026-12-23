"""SC144 to SC145 pure reducers. Synthetic records only, no live authority."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest

from game_market_intel.api import bff_study_host as host
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair import (
    experiment_preparation as prep,
)
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    Destination,
    Registration,
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_delivery import (
    Rechecked,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    KEY_ORDER,
    PROTOCOL,
    SCOPED_REVIEW,
    FieldPacket,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_key_order import (
    Recovery,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Stream,
)
from game_market_intel.services.experiment_closed_pair import restore
from game_market_intel.services.experiment_key_order_recovery import PaidReview
from game_market_intel.services.experiment_observation import inspect, recheck_key
from game_market_intel.services.experiment_repair import InventoryRepair
from game_market_intel.services.experiment_review_books import (
    RecheckBooks,
    RecoveryBooks,
    ReviewBooks,
)
from game_market_intel.services.experiment_sequence import Slice, Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from tools.verification.experiment_journal_audit import fixture

if TYPE_CHECKING:
    from test_experiment_accounting import balances
    from test_experiment_assessment import freeze
    from test_experiment_field_review import named
    from test_experiment_fresh import records
    from test_experiment_input import replies
    from test_experiment_progress import POLICY, Storage, order, registration
    from test_experiment_responses import simulated
    from test_experiment_stream import control, independent
else:
    from tests.unit.test_experiment_accounting import balances
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_field_review import named
    from tests.unit.test_experiment_fresh import records
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_progress import POLICY, Storage, order, registration
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import control, independent


class Lane(Storage):
    @property
    def position(self) -> int:
        # Cited controls count only after the real inputs mark is committed.
        return self.recover().position


def _invalid(
    store: Lane, action: prog.Action, rejected: str | None = None
) -> dict[str, Any]:
    """Build a paid rejection with the actual request, parser and bill."""
    rid = "resp_old_final" if rejected is None else "resp_named_final"
    p = action.proposal
    assert p.position == p.slot and p.request and action.head == store.tip
    if p.slot == 19:
        assert rejected
        rid = "resp_key_order_recheck"
    else:
        assert p.slot == 12
    store.append("request", p.slot, p.content, p.proof)
    due = charges()[p.slot - 1]
    reserve = Posting(
        reason="reserve",
        account_day=store.now.date(),
        held_change=due,
        spent_change=0,
        prior=balances(0, store.spent, 0),
        balances=balances(due, store.spent, 1),
    )
    start = store.now
    store.append(
        "dispatch", p.slot, p.operation.bytes + sha256(p.content).digest(), p.proof
    )
    row = Record(
        study=store.order.rules.study,
        owner=store.order.owner,
        approval=store.order.approval,
        sample=p.sample,
        operation=p.operation,
        slot=p.slot,
        pin=p.proof,
        request=p.checksum,
        issued=start,
        dispatched=store.now,
        response=sha256(rid.encode()).hexdigest(),
        state=None,
        consumed=None,
        evidence=None,
        bill=None,
        postings=(reserve,),
    )
    store.rows.append(row)
    raw = {
        **fixture(1)[1].bill,
        "id": rid,
        "status": "completed",
        "instructions": p.request.envelope["instructions"],
        "text": p.request.envelope["text"],
        "metadata": p.request.envelope["metadata"],
        "store": True,
        "background": True,
        "tools": [],
        "tool_choice": "none",
        "output": [
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text=rejected or '{"decisions":[]}')],
            )
        ],
    }
    journal = store.recover()
    pending = prog.compare(journal, p, POLICY)
    assert isinstance(pending, prog.Action) and pending.kind == "bound"
    seen = inspect(journal, pending, raw, POLICY)
    assert seen.state == "invalid" and seen.actual == 15000
    assert seen.document and seen.document.failure and seen.document.value is None
    # The old journal predates the optional failure diagnostic.
    if rejected is None:
        legacy = seen.document.model_copy(update={"failure": None})
        event = replace(seen, document=legacy)
    else:
        assert seen.document.failure.code == ("citation" if p.slot == 19 else "fields")
        event = seen
    invoice, doc = event.settlement(journal)
    store.append("response", p.slot, doc, invoice["evidence"])
    store.spent += seen.actual
    settle = Posting(
        reason="settle",
        account_day=start.date(),
        held_change=-due,
        spent_change=seen.actual,
        prior=reserve.balances,
        balances=balances(0, store.spent, 0),
    )
    store.rows[-1] = row.model_copy(
        update=dict(
            state=invoice["state"],
            bill=invoice["bill"],
            evidence=invoice["evidence"],
            consumed=seen.actual,
            postings=(reserve, settle),
        )
    )
    store.ticket = store.ticket.model_copy(update={"stopped": store.now})
    return raw


def _reordered(
    lane: Lane,
    stream: Stream,
    action: prog.Action,
    books: ReviewBooks,
    prior: Journal,
    *,
    returned: bool,
) -> tuple[Recovery, bytes]:
    task = candidate(stream, protocol=PROTOCOL)
    packet = task.packet
    assert isinstance(packet, FieldPacket) and lane.registration
    wire = named(simulated(stream, task, "clean"))
    if returned:
        index = next(i for i, r in enumerate(stream.rows) if not r.deterministic)
        wire["decisions"][index].update(action="revise", explanation="Revise prose.")
    expected = task.decode(wire)
    for vote in wire["decisions"]:
        vote["fields"] = dict(reversed(vote["fields"].items()))
    raw = _invalid(lane, action, encoded(wire))
    failed = lane.recover()
    prepared = PaidReview.prepare(failed, lane.registration, books, prior, POLICY)
    until = lane.now + timedelta(seconds=30)
    source, build = "a" * 40, "b" * 40
    pin = recheck_key(failed, source, build, until)

    def verify(raw_reply: dict[str, Any], at: datetime) -> tuple[Recovery, bytes]:
        checked = prepared.verify(
            raw_reply,
            POLICY,
            original_build=source,
            review_build=build,
            until=until,
            current=lambda: (pin, at),
        )
        assert checked.changes >= 1
        return checked.proof, checked.document

    with pytest.raises(PermissionError):
        verify(raw, until)
    with pytest.raises(ValueError):
        verify(raw | {"id": "resp_different"}, lane.now)
    recovered = verify(raw, lane.now)
    projected = packet.project_key_order(
        wire, echoed_schema=packet.wire["text"]["format"]["schema"]
    )
    body = task.decode(projected)
    assert body == expected == candidate(stream, protocol=KEY_ORDER).decode(wire)
    result = stream.accept(Observation(ordinal=5, pin=task.request.pin, body=body))
    step = lane.recover().steps[0]
    row = step.ledger
    assert row.state == "invalid" and row.response and row.request and step.reply
    assert row.consumed == lane.spent == 15000
    assert result.decision == ("returned" if returned else "usable")
    link = Recovery(
        ticket=lane.ticket.ticket,
        seal=lane.registration.seal,
        head=lane.tip,
        operation=row.operation,
        response=row.response,
        consumed=row.consumed,
        request=row.request,
        protocol=KEY_ORDER,
        product=sha256(body.encode()).hexdigest(),
        output=result.output_sha256,
        decision=result.decision,
        observation=step.reply.remote.response_sha256,
    )
    assert recovered == (link, body.encode())
    return recovered


@pytest.mark.parametrize("recover", [False, True], ids=["sc145", "sc146"])
def test_paid_first_lane_resumes_only_at_the_revised_review(recover: bool) -> None:
    assert _resume(recover, recheck=False) is None


@dataclass(frozen=True, repr=False)
class RecheckFixture:
    origin: Registration
    old: Lane
    paid: Lane
    source: Lane
    failure: prog.Action
    valid: dict[str, Any]
    current: Registration
    new: Lane
    recovered: bytes
    before: inv.Approval
    after: inv.Approval
    retained: prep.RetainedDraft
    history: Rechecked
    books: RecheckBooks


def recheck_fixture(*, all_languages: bool = False) -> RecheckFixture:
    result = _resume(True, recheck=True, all_languages=all_languages)
    assert result
    return result


def test_same_reading_retains_the_charges_and_cannot_seal(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert _resume(True, recheck=True, unchanged=True) is None
    assert caplog.text.count("position=19 reason=unchanged_revision") == 2


def _resume(
    recover: bool,
    *,
    recheck: bool,
    unchanged: bool = False,
    all_languages: bool = False,
) -> RecheckFixture | None:
    if all_languages:
        assert recheck and not unchanged
    ref = independent()
    data, strategy = records(ref)
    plan, receipt = freeze(ref, data.owner, strategy.at)
    common = replies()
    paid = (common[0], common[1])

    def enroll(
        label: str,
        at: datetime,
        origin: Registration | None = None,
        link: Continuation | None = None,
        spent: int = 0,
    ) -> Registration:
        rules = plan.rules
        if origin:
            rules = rules.model_copy(update={"study": uuid4()})
        base = order(rules, data.owner, uuid4() if origin else data.sample, at)
        reg = registration(base, origin)
        second = reg.targets[0].model_copy(
            update=dict(sample=uuid4(), steam=9, title="Other synthetic target")
        )
        first = reg.order.selections[0]
        other = first.model_copy(
            update=dict(sample=second.sample, steam=second.steam, target=second.key)
        )
        terms = reg.order.model_copy(
            update=dict(
                approval=digest(label),
                selections=(first, other),
                closes=at + timedelta(seconds=5),
                total_nano=2 * base.total_nano,
                research_nano=2 * base.research_nano,
                review_nano=2 * base.review_nano,
            )
        )
        prior = link or reg.continuation
        if prior:
            prior = prior.model_copy(
                update=dict(
                    acquisition_seconds=180,
                    ticket=uuid4(),
                    until=terms.closes,
                    allocation=digest([label, "reserved"]),
                    paths=(
                        prior.paths[0],
                        route(completed=False, mapped=False, references=1),
                    ),
                )
            )
        return Registration(
            version=reg.version,
            continuation=prior,
            trial=reg.trial,
            order=terms,
            targets=(*reg.targets, second),
            scope=terms.key,
            deployment=reg.deployment,
            budget=Budget.quoted(terms, daily=None).after_research(spent),
        )

    origin = enroll("root", data.generated)

    def start(reg: Registration) -> Lane:
        assert reg.continuation
        bound = digest(["lane", reg.seal])
        lane = Lane(reg.order, 1, bound, registration=reg)
        lane.ticket = lane.ticket.model_copy(update={"ticket": reg.continuation.ticket})
        address = Destination(origin, reg, data.key, reg.seal)
        for kind, pos, key in prep.reference_marks(address, bound, strategy.key):
            lane.append(kind, pos, key.encode(), key)
        return lane

    def step(
        lane: Lane,
        approval: str | None = None,
        reviewed: Journal | None = None,
        recovered: bytes | None = None,
        rechecked: Rechecked | None = None,
    ) -> prep.Need | prog.Checkpoint | prog.Action | Case:
        reg = lane.registration
        assert reg and reg.continuation
        return prep.after_root(
            reg,
            lane.recover(),
            data,
            strategy,
            paid,
            POLICY,
            synthetic=False,
            destination=Destination(origin, reg, data.key, reg.seal),
            inventory=approval,
            settled_draft=retained if reg.continuation.draft else None,
            reviewed=reviewed,
            recovered=recovered,
            rechecked=rechecked,
        )

    initial = enroll("draft", strategy.at - timedelta(milliseconds=30), origin)
    draft = start(initial)
    third = step(draft)
    assert isinstance(third, prog.Action) and third.proposal.slot == 3
    draft.record(third, common[2].response_id, common[2].value)
    row = draft.rows[0]
    assert row.response and row.consumed and initial.continuation
    retained = prep.RetainedDraft(
        initial,
        draft.ticket.model_copy(update={"stopped": draft.now}),
        tuple(draft.entries),
        row,
    )
    saved = SettledDraft(
        version="settled-draft-v1",
        previous=draft.ticket.ticket,
        seal=initial.seal,
        head=draft.tip,
        operation=row.operation,
        ledger=digest(row.model_dump(mode="json")),
        response_hash=row.response,
        root=draft.entries[0].evidence,
        strategy_proof=draft.entries[1].evidence,
        trace=digest("strategy trace"),
        completed=draft.now,
        consumed=row.consumed,
    )
    linked = initial.continuation.model_copy(update={"draft": saved})
    prior = enroll("old", initial.order.closes, origin, linked, draft.spent)
    old = start(prior)

    def freeze_lane(lane: Lane, journal: Journal | None = None) -> inv.Approval:
        # The independently issued decision and its SQL gate have separate tests.
        reg = lane.registration
        assert reg
        need = step(lane, reviewed=journal)
        assert isinstance(need, prep.Need) and isinstance(need.source, Prepared)
        source = need.source
        units, _ = inv.questions(source.compile(ref.links), source)
        grant = inv.Approval(
            version="evidence-inventory-v1",
            policy=inv.POLICY,
            rights=reg.order.selections[0].evidence_rights,
            batch=reg.scope,
            head=lane.tip,
            collection=data.key,
            strategy=strategy.key,
            common=fresh.common_key(source, ref.links),
            links=ref.links,
            denominator=inv.denominator(units),
            evidence=tuple(
                item.model_copy(update={"license_sha256": digest([reg.seal, i])})
                for i, item in enumerate(receipt.evidence)
            ),
        )
        address = Destination(origin, reg, data.key, reg.seal)
        inventory = inv.LinkedInventory(address, data, strategy, lane.ticket)
        lane.mark(inventory.freeze(need, grant, expected=grant.key, at=lane.now))
        return grant

    before = freeze_lane(old)
    for idx, answer in enumerate(control(), 4):
        action = step(old, before.key)
        assert isinstance(action, prog.Action) and action.proposal.position == idx
        old.record(action, answer.response_id, answer.value)
    mark = step(old, before.key)
    assert isinstance(mark, prog.Checkpoint) and mark.kind == "inputs"
    old.mark(mark)
    original = Inputs.model_validate_json(mark.payload)
    stream = Stream(original)

    def answer_slot(lane: Lane, action: prog.Action, protocol: str | None) -> None:
        request = stream.request()
        if not request:
            lane.record(action)
            stream.skip()
            return
        task = candidate(stream, protocol=protocol)
        value = simulated(stream, task, "clean")
        if protocol and request.slot.purpose in ("final_review", "language_recheck"):
            value = named(value)
            if all_languages and request.slot.purpose == "final_review":
                # English was returned by the recovered answer at position 12.
                assert action.proposal.slot in (14, 16)
                index = next(
                    i for i, r in enumerate(stream.rows) if not r.deterministic
                )
                value["decisions"][index].update(
                    action="revise", explanation="Revise prose."
                )
            if task.scope:
                targets = task.scope.selected.targets
                votes = [v for v in value["decisions"] if v["unit_id"] in targets]
                for vote, names in zip(votes, task.scope.fields, strict=True):
                    vote["fields"] = {k: vote["fields"][k] for k in names}
                    for citation in vote["checked"]:
                        del citation["excerpt"]
                value["decisions"] = votes
        if request.slot.purpose == "language_revision":
            expected = (18, 20, 22) if all_languages else (18,)
            assert action.proposal.slot in expected and len(value["items"]) == 1
            if not unchanged:
                value["items"][0]["fields"][0]["text"] += " Revised."
        assert action.proposal.request
        assert action.proposal.request.envelope["input"] == task.packet.wire["input"]
        stream.accept(
            Observation(
                ordinal=request.slot.ordinal, pin=request.pin, body=task.decode(value)
            )
        )
        lane.record(action, f"resp_candidate_{action.proposal.slot}", value)

    for idx in range(8, 12):
        action = step(old, before.key)
        assert isinstance(action, prog.Action) and action.proposal.position == idx
        answer_slot(old, action, None)
    failure = step(old, before.key)
    assert isinstance(failure, prog.Action)
    _invalid(old, failure)
    closed = old.recover()
    assert closed.steps[-1].state == "failed" and closed.position == 12
    assert closed.steps[-1].reply and closed.steps[-1].reply.value is None
    assert len(old.entries) == 27 and old.spent == 7 * 15000
    statement = Statement(
        prior.seal,
        prior.budget.key,
        None,
        {r.operation: prior.budget.total for r in old.rows if r.issued},
        tuple(r.binding() for r in old.rows),
    )
    books = ReviewBooks.from_ledger(
        prior, old.ticket, old.tip, tuple(old.rows), statement, POLICY
    )
    assert prior.continuation
    approved = prior.continuation.model_copy(update={"review": books.transfer()})
    current = enroll(
        "new", prior.order.closes, origin, approved, draft.spent + books.consumed
    )
    assert host._timing_supported(prior, {host.INVENTORY_PROFILE})
    assert host._timing_supported(prior, {host.REVIEW_TRANSFER_PROFILE})
    assert not host._timing_supported(current, {host.INVENTORY_PROFILE})
    assert host._timing_supported(current, {host.REVIEW_TRANSFER_PROFILE})
    books.verify(current, POLICY, tuple())
    new = start(current)
    after = freeze_lane(new, closed)
    assert before.common == after.common and before.denominator == after.denominator
    assert len(new.entries) == new.position == 3
    with pytest.raises((ValueError, PermissionError)):
        step(new, after.key)
    for wrong in (
        replace(closed, head=digest("foreign")),
        replace(closed, steps=closed.steps[:-1]),
        replace(closed, ticket=closed.ticket.model_copy(update={"stopped": None})),
    ):
        with pytest.raises((ValueError, PermissionError)):
            step(new, after.key, wrong)
    inputs = step(new, after.key, closed)
    assert isinstance(inputs, prog.Checkpoint) and inputs.kind == "inputs"
    bound = Inputs.model_validate_json(inputs.payload)
    assert bound.spec.sample != original.spec.sample
    assert bound.spec.study != original.spec.study and bound.lineage != original.lineage
    spec = bound.spec.model_copy(
        update={"study": original.spec.study, "sample": original.spec.sample}
    )
    relabeled = bound.model_copy(update={"spec": spec, "lineage": original.lineage})
    assert relabeled == original
    new.append("inputs", 7, inputs.payload, inputs.proof)
    assert new.position == 11 and not new.rows and not new.spent
    assert new.recover().carried == books.transfer().operations
    resumed = step(new, after.key, closed)
    assert isinstance(resumed, prog.Action) and resumed.proposal.slot == 12
    previous, next_request = failure.proposal.request, resumed.proposal.request
    assert previous and next_request
    assert previous.envelope["input"] == next_request.envelope["input"]
    assert next_request.envelope["text"]["format"]["name"] == "FieldJudgments"
    assert resumed.proposal.operation != books.transfer().failed
    again = step(new, after.key, closed)
    assert isinstance(again, prog.Action)
    assert again.proposal.operation == resumed.proposal.operation
    assert again.proposal.content == resumed.proposal.content
    assert b'"recovery"' not in current.pack()
    body = None
    patch: InventoryRepair | None = None

    def verify_build(live: Lane, packet: Registration) -> None:
        if patch is not None:
            lane = Slice(
                live.ticket, tuple(live.entries), tuple(live.rows), live.tip, ()
            )
            patch.verify(packet, Snapshot((lane,), (), {}))

    start_slot, protocol = 12, PROTOCOL
    if recover:
        previous_lane = new
        # No access to the first invalid response or its request.
        prior_prefix = Journal.read(
            prior.order,
            old.ticket,
            tuple(old.entries[:24]),
            books.records[:-1],
            expected=prior.scope,
            head=old.entries[23].head,
            policy=POLICY,
            registration=prior,
        )
        link, body = _reordered(
            previous_lane, stream, resumed, books, prior_prefix, returned=recheck
        )
        failed_journal = previous_lane.recover()
        assert failed_journal.steps[0].state == "failed"
        debit = draft.spent + books.consumed + previous_lane.spent

        def resume_packet(binding: Recovery) -> Registration:
            return enroll(
                "verified",
                previous_lane.order.closes,
                origin,
                approved.model_copy(update={"recovery": binding}),
                debit,
            )

        with pytest.raises(ValueError):
            failed_id = books.transfer().failed
            resume_packet(link.model_copy(update={"operation": failed_id}))
        for mismatch in (
            {"request": digest("other")},
            {"operation": uuid4()},
            {"output": digest("mismatch")},
            {"decision": "usable" if recheck else "returned"},
        ):
            wrong_lane = start(resume_packet(link.model_copy(update=mismatch)))
            wrong_inventory = freeze_lane(wrong_lane, closed)
            with pytest.raises(ValueError):
                step(wrong_lane, wrong_inventory.key, closed, body)
            assert not wrong_lane.rows and not wrong_lane.spent

        current = resume_packet(link)
        assert current.continuation and current.continuation.review == books.transfer()
        assert current.budget.total == current.order.total_nano - debit
        new = start(current)
        after = freeze_lane(new, closed)
        assert new.position == 3
        patch = InventoryRepair(
            version="reviewed-inventory-repair-v1",
            schema_revision="r6ko0177",
            manifest=digest("manifest"),
            seal=current.seal,
            issuer=current.deployment,
            execution=digest("reviewed release")[:40],
            inventory=new.tip,
            checksum=new.entries[2].checksum,
            product=link.product,
            authorization=digest("authorization"),
            security=digest("security"),
            compatibility=digest("compatibility"),
            readback=digest("readback"),
            observed=new.now,
            until=current.order.closes,
        )
        assert patch.current(current, patch.execution, new.now) == current.deployment
        verify_build(new, current)
        for altered in (None, body + b" ", b"{}"):
            with pytest.raises(ValueError):
                step(new, after.key, closed, altered)
        mark = step(new, after.key, closed, body)
        assert isinstance(mark, prog.Checkpoint) and mark.kind == "inputs"
        new.append("inputs", 7, mark.payload, mark.proof)
        verify_build(new, current)
        replayed = new.recover()
        assert replayed.position == 12 and not new.rows and not new.spent
        assert replayed.prefix == current.continuation.execution_positions
        assert replayed.carried == (*books.transfer().operations, link.operation)
        assert replayed.review_protocol == KEY_ORDER
        second_lane = Lane(current.order, 2, digest("second"), registration=current)
        second_journal = second_lane.recover()
        assert second_journal.review_protocol == KEY_ORDER and not second_journal.prefix
        with pytest.raises(ValueError):
            prog.compare(replayed, resumed.proposal, POLICY)
        proposal = step(new, after.key, closed, body)
        assert isinstance(proposal, prog.Action) and proposal.proposal.slot == 13
        assert step(new, after.key, closed, body) == proposal
        assert previous_lane.recover() == failed_journal
        start_slot, protocol = 13, KEY_ORDER

    history = None
    tested = None
    if recheck:
        assert recover and body and current.continuation
        source, original_grant, paid_lane = new, after, previous_lane
        sc146 = current
        grant = current.continuation
        assert grant.recovery and grant.recovery.decision == "returned"
        for idx in range(13, 19):
            action = step(source, after.key, closed, body)
            assert isinstance(action, prog.Action) and action.proposal.slot == idx
            answer_slot(source, action, KEY_ORDER)
        failure = step(source, after.key, closed, body)
        assert isinstance(failure, prog.Action) and failure.proposal.slot == 19
        original_task = candidate(stream, protocol=KEY_ORDER)
        valid = named(simulated(stream, original_task, "clean"))
        original_task.decode(valid)
        broken = named(simulated(stream, original_task, "clean"))
        broken["decisions"][0]["checked"][0]["excerpt"] = "Missing excerpt."
        _invalid(source, failure, encoded(broken))

        def statement_for(lane: Lane) -> Statement:
            reg = lane.registration
            assert reg
            return Statement(
                reg.seal,
                reg.budget.key,
                None,
                {r.operation: reg.budget.total for r in lane.rows if r.issued},
                tuple(r.binding() for r in lane.rows),
            )

        extra = RecheckBooks.from_ledger(
            sc146,
            source.ticket,
            source.tip,
            tuple(source.rows),
            statement_for(source),
            POLICY,
        )
        assert extra.consumed == 6 * 15000 and extra.records[-1].state == "invalid"
        assert paid_lane.registration
        original_books = RecoveryBooks.from_ledger(
            paid_lane.registration,
            paid_lane.ticket,
            paid_lane.tip,
            tuple(paid_lane.rows),
            statement_for(paid_lane),
            POLICY,
            grant.recovery,
        )
        debit += extra.consumed
        current = enroll(
            "scoped",
            sc146.order.closes,
            origin,
            grant.model_copy(update={"recheck": extra.transfer()}),
            debit,
        )
        assert current.budget.total == current.order.total_nano - debit
        extra.verify(current, POLICY, (), books, original_books)
        new = start(current)
        after = freeze_lane(new, closed)
        assert original_grant.common == after.common
        assert original_grant.denominator == after.denominator
        # Exactly through 18. The invalid 19 contributes only its ledger entry.
        trail = Journal.read(
            sc146.order,
            source.ticket,
            tuple(source.entries[:-3]),
            tuple(source.rows[:-1]),
            head=source.entries[-4].head,
            expected=sc146.scope,
            policy=POLICY,
            registration=sc146,
        )
        history = Rechecked(trail, source.rows[-1])
        for invalid in (
            None,
            replace(history, history=source.recover()),
            replace(history, history=replace(trail, review_protocol=SCOPED_REVIEW)),
            replace(history, history=replace(trail, steps=trail.steps[::-1])),
            replace(
                history,
                failed=history.failed.model_copy(update={"request": digest("foreign")}),
            ),
            replace(history, failed=history.failed.model_copy(update={"consumed": 1})),
        ):
            with pytest.raises(ValueError):
                step(new, after.key, closed, body, invalid)
        assert not new.rows and not new.spent
        mark = step(new, after.key, closed, body, history)
        assert isinstance(mark, prog.Checkpoint) and mark.kind == "inputs"
        new.append("inputs", 7, mark.payload, mark.proof)
        replayed = new.recover()
        assert replayed.position == 18 and not replayed.steps
        assert current.continuation
        assert replayed.prefix == current.continuation.execution_positions
        assert replayed.review_protocol == SCOPED_REVIEW
        assert replayed.recheck_key == extra.key
        assert replayed.carried[-6:] == extra.transfer().operations
        if unchanged:
            from unittest import mock

            from game_market_intel.services import experiment_linked_worker as runner

            # The inherited return and the failed historical review stay paid.
            # Reconstruct twice from the actual journal with fresh workers.
            assert stream.rows == stream.finals[0].readings
            assert stream.steps[4] and stream.steps[4].decision == "returned"
            signed = replayed.checkpoints[2]
            witness = mock.Mock(proof=signed.evidence, checksum=signed.checksum)
            lane = Slice(new.ticket, tuple(new.entries), (), new.tip, ())
            snap = Snapshot((lane,), (), {})
            for stale in (False, False, True):
                worker = mock.Mock(ticket=new.ticket)
                worker.lease.head = new.tip
                bridge = worker.bridge
                bridge.registration = current
                bridge.policy = POLICY
                bridge.clock.return_value = new.now
                bridge.snapshot.return_value = (
                    Snapshot((replace(lane, head=digest("drift")),), (), {})
                    if stale
                    else snap
                )
                inventory, client = mock.Mock(), mock.Mock()
                inventory.approved.return_value = after.key

                def execute() -> str:
                    return runner.perform(
                        worker,
                        inventory,
                        client,
                        snap,
                        new.recover(),
                        mock.Mock(),
                        new.ticket.deadline,
                        mock.Mock(),
                        lambda key: step(new, key, closed, body, history),
                        mock.Mock(),
                    )

                with (
                    mock.patch.object(runner, "reviewed", return_value=witness),
                    mock.patch.object(runner, "independent") as readback,
                ):
                    if stale:
                        with pytest.raises(PermissionError, match="Unconfirmed"):
                            execute()
                    else:
                        assert execute() == "failed"
                    readback.assert_called_once_with(
                        bridge, bridge.snapshot.return_value
                    )
                client.assert_not_called()
                worker.prepare.assert_not_called()
                worker.checkpoint.assert_not_called()
                assert new.recover() == replayed and not new.rows and not new.spent
            assert extra.consumed == source.spent == 6 * 15000
            assert old.recover() == closed
            return None
        retry = step(new, after.key, closed, body, history)
        assert isinstance(retry, prog.Action) and retry.proposal.slot == 19
        assert retry == step(new, after.key, closed, body, history)
        assert retry.proposal.operation != failure.proposal.operation
        assert retry.proposal.request and failure.proposal.request
        old_wire = failure.proposal.request.envelope
        assert retry.proposal.request.envelope["input"] != old_wire["input"]
        assert retry.proposal.checksum != failure.proposal.checksum
        tested = RecheckFixture(
            origin,
            old,
            paid_lane,
            source,
            failure,
            valid,
            current,
            new,
            body,
            original_grant,
            after,
            retained,
            history,
            extra,
        )
        patch = None
        start_slot, protocol = 19, SCOPED_REVIEW

    for idx in range(start_slot, 24):
        action = step(new, after.key, closed, body, history)
        assert isinstance(action, prog.Action) and action.proposal.position == idx
        answer_slot(new, action, protocol)
        verify_build(new, current)
    seal = step(new, after.key, closed, body, history)
    assert isinstance(seal, prog.Checkpoint) and seal.kind == "pair"
    header, _, _ = seal.payload.partition(b"\n")
    assert len(header) <= (2048 if recheck else 1024)
    assert (b'"recovery"' in header) == recover
    assert (b'"extension"' in header) == recheck
    new.mark(seal)
    pair = step(new, after.key, closed, body, history)
    assert isinstance(pair, Case)
    result = pair.restore(new.now)
    assert result.result.delivery.first_visible and result.baseline == ref.baseline
    assert tuple(r.slot for r in new.rows) == tuple(range(start_slot, 24))
    assert {r.operation for r in old.rows}.isdisjoint(r.operation for r in new.rows)
    if all_languages:
        assert tuple(row.state for row in new.rows) == ("answered",) * 5
        assert new.spent == 5 * 15000
    else:
        paid_count = 1 if recheck else 4 if recover else 5
        assert new.spent == paid_count * 15000
    # Simulate the later worker with only the sealed new ticket and its pins.
    address = Destination(origin, current, data.key, current.seal)
    lane = Slice(new.ticket, tuple(new.entries), tuple(new.rows), new.tip, ())
    assert (
        restore(address, lane, POLICY, head=new.tip, approval=after.key, at=new.now)
        == pair
    )
    with pytest.raises(ValueError):
        restore(address, lane, POLICY, head=new.tip, approval=before.key, at=new.now)
    assert old.recover() == closed
    assert old.spent == books.consumed
    return tested


def test_recheck_redelivery_binds_the_original_settlements() -> None:
    case = recheck_fixture()
    current = case.current
    new = case.new
    closed = new.recover()
    previous = case.source.recover()
    assert previous.steps[-1].state == "failed"
    assert closed.position == 23 and closed.ticket.stopped
    states = tuple(s.ledger.state for s in closed.steps)
    assert states == ("answered",) + ("skipped",) * 4
    assert not set(closed.prefix).intersection(r.operation for r in new.rows)
    assert case.books.consumed == case.source.spent == 6 * 15000
    assert case.old.spent + case.paid.spent + case.source.spent == 14 * 15000
    assert new.spent == 15000
    with pytest.raises(ValueError):
        prog.compare(closed, case.failure.proposal, POLICY)
    first = new.rows[0]
    for prior in (case.source.rows[-1], case.paid.rows[0], case.source.rows[0]):
        substituted = first.model_copy(update={"operation": prior.operation})
        with pytest.raises(ValueError, match="reused observation"):
            Journal.read(
                current.order,
                new.ticket,
                tuple(new.entries),
                (substituted, *new.rows[1:]),
                expected=current.scope,
                head=new.tip,
                policy=POLICY,
                registration=current,
            )
