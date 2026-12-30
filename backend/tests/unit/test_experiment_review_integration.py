"""Read back one synthetic light ballot run through the native panel journal."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from time import perf_counter_ns
from typing import TYPE_CHECKING, Literal
from unittest.mock import patch
from uuid import UUID, uuid4, uuid5

import pytest

from game_market_intel.research_reports.blind_wire import BlindWireError
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Kind,
    Step,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    ORDERED_FEES,
    OrderedHistory,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
)
from game_market_intel.research_reports.quality_pair.experiment_review_budget import (
    ReviewHistory,
)
from game_market_intel.research_reports.quality_pair.experiment_review_decision import (
    Conclusion,
)
from game_market_intel.research_reports.quality_pair.experiment_review_evidence import (
    Claim,
    EvidenceSet,
    Objection,
    Observation,
    SourceReading,
)
from game_market_intel.research_reports.quality_pair.experiment_review_roster import (
    historical_pin,
)
from game_market_intel.research_reports.quality_pair.experiment_review_sources import (
    Coverage,
    locate,
    review_positions,
)
from game_market_intel.research_reports.quality_pair.experiment_review_wire import (
    ReviewWire,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    CitedPanel,
    Round,
    _texts,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    request_expansion,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services import experiment_observation
from game_market_intel.services import experiment_panel as panel
from game_market_intel.services import experiment_review_audit as review
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_panel_preflight import _sides
from game_market_intel.services.experiment_review_preview import ReviewPreview
from tools.verification import citation_panel_fixture as probe
from tools.verification.experiment_journal_audit import fixture

if TYPE_CHECKING:
    from test_experiment_accounting import balances
    from test_experiment_panel_blocks import _accept, _adapt
    from test_experiment_panel_bytes import _sdk_body
    from test_experiment_panel_cell import _history
    from test_experiment_panel_choice import from_citation
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_relations import linked_answer
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_accounting import balances
    from tests.unit.test_experiment_panel_blocks import _accept, _adapt
    from tests.unit.test_experiment_panel_bytes import _sdk_body
    from tests.unit.test_experiment_panel_cell import _history
    from tests.unit.test_experiment_panel_choice import from_citation
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_relations import linked_answer
    from tests.unit.test_experiment_progress import POLICY, Storage


class _TimedStorage(Storage):
    """Use one monotonic timeline from opening through the last checkpoint."""

    def __init__(self, target: CitedPanel) -> None:
        super().__init__(target.batch, 0, target.key, registration=target.registration)
        self.ticket = self.ticket.model_copy(update={"opens": target.opened})
        self.now = target.opened
        self.started = perf_counter_ns()

    def clock(self) -> datetime:
        elapsed = (perf_counter_ns() - self.started) // 1000
        at = self.ticket.opens + timedelta(microseconds=elapsed)
        assert self.now <= at < self.ticket.deadline
        return at

    def append(self, kind: Kind, pos: int, data: bytes, pin: str) -> None:
        self.now = self.clock()
        item = Entry(
            ticket=self.ticket.ticket,
            seq=len(self.entries) + 1,
            kind=kind,
            position=pos,
            prior=self.tip,
            evidence=pin,
            checksum=sha256(data).hexdigest(),
            head=self.tip,
            recorded=self.now,
            worker=None if kind == "response" else self.agent,
            generation=None if kind == "response" else 1,
            content=data,
        )
        self.tip = item.computed_head()
        self.entries.append(item.model_copy(update={"head": self.tip}))

    def send(self, action: Action) -> tuple[Journal, Action]:
        p = action.proposal
        assert action.head == self.tip and p.position == self.position + 1
        assert action.kind == "prepare" and p.request and p.checksum
        p.check(POLICY)
        self.append("request", p.position, p.content, p.proof)
        maximum = charges()[p.slot - 1]
        reserve = Posting(
            reason="reserve",
            account_day=self.now.date(),
            held_change=maximum,
            spent_change=0,
            prior=balances(0, self.spent, 0),
            balances=balances(maximum, self.spent, 1),
        )
        row = Record(
            study=self.order.rules.study,
            owner=self.order.owner,
            approval=self.order.approval,
            sample=p.sample,
            operation=p.operation,
            slot=p.slot,
            pin=p.proof,
            request=p.checksum,
            issued=self.now,
            dispatched=None,
            response=None,
            state=None,
            consumed=None,
            evidence=None,
            bill=None,
            postings=(reserve,),
        )
        self.rows.append(row)
        if p.position == 17:
            reserved = compare(self.recover(), p, POLICY)
            assert isinstance(reserved, Action) and reserved.kind == "reserved"
        data = p.operation.bytes + bytes.fromhex(p.checksum)
        self.append("dispatch", p.position, data, p.proof)
        self.rows[-1] = row.model_copy(update={"dispatched": self.now})
        journal = self.recover()
        unknown = compare(journal, p, POLICY)
        assert isinstance(unknown, Action) and unknown.kind == "unknown"
        return journal, unknown

    def settle(
        self,
        journal: Journal,
        unknown: Action,
        rid: str,
        answer: str,
        seal: str,
        target: CitedPanel,
    ) -> None:
        p = unknown.proposal
        assert p.request and journal.head == self.tip
        # Reuse the original storage envelope only after checking both formats.
        raw = {
            **fixture(1)[1].bill,
            "id": rid,
            "status": "completed",
            "metadata": p.request.envelope["metadata"],
            "store": False,
            "background": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                dict(
                    type="message",
                    status="completed",
                    content=[dict(type="output_text", text=answer)],
                )
            ],
        }
        observed = experiment_observation.inspect(
            journal, unknown, raw, POLICY, panel=target
        )
        assert observed.state == "answered" and observed.actual == 15_000
        assert observed.document and observed.document.review_seal == seal
        assert observed.binding == {"request": p.checksum, "response_id": rid}
        response = sha256(rid.encode()).hexdigest()
        row = self.rows[-1].model_copy(update={"response": response})
        self.rows[-1] = row
        bound = self.recover()
        invoice, content = observed.settlement(bound)
        proof = sha256(content).hexdigest()
        assert invoice["evidence"] == proof
        self.append("response", p.position, content, proof)
        self.spent += observed.actual
        (reserve,) = row.postings
        final = Posting(
            reason="settle",
            account_day=reserve.account_day,
            held_change=-reserve.held_change,
            spent_change=observed.actual,
            prior=reserve.balances,
            balances=balances(0, self.spent, 0),
        )
        self.rows[-1] = row.model_copy(
            update=dict(
                state="answered",
                consumed=observed.actual,
                evidence=proof,
                bill=invoice["bill"],
                postings=(reserve, final),
            )
        )
        if p.position == 17:
            restored = self.recover()
            done = compare(restored, p, POLICY)
            assert isinstance(done, Step) and done.state == "done"
            with pytest.raises(ValueError, match="Missing confirmed binding"):
                observed.settlement(restored)
            assert self.spent == 150_000
            assert [e.kind for e in self.entries if e.position == 17] == [
                "request",
                "dispatch",
                "response",
            ]


def _books(prior: OrderedHistory) -> ReviewHistory:
    """Synthetic predecessor IDs except the five actual ordered fixture rows."""
    assert tuple(row.paid for row in prior.entries) == ORDERED_FEES

    def operation(label: str, position: int) -> UUID:
        issued = uuid5(prior.study, label)
        return uuid5(issued, f"blind-v1/{position}")

    return ReviewHistory(
        tuple(uuid5(prior.study, f"research/{n}") for n in range(45)),
        (
            operation("prior", 1),
            operation("combined", 1),
            *(v.operation for v in prior.entries),
            operation("citation", 4),
        ),
        (operation("unresolved", 1), *(operation(f"unknown/{n}", 4) for n in range(5))),
    )


def _register(target: CitedPanel) -> tuple[Coverage, EvidenceSet]:
    claims = []
    sources = []
    conclusions = []
    # Cover each frozen criterion. A simulated support is not an
    # independent determination of a report's semantic quality.
    # Enumerate actual editions independently of the coverage validator.
    exclusions = []
    by_side: dict[tuple[int, str], list[Hash]] = {}
    saved = [case.restore(target.opened) for case in target.cases]
    for unit in range(1, 12):
        game = (unit // 3) % 2
        case = target.cases[game]
        subject = case.key
        stage: Round = "raw" if unit >= 6 else "first_visible"
        language = tuple(LOCALE)[unit % 3]
        texts = _texts(saved[game], stage, language)
        assert texts
        for candidate in (True, False):
            readings = texts.other if candidate else texts.base
            if not readings:
                assert candidate and stage == "raw"
                assert texts.statuses[1] == "not_applicable"
                omitted = digest(
                    [subject, stage, language, "candidate", texts.other_pin]
                )
                exclusions.append(
                    (omitted, digest(["no-revision", omitted, texts.base_pin]))
                )
                continue
            material = texts.other_pin if candidate else texts.base_pin
            side: Literal["candidate", "control"] = (
                "candidate" if candidate else "control"
            )
            scope = digest([subject, unit, stage, language, side, material])
            edition = next(v for v in readings if v.language == language)
            for rubric, entry in enumerate(case.plan.inventory):
                sn, pn, ref = next(
                    (s, p, r)
                    for s, section in enumerate(edition.sections)
                    for p, line in enumerate(section.paragraphs)
                    for r in line.supporting
                    if r in entry.supporting
                )
                key = digest([scope, entry.key])
                claim = Claim(
                    unit=unit,
                    side=side,
                    rubric=rubric,
                    claim=key,
                    subject=subject,
                    scope=scope,
                    locations=(key,),
                )
                location, origin = locate(case, claim, language, sn, pn, ref)
                claims.append(claim.model_copy(update={"locations": (location,)}))
                sources.append(
                    Observation(
                        claim=key,
                        subject=subject,
                        scope=scope,
                        location=location,
                        origin=origin,
                        upstream=digest(["synthetic original", origin]),
                        direction="support",
                    )
                )
                conclusions.append(
                    Conclusion(key=digest([key, "finding"]), game=game, depends=(key,))
                )
                by_side.setdefault((unit, side), []).append(key)
    for unit in range(1, 6):
        final = by_side.get((unit + 6, "candidate"), by_side[unit + 6, "control"])
        conclusions.append(
            Conclusion(
                key=digest(["across rounds", unit]),
                game=unit // 3,
                depends=(*by_side[unit, "candidate"], *final),
            )
        )
    coverage = Coverage(
        basis="applicable-v2",
        required=tuple(row.key for row in claims),
        excluded=tuple(exclusions),
        dependencies=digest([c.model_dump(mode="json") for c in conclusions]),
    )
    # Keep the raw records fixed. Only the response to the objection varies.
    item = claims[0]
    first = SourceReading(
        subject=item.subject,
        scope=item.scope,
        claim=item.claim,
        original=digest("observed count"),
        location=digest("initial record"),
        actual=9,
        minimum=10,
    )
    second = first.model_copy(
        update={
            "original": digest("independent count"),
            "location": digest("correction record"),
            "actual": 10,
            "corrects": (first.location,),
        }
    )
    issue = Objection(
        target=item.key, locations=(first.location,), rebuttal=(second.location,)
    )
    return coverage, EvidenceSet(
        claims=tuple(claims),
        observations=(*sources, first.observation(), second.observation()),
        readings=(first, second),
        objections=(issue,),
        conclusions=tuple(conclusions),
    )


def _before_correction(source: EvidenceSet) -> EvidenceSet:
    issue = source.objections[0].model_copy(update={"rebuttal": ()})
    return source.model_copy(update={"objections": (issue,)})


type Witnessed = tuple[review.ReviewRun, tuple[Hash, ...], Hash, tuple[Hash, ...]]


@pytest.fixture(scope="module")
def witnessed(tmp_path_factory: pytest.TempPathFactory) -> Witnessed:
    witness_dir = tmp_path_factory.mktemp("review-witnesses")
    source = probe._original(uuid4(), uuid4())
    gap = timedelta(hours=1)
    old = probe._projection(source, uuid4(), source.batch.closes + gap, ORDERED).build()
    current = probe._projection(source, uuid4(), old.batch.closes + gap, CHOICE)
    fresh = replace(current.build(), execution=digest("light draw"), blocks=True)
    prior, frames = _history(old, probe.ordered_rows(old, uuid4(), history="b" * 64))
    inherited = verify_cell(old, fresh, prior, frames, POLICY)
    target = replace(fresh, inherited=inherited)
    store = _TimedStorage(target)
    books = _books(prior)
    coverage, evidence = _register(target)
    ids = tuple(f"resp_fixture_{store.ticket.ticket.hex}_{n}" for n in range(4, 37))
    contexts = tuple(digest(["private-context-v1", rid]) for rid in ids)
    registration = review.Registration(
        panel=target.key,
        allocation=target.allocation(),
        ticket=store.ticket.ticket,
        contexts=contexts,
        inherited=historical_pin(inherited, books.paid, ordered=prior),
        history=books.commitment,
        evidence=evidence.discovery,
        coverage=coverage,
        witness=review.witness_scope(store.ticket),
    )
    anchor = witness_dir / "registration"
    with anchor.open("x", encoding="ascii") as stream:
        stream.write(registration.commitment)
    pins: list[Hash] = []
    cuts: list[Hash] = []
    held: list[Hash] = []

    def prefix() -> review.ReviewRun:
        return review.ReviewRun(
            registration,
            target,
            inherited,
            books,
            evidence,
            store.ticket,
            tuple(store.entries),
            tuple(store.rows),
            store.tip,
            tuple(pins),
            tuple(cuts),
        )

    expected = anchor.read_text(encoding="ascii")
    _check_empty_run(prefix(), store.clock())
    preview = ReviewPreview.measure(
        prefix(), POLICY, expected=expected, at=store.clock()
    )
    receipt = witness_dir / "preview"
    with receipt.open("x", encoding="ascii") as stream:
        stream.write(preview.commitment)
    assert len(preview.probes) == len({p[0] for p in preview.probes}) == 66
    assert all(0 < size < original for _, original, size in preview.probes)
    assert not store.entries and not store.rows and int(store.spent) == 0
    start = panel.advance(target, store.recover(), POLICY)
    assert isinstance(start, Checkpoint) and start.kind == "panel"
    store.mark(start)
    action: Action | Checkpoint | panel.Reviewed
    for n in range(1, 37):
        journal = store.recover()
        if n > 3 and n % 3 == 0:
            saved = tuple(
                (witness_dir / str(i)).read_text(encoding="ascii")
                for i in range(1, n // 3)
            )
            action = replace(prefix(), cuts=saved).proceed(
                POLICY, expected=expected, at=store.clock()
            )
        else:
            action = panel.advance(target, journal, POLICY)
        assert isinstance(action, Action)
        proposal = action.proposal
        assert proposal.position == n
        assert proposal.operation == uuid5(store.ticket.ticket, f"blind-v1/{n}")
        request = proposal.request
        if n <= 3 or (n % 3 == 0 and n != 18):
            assert action.kind == "skip" and request is None
            if n <= 3:
                assert proposal.proof == prior.reference(target.key, n)
            store.record(action)
            assert not store.rows[-1].postings
            continue
        assert action.kind == "prepare" and request and request.nonce
        state = prefix()
        pin = receipt.read_text(encoding="ascii")
        if n == 4:
            _check_preview_failures(state, preview, pin, action, store.clock())
        if n == 18:
            with pytest.raises(ValueError, match=r"^Incomplete light prefix\.$"):
                preview.prepare(
                    replace(state, cuts=state.cuts[:-1]),
                    action,
                    POLICY,
                    expected=pin,
                    at=store.clock(),
                )
        ask, wire = preview.prepare(
            state, action, POLICY, expected=pin, at=store.clock()
        )
        assert ask.key == proposal.proof
        assert wire == ReviewWire.build(ask, proposal.operation, synthetic=True)
        light = wire.envelope
        native = request.envelope
        assert light["text"]["format"]["name"] == "BoundLocationsV2"
        assert native["text"]["format"]["name"] == "ChoiceResponse"
        common = {"metadata", "text"}
        assert {k: v for k, v in light.items() if k not in common} == {
            k: v for k, v in native.items() if k not in common
        }
        for packet in (native, light):
            meta = packet["metadata"]
            assert meta["gml_operation_id"] == str(proposal.operation)
            assert meta["gml_stage"] == "synthesis"
            assert meta["gml_request_sha256"] == digest(
                {k: v for k, v in packet.items() if k != "metadata"}
            )
        assert native["metadata"] != light["metadata"]
        body = _sdk_body(light)
        if n == 4:
            for changed in (body[:-1] + b" ", _sdk_body(native)):
                with pytest.raises(BlindWireError, match="^sdk_body$"):
                    wire.check(ask, proposal.operation, changed)
            assert int(store.spent) == 0 and not any(r.postings for r in store.rows)
        wire.check(ask, proposal.operation, body)
        prepared = store.clock()
        sent, unknown = store.send(action)
        started = store.clock()
        received = wire.received(ask, proposal.operation, body)
        answer = linked_answer(received, disagree=n == 17)
        # One first-delivery criterion differs in both independent fixtures.
        if n in (4, 5, 13, 14):
            assignment = ask.packet.assignment
            assert assignment.display.stage == "first_visible"
            assert assignment.display.language == "zh-CN"
            control = "right" if assignment.candidate == "left" else "left"
            marks = answer.right if control == "right" else answer.left
            assert marks[-1].points == 2
            last = marks[-1].model_copy(update={"points": 1})
            answer = answer.model_copy(update={control: (*marks[:-1], last)})
        value = _adapt(from_citation(_answer(ask.packet, answer)))
        text = encoded(value)
        answered = store.clock()
        assert _accept(light, value) and _accept(native, value)
        reply, pin = review.receive(
            ask, proposal, body, text, synthetic=target.synthetic
        )
        assert wire.decode(ask, proposal.operation, body, text) == reply
        assert reply == answer
        pins.append(pin)
        case = next(c for c in target.cases if c.inputs.spec.sample == ask.sample)
        sealed = ask.packet.seal(
            case.plan, reply, expected=ask.packet.key, context=contexts[n - 4]
        )
        verified = store.clock()
        store.settle(sent, unknown, ids[n - 4], text, sealed.key, target)
        row = store.rows[-1]
        assert row.issued and row.dispatched
        assert prepared <= row.issued <= row.dispatched <= started
        assert started <= answered <= verified <= store.entries[-1].recorded
        assert [p.reason for p in store.rows[-1].postings] == ["reserve", "settle"]
        if n % 3 == 2:
            unit = (n - 1) // 3
            checkpoint = prefix()
            witness = checkpoint.witness(POLICY, expected=expected, at=store.clock())
            with (witness_dir / str(unit)).open("x", encoding="ascii") as stream:
                stream.write(witness)
            cuts.append(witness)
            if unit == 1:
                silent = evidence.model_copy(update={"objections": ()})
                cut = replace(checkpoint, evidence=silent).witness(
                    POLICY, expected=expected, at=store.clock()
                )
                with (witness_dir / "silent").open("x", encoding="ascii") as stream:
                    stream.write(cut)
                pending = _before_correction(evidence)
                other = replace(checkpoint, evidence=pending).witness(
                    POLICY, expected=expected, at=store.clock()
                )
            else:
                other = witness
            held.append(other)
            path = witness_dir / f"pending-{unit}"
            with path.open("x", encoding="ascii") as stream:
                stream.write(other)

    finish = panel.advance(target, store.recover(), POLICY)
    assert isinstance(finish, Checkpoint) and finish.kind == "review"
    store.mark(finish)
    result = panel.advance(target, store.recover(), POLICY)
    assert isinstance(result, panel.Reviewed)
    assert len(pins) == len(result.history) == 23 and len(cuts) == 11
    assert store.spent == 345_000 and len(result.assessment.results) == 12
    assert len(store.rows) == len({r.operation for r in store.rows}) == 36
    units = result.assessment.results
    dispute = units[5]
    others = (*units[1:5], *units[6:])
    assert units[0] == inherited.result
    assert dispute.pair and dispute.pair.ruling is None and dispute.relationship_dispute
    assert all(not u.relationship_dispute for u in others)
    paid = tuple(r for r in store.rows if r.postings)
    for row, vote in zip(paid, result.history, strict=True):
        assert row.pin == vote.request and row.binding() == vote.accounting
    run = prefix()
    witnesses = tuple(
        (witness_dir / str(i)).read_text(encoding="ascii") for i in range(1, 12)
    )
    assert witnesses == run.cuts
    assert expected == anchor.read_text(encoding="ascii")
    pending_cuts = tuple(
        (witness_dir / f"pending-{i}").read_text(encoding="ascii") for i in range(1, 12)
    )
    assert tuple(held) == pending_cuts
    saved_cut = (witness_dir / "silent").read_text(encoding="ascii")
    _check_silent_discovery(run, expected, (saved_cut, *witnesses[1:]))
    return run, witnesses, expected, pending_cuts


def _check_silent_discovery(
    run: review.ReviewRun, expected: Hash, cuts: tuple[Hash, ...]
) -> None:
    """A frozen contrary reading survives two agreeing votes and no objection."""
    silent = run.evidence.model_copy(update={"objections": ()})
    branch = replace(run, evidence=silent, cuts=cuts)
    seal = branch.seal(POLICY, expected=expected, witnesses=cuts)
    result = branch.read(POLICY, expected=expected, sealed=seal)
    assert result.scope.findings[0].status() == "unresolved"
    assert not result.permitted(0, "adoption") and result.permitted(1, "adoption")
    assert result.budget.eligible and result.budget.totals["batch"] == (
        82,
        1_765_792_490,
    )
    assert all(item.improved(review=result, expected=seal) for item in result.results)
    assert not request_expansion(
        result.results,
        frozen=tuple(item.plan.key for item in result.results),
        budget=result.budget.net_nano,
        review=result,
        expected=seal,
    )


def _check_empty_run(run: review.ReviewRun, at: datetime) -> None:
    reg, ticket = run.registration, run.ticket.ticket
    limit_error = r"^Different synthetic panel or pricing\.$"
    for previous in (ticket, uuid5(ticket, "blind-v1/4"), uuid5(ticket, "blind-v1/36")):
        ids = previous, *run.history.unresolved[1:]
        history = replace(run.history, unresolved=ids)
        new = reg.model_copy(update={"history": history.commitment})
        other = replace(run, registration=new, history=history)
        with pytest.raises(ValueError, match=limit_error):
            ReviewPreview.measure(other, POLICY, expected=new.commitment, at=at)
    for reused in ("0" * 64, next(iter(run.inherited.identities))):
        new = reg.model_copy(update={"contexts": (reused, *reg.contexts[1:])})
        other = replace(run, registration=new)
        with pytest.raises(ValueError, match=r"^Inactive light preview\.$"):
            ReviewPreview.measure(other, POLICY, expected=new.commitment, at=at)
    wrong = POLICY.model_copy(update={"request_bytes": 1})
    with pytest.raises(ValueError, match=limit_error):
        ReviewPreview.measure(run, wrong, expected=reg.commitment, at=at)


def _check_preview_failures(
    run: review.ReviewRun,
    preview: ReviewPreview,
    pin: Hash,
    action: Action,
    at: datetime,
) -> None:
    rows = preview.probes
    swapped = replace(preview, probes=(rows[1], rows[0], *rows[2:]))
    for other in (swapped, replace(preview, probes=rows[:-1])):
        with pytest.raises(ValueError, match=r"^Changed light preview\.$"):
            other.prepare(run, action, POLICY, expected=pin, at=at)
    # Even a newly pinned reversal must fail reconstruction of the chosen side.
    with pytest.raises(ValueError, match=r"^Changed light direction or size\.$"):
        swapped.prepare(run, action, POLICY, expected=swapped.commitment, at=at)
    with pytest.raises(ValueError, match=r"^Inactive light preview\.$"):
        preview.prepare(run, action, POLICY, expected=pin, at=run.ticket.deadline)
    wrong = replace(action.proposal, operation=uuid5(run.ticket.ticket, "blind-v1/5"))
    request = action.proposal.request
    assert request is not None
    other_seed = request.model_copy(update={"nonce": _sides(run.ticket.ticket, 5)[0]})
    for moved in (wrong, replace(action.proposal, request=other_seed)):
        with pytest.raises(ValueError, match=r"^Wrong light proposal\.$"):
            preview.prepare(
                run, replace(action, proposal=moved), POLICY, expected=pin, at=at
            )
    reordered = request.model_copy(deep=True)
    text = reordered.envelope["text"]
    text["format"] = dict(reversed(text["format"].items()))
    proposal = replace(action.proposal, request=reordered)
    assert proposal == action.proposal and proposal.content != action.proposal.content
    with pytest.raises(ValueError, match=r"^Wrong light request\.$"):
        preview.prepare(
            run, replace(action, proposal=proposal), POLICY, expected=pin, at=at
        )
    foreign = replace(run, ticket=run.ticket.model_copy(update={"ticket": uuid4()}))
    with pytest.raises(ValueError, match=r"^Inactive light preview\.$"):
        preview.prepare(foreign, action, POLICY, expected=pin, at=at)
    with pytest.raises(PermissionError, match=r"^Synthetic review only\.$"):
        preview.prepare(
            run,
            action,
            POLICY.model_copy(update={"synthetic": False}),
            expected=pin,
            at=at,
        )
    # A self-consistent no-call event still has to match the original cell.
    proof = digest("other inherited vote")
    data = proof.encode("ascii")
    skip = run.entries[-1].model_copy(
        update={
            "content": data,
            "checksum": sha256(data).hexdigest(),
            "evidence": proof,
        }
    )
    skip = skip.model_copy(update={"head": skip.computed_head()})
    row = run.records[-1].model_copy(update={"pin": proof, "evidence": proof})
    changed = replace(
        run,
        entries=(*run.entries[:-1], skip),
        head=skip.head,
        records=(*run.records[:-1], row),
    )
    message = r"^Executed request differs from computed next step\.$"
    with pytest.raises(ValueError, match=message):
        preview.prepare(
            changed, replace(action, head=skip.head), POLICY, expected=pin, at=at
        )
    with pytest.raises(ValueError, match=r"^Late light preview\.$"):
        ReviewPreview.measure(run, POLICY, expected=run.registration.commitment, at=at)


def _check_supplemental_quote(run: review.ReviewRun, expected: Hash) -> None:
    # Reconcile the extra check stream against this actual closed synthetic run.
    from game_market_intel.services import experiment_review_charges as checks

    if TYPE_CHECKING:
        import test_experiment_review_charges as sample
    else:
        from tests.unit import test_experiment_review_charges as sample

    extra, body = sample._request(1, "D1", "separate", run.ticket)
    charge_pin = checks.plan_pin(run.ticket, run.history.commitment, expected, (extra,))
    quote = checks.audit_run(
        run,
        registration=expected,
        checks=(extra,),
        wires=(body,),
        expected=charge_pin,
        events=(),
        witness=charge_pin,
        synthetic=True,
    )
    assert quote.state == "pending" and "batch" in quote.over
    assert quote.worst["batch"] == (93, 10_438_031_490)

    # Bind the larger V body to this run, after the same unit's D1. The
    # independent byte allowance cannot make the exhausted scopes eligible.
    issue, raw = sample._request(1, "V", "separate", run.ticket)
    sized = sample._sized_check({"checks": (issue,), "wires": (raw,)}, 0, 282_624)
    pair = (extra, sized["checks"][0])
    limit_pin = checks.plan_pin(
        run.ticket, run.history.commitment, expected, pair, v_limit=282_624
    )
    before_v = run.records
    full = checks.audit_run(
        run,
        registration=expected,
        checks=pair,
        wires=(body, sized["wires"][0]),
        expected=limit_pin,
        events=(),
        witness=limit_pin,
        v_limit=282_624,
        synthetic=True,
    )
    assert full.worst["batch"] == (94, 10_693_107_490)
    assert full.over == quote.over and full.state == "pending"
    assert (full.held_nano, full.spent_nano) == (0, 0)
    assert run.records == before_v

    # A distinct v3 pin meters the final SDK bytes for both duties. Reuse
    # the same run, contexts, operation identifiers, ledger and prior risk.
    limits = checks.CheckLimits()
    sized = sample._sized_check(
        {"checks": (extra, issue), "wires": (body, raw)}, 0, 262_144
    )
    sized = sample._sized_check(sized, 1, 524_288)
    pinned = checks.plan_pin(
        run.ticket,
        run.history.commitment,
        expected,
        sized["checks"],
        sdk_limits=limits,
    )
    assert pinned != limit_pin
    measured = checks.audit_run(
        run,
        registration=expected,
        checks=sized["checks"],
        wires=sized["wires"],
        expected=pinned,
        events=(),
        witness=pinned,
        sdk_limits=limits,
        synthetic=True,
    )
    assert measured == full and run.records == before_v

    # A billing receipt at the exact stop may reconcile the original dispatch.
    # It cannot turn an over-limit proposal into a ballot or resume the run.
    stop = run.ticket.stopped
    assert stop is not None and run.ticket.opens < stop < run.ticket.deadline
    original_day = run.ticket.opens.date()
    reserve = checks.Event(
        operation=extra.operation(run.ticket),
        kind="reserve",
        at=run.ticket.opens,
        body=extra.body,
        posting=sample._posting(None).model_copy(update={"account_day": original_day}),
    )
    send = reserve.model_copy(update={"kind": "dispatch", "posting": None})
    head = send.advance(reserve.advance(charge_pin))
    bill = sample._settle(send, stop + timedelta(days=1))
    assert bill.posting is not None
    posting = bill.posting.model_copy(update={"account_day": original_day})
    bill = bill.model_copy(update={"posting": posting})
    proof = checks.LateReceipt(
        reason="stopped",
        received=stop,
        pin=digest(
            [
                "late-check-bill-v1",
                run.ticket.model_dump(mode="json"),
                head,
                "stopped",
                stop.isoformat(),
                str(send.operation),
                send.body,
                bill.response,
                bill.bill,
            ]
        ),
    )
    before = run.records
    closed = checks.audit_run(
        run,
        registration=expected,
        checks=(extra,),
        wires=(body,),
        expected=charge_pin,
        events=(reserve, send, bill),
        witness=bill.advance(head),
        late=proof,
        synthetic=True,
    )
    assert closed.state == "reconciled" and closed.settled == 1
    assert (closed.spent_nano, closed.held_nano) == (3500, 0)
    assert (closed.over, closed.worst) == (quote.over, quote.worst)
    assert run.records == before and run.ticket.stopped == stop
    for ctx in (run.registration.contexts[0], next(iter(run.inherited.identities))):
        with pytest.raises(ValueError, match="Missing witness or shared context"):
            duplicate = extra.model_copy(update={"context": ctx})
            checks.audit_run(
                run,
                registration=expected,
                checks=(duplicate,),
                wires=(body,),
                expected=charge_pin,
                events=(),
                witness=charge_pin,
                synthetic=True,
            )
    with pytest.raises(ValueError, match="Different ballot or reused response"):
        duplicate_bill = checks.Event(
            operation=extra.operation(run.ticket),
            kind="settle",
            at=run.ticket.opens,
            body=extra.body,
            response=next(r.response for r in run.records if r.response),
        )
        checks.audit_run(
            run,
            registration=expected,
            checks=(extra,),
            wires=(body,),
            expected=charge_pin,
            events=(duplicate_bill,),
            witness=charge_pin,
            synthetic=True,
        )


def test_replay_improvement_and_accounting(witnessed: Witnessed) -> None:
    from game_market_intel.research_reports.quality_pair import (
        experiment_review_sources,
    )
    from game_market_intel.services.experiment_review import ReviewCall

    run, witnesses, expected, held = witnessed
    # Each reconstruction checks its own envelope and codebook for every
    # answered request. Neither is shared between sealing and readback.
    replies = sum(bool(row.postings) for row in run.records)
    assert replies == 23
    with (
        patch.object(
            experiment_review_sources,
            "_Ballot",
            wraps=experiment_review_sources._Ballot,
        ) as ballots,
        patch.object(
            ReviewCall, "envelope", autospec=True, side_effect=ReviewCall.envelope
        ) as envelopes,
    ):
        seal = run.seal(POLICY, expected=expected, witnesses=witnesses)
        assert ballots.call_count == envelopes.call_count == replies
        decision = run.read(POLICY, expected=expected, sealed=seal)
        assert ballots.call_count == envelopes.call_count == 2 * replies
    assert decision.commitment == seal
    _check_supplemental_quote(run, expected)
    legacy = replace(decision, coverage_basis=None)
    assert legacy.commitment != seal and legacy.results == decision.results
    assert not any(legacy.permitted(i, "adoption") for i in range(2))
    assert not request_expansion(
        legacy.results,
        frozen=tuple(item.plan.key for item in legacy.results),
        budget=legacy.budget.net_nano,
        review=legacy,
        expected=legacy.commitment,
    )
    readonly = replace(decision, coverage=None)
    assert readonly.commitment != seal
    assert not any(readonly.permitted(i) for i in range(2))
    book = decision.budget
    assert book.eligible and book.spent_nano == 345_000 and not book.held_nano
    assert book.prior_unresolved_nano == 1_530_456_000
    assert book.net_nano == 12_234_207_510
    assert book.totals["batch"] == (82, 1_765_792_490)
    assert all(decision.permitted(i) for i in range(2))
    assert decision.roster.origin(0, "en") == run.inherited.result.inherited_plan
    results = decision.results
    assert len(results) == 2 and decision.funded(results, book.net_nano)
    for i, item in enumerate(results):
        for pair in item.pairs:
            lang = pair.first.assignment.display.language
            plan = decision.roster.origin(i, lang)
            old, new, _ = pair.read(plan)
            assert old.denominator == new.denominator == 2 * len(plan.inventory)
            assert new.points - old.points == int(lang == "zh-CN")
        assert item.improved(review=decision, expected=seal)
        assert decision.permitted(i, "adoption")
    assert request_expansion(
        results,
        frozen=tuple(item.plan.key for item in results),
        budget=book.net_nano,
        review=decision,
        expected=seal,
    )
    assert decision.evidence.rebuttals()[run.evidence.claims[0].claim] == "valid"
    assert held[0] != witnesses[0] and held[1:] == witnesses[1:]
    pending = replace(run, evidence=_before_correction(run.evidence), cuts=held)
    pending_seal = pending.seal(POLICY, expected=expected, witnesses=held)
    blocked = pending.read(POLICY, expected=expected, sealed=pending_seal)
    assert blocked.budget == decision.budget
    assert not blocked.permitted(0, "adoption") and blocked.permitted(1, "adoption")
    assert blocked.scope.findings[0].status() == "unresolved"
    assert blocked.scope.findings[1:] == decision.scope.findings[1:]
    # Both votes still agree. Withhold the objection entirely. The frozen
    # adverse reading remains available independent of their selections.
    silent = run.evidence.model_copy(update={"objections": ()})
    assert silent.discovery == run.evidence.discovery
    silent.verify_register()
    findings = silent.derive().findings
    assert findings[0].status() == "unresolved"
    assert findings[1:] == blocked.scope.findings[1:]
    first = run.evidence.readings[0]
    assert first.actual is not None and first.actual < first.minimum
    without = silent.model_copy(
        update={"observations": silent.observations[:-2], "readings": ()}
    )
    assert without.discovery != run.registration.evidence
    with pytest.raises(ValueError, match=r"^Unregistered review\.$"):
        replace(run, evidence=without).read(POLICY, expected=expected, sealed=seal)
    for before, after in zip(blocked.results, results, strict=True):
        assert before.pairs == after.pairs
        assert before.improved(review=blocked, expected=pending_seal)
    assert not request_expansion(
        blocked.results,
        frozen=tuple(item.plan.key for item in results),
        budget=book.net_nano,
        review=blocked,
        expected=pending_seal,
    )


def test_verify_obligations_before_accepting_a_review(witnessed: Witnessed) -> None:
    run, witnesses, expected, _ = witnessed
    coverage = run.registration.coverage
    assert coverage is not None
    source = run.evidence
    slots = review_positions(run.panel)
    assert {(u, s) for u, s, _ in slots} == {
        *((u, "control") for u in range(1, 12)),
        *((u, "candidate") for u in range(1, 6)),
    }
    original = next(c for c in source.claims if c.unit == 6)
    for changed in (
        original.model_copy(update={"unit": 1}),
        original.model_copy(update={"side": "candidate"}),
        original.model_copy(update={"subject": run.panel.cases[1].key}),
    ):
        rows = tuple(changed if c is original else c for c in source.claims)
        altered = source.model_copy(update={"claims": rows})
        with pytest.raises(ValueError, match=r"^Incomplete source obligations\.$"):
            coverage.verify(run.panel, altered)
    first = tuple(c for c in source.claims if c.unit < 6)
    ids = {c.claim for c in first}
    deps = tuple(c for c in source.conclusions if set(c.depends) <= ids)
    incomplete = source.model_copy(update={"claims": first, "conclusions": deps})
    # Simultaneous omission in both lists must fail even with new digests.
    skipped = tuple(
        (slots[c.unit, c.side, c.rubric], digest("skipped"))
        for c in source.claims
        if c.unit >= 6
    )
    reduced = Coverage(
        basis=coverage.basis,
        required=tuple(c.key for c in first),
        excluded=coverage.excluded + skipped,
        dependencies=digest([c.model_dump(mode="json") for c in deps]),
    )
    reg = run.registration.model_copy(
        update={"coverage": reduced, "evidence": incomplete.discovery}
    )
    bad = replace(run, evidence=incomplete, registration=reg)
    with pytest.raises(ValueError, match=r"^Missing review side\.$"):
        bad.seal(POLICY, expected=reg.commitment, witnesses=witnesses)
    with pytest.raises(ValueError, match=r"^Missing review side\.$"):
        bad.read(POLICY, expected=reg.commitment, sealed=expected)
    for invalid, reason in (
        (coverage.excluded[1:], "Unaccounted review position"),
        (coverage.excluded * 2, "Incomplete source obligations"),
    ):
        modified = coverage.model_copy(update={"excluded": invalid})
        with pytest.raises(ValueError, match=rf"^{reason}\.$"):
            modified.verify(run.panel, source)


def _assert_exclusion_denied(
    target: CitedPanel, coverage: Coverage, source: EvidenceSet, item: Claim
) -> None:
    # Recompute both declarations, keeping every physical slot accounted
    # for. Even a well-formed exclusion cannot waive an applicable check.
    addr = (item.unit, item.side, item.rubric)
    slot = review_positions(target)[addr]
    claims = tuple(c for c in source.claims if c != item)
    trimmed = source.model_copy(update={"claims": claims})
    forged = coverage.model_copy(
        update={
            "required": tuple(c.key for c in claims),
            "excluded": (*coverage.excluded, (slot, digest(["no-revision", slot]))),
        }
    )
    with pytest.raises(ValueError, match=r"^Unaccounted review position\.$"):
        forged.verify(target, trimmed)


def test_check_reasons_against_frozen_originals(witnessed: Witnessed) -> None:
    run, _, _, _ = witnessed
    coverage = run.registration.coverage
    assert coverage and len(coverage.excluded) == 6
    assert len(coverage.required) == len(review_positions(run.panel))
    coverage.verify(run.panel, run.evidence)
    (slot, _), *rest = coverage.excluded
    wrong = coverage.model_copy(
        update={"excluded": ((slot, digest("unknown reason")), *rest)}
    )
    with pytest.raises(ValueError, match=r"^Unaccounted review position\.$"):
        wrong.verify(run.panel, run.evidence)
    # The source reading contradicts the first claim before the response.
    item = run.evidence.claims[0]
    assert item.key == run.evidence.objections[0].target
    _assert_exclusion_denied(
        run.panel, coverage, _before_correction(run.evidence), item
    )
    condition = next(
        c
        for c in run.evidence.claims
        if c.unit == 6
        and run.panel.cases[0].plan.inventory[c.rubric].dimension == "judgment"
    )
    _assert_exclusion_denied(run.panel, coverage, run.evidence, condition)


def test_revised_side_must_be_registered(
    witnessed: Witnessed, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _, _, _ = witnessed
    # Exercise projection after restoration. No historical wire is re-signed.
    case = run.panel.cases[0]
    material = case.restore(run.panel.opened)
    audit = material.result.audit
    assert audit and not audit.corrections
    old = audit.finals[0]
    fix = replace(
        old,
        review=old.review.model_copy(update={"material_sha256": digest("revision")}),
    )
    archive = audit.model_copy(update={"corrections": (fix,)})
    revised = material.model_copy(
        update={"result": replace(material.result, audit=archive)}
    )
    restore = Case.restore

    def changed(item: Case, at: datetime) -> FixedMaterial:
        return revised if item is case else restore(item, at)

    monkeypatch.setattr(Case, "restore", changed)
    assert run.registration.coverage
    with pytest.raises(ValueError, match=r"^Missing review side\.$"):
        run.registration.coverage.verify(run.panel, run.evidence)
    coverage, updated = _register(run.panel)
    coverage.verify(run.panel, updated)
    assert len(coverage.excluded) == 5
    revision = next(c for c in updated.claims if c.unit == 6 and c.side == "candidate")
    _assert_exclusion_denied(run.panel, coverage, updated, revision)
    assert {
        c.unit for c in updated.claims if c.unit >= 6 and c.side == "candidate"
    } == {6}


def test_require_ordered_light_pair_before_ruling(witnessed: Witnessed) -> None:
    run, cuts, expected, _ = witnessed
    second = next(e for e in run.entries if e.position == 17 and e.kind == "response")
    rows = run.records[:17]
    prefix = replace(
        run,
        ticket=run.ticket.model_copy(update={"stopped": None}),
        records=rows,
        entries=run.entries[: second.seq],
        head=second.head,
        pins=run.pins[: sum(bool(row.postings) for row in rows)],
        cuts=cuts[:4],
    )
    assert rows[-1].state == rows[-2].state == "answered"
    assert sum(len(r.postings) for r in rows) == 20
    at = second.recorded
    item = next(c for c in prefix.evidence.claims if c.unit == 5)
    initial = prefix.evidence.observations
    for field, reason in (
        ("origin", "Different source or cited occurrence"),
        ("subject", "Different evidence binding"),
        ("claim", "Different evidence binding"),
        ("duplicate", "Repeated source location"),
    ):
        facts: tuple[Observation, ...]
        if field == "duplicate":
            facts = (*initial, initial[0])
        else:
            facts = tuple(
                r.model_copy(update={field: digest("other original")})
                if r.location in item.locations
                else r
                for r in initial
            )
        wrong = prefix.evidence.model_copy(update={"observations": facts})
        reg = prefix.registration.model_copy(update={"evidence": wrong.discovery})
        rebound = replace(prefix, registration=reg, evidence=wrong)
        rebound = replace(rebound, cuts=rebound._checkpoints()[:-1])
        with pytest.raises(ValueError, match=rf"^{reason}\.$"):
            rebound.witness(POLICY, expected=reg.commitment, at=at)
        ready_bad = replace(rebound, cuts=rebound._checkpoints())
        with pytest.raises(ValueError, match=rf"^{reason}\.$"):
            ready_bad.proceed(POLICY, expected=reg.commitment, at=at)
    a, b = prefix.pins[-2:]
    assert a != b
    crossed = replace(prefix, pins=(*prefix.pins[:-2], b, a))
    with pytest.raises(ValueError, match=r"^Changed light request or settlement\.$"):
        crossed.witness(POLICY, expected=expected, at=at)
    for bad, reason in (
        (prefix, "Changed pre-ruling evidence"),
        (replace(crossed, cuts=cuts[:5]), "Changed pre-ruling evidence"),
        (
            replace(prefix, pins=prefix.pins[:-1], cuts=cuts[:5]),
            "Missing light request binding",
        ),
        (
            replace(prefix, pins=(*prefix.pins, a), cuts=cuts[:5]),
            "Extra light request binding",
        ),
        (replace(prefix, cuts=(*cuts[:4], cuts[5])), "Changed pre-ruling evidence"),
    ):
        with pytest.raises(ValueError, match=rf"^{reason}\.$"):
            bad.proceed(POLICY, expected=expected, at=at)
    with pytest.raises(ValueError, match=r"^Changed light request or settlement\.$"):
        replace(crossed, cuts=crossed._checkpoints()).proceed(
            POLICY, expected=expected, at=at
        )
    ready = replace(prefix, cuts=cuts[:5])
    changed = ready.ticket.model_copy(
        update={"deadline": ready.ticket.deadline - timedelta(microseconds=1)}
    )
    assert at < changed.deadline
    with pytest.raises(ValueError, match=r"^Unregistered review\.$"):
        replace(ready, ticket=changed).proceed(POLICY, expected=expected, at=at)
    issue = run.evidence.objections[0]
    other = next(c for c in run.evidence.claims if c.key != issue.target)
    assert prefix.registration.coverage
    legacy = prefix.registration.coverage.model_copy(update={"basis": None})
    assert "basis" not in legacy.model_dump(mode="json")
    old = prefix.registration.model_copy(update={"coverage": legacy})
    with pytest.raises(ValueError, match=r"^Read-only historical coverage\.$"):
        replace(prefix, registration=old).witness(
            POLICY, expected=old.commitment, at=at
        )
    with pytest.raises(ValueError, match=r"^Changed pre-ruling evidence\.$"):
        replace(run, registration=old).seal(
            POLICY, expected=old.commitment, witnesses=cuts
        )
    for extra, reason in (
        (issue, "Different or repeated objection target"),
        (
            issue.model_copy(update={"target": digest("foreign")}),
            "Different or repeated objection target",
        ),
        (
            issue.model_copy(update={"target": other.key}),
            "Different challenged observation",
        ),
    ):
        forged = run.evidence.model_copy(update={"objections": (issue, extra)})
        assert forged.discovery == run.registration.evidence
        with pytest.raises(ValueError, match=rf"^{reason}\.$"):
            replace(prefix, evidence=forged).witness(POLICY, expected=expected, at=at)
        with pytest.raises(ValueError, match=rf"^{reason}\.$"):
            replace(ready, evidence=forged).proceed(POLICY, expected=expected, at=at)
    for moment in (at - timedelta(microseconds=1), ready.ticket.deadline):
        with pytest.raises(ValueError, match=r"^Not an open pre-ruling checkpoint\.$"):
            ready.proceed(POLICY, expected=expected, at=moment)
    assert ready.records == rows and ready.entries[-1] == second
    action = ready.proceed(POLICY, expected=expected, at=at)
    assert action.kind == "prepare" and action.proposal.position == 18
    assert action.head == second.head and ready.records == rows


def test_reject_replaced_registration_and_wires(witnessed: Witnessed) -> None:
    run, witnesses, expected, _ = witnessed
    reg = run.registration.model_copy(update={"inherited": digest("other cell")})
    assert reg.commitment != expected
    changed = replace(run, registration=reg)
    with pytest.raises(ValueError, match=r"^Unregistered review\.$"):
        changed.seal(POLICY, expected=expected, witnesses=witnesses)
    first, second, *others = run.pins
    crossed = replace(run, pins=(second, first, *others))
    with pytest.raises(ValueError, match="Changed light request or settlement"):
        crossed.seal(POLICY, expected=expected, witnesses=witnesses)


def test_reject_missing_and_recomputed_cuts(witnessed: Witnessed) -> None:
    run, witnesses, expected, _ = witnessed
    claim = run.evidence.claims[0]
    objection = Objection(target=claim.key, locations=claim.locations)
    changed = run.evidence.model_copy(update={"objections": (objection,)})
    assert changed.discovery == run.registration.evidence
    cuts = replace(run, evidence=changed)._checkpoints()
    assert cuts[0] != witnesses[0] and cuts[1:] == witnesses[1:]
    for replay in (
        replace(run, cuts=run.cuts[1:]),
        replace(run, evidence=changed, cuts=cuts),
    ):
        with pytest.raises(ValueError, match=r"^Changed pre-ruling evidence\.$"):
            replay.seal(POLICY, expected=expected, witnesses=witnesses)
