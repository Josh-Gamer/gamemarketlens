"""A closed inspection carries no new execution authority or response bytes."""

import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from test_experiment_prefix_decision import Context, _case, _decision, _sources

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services.experiment_deployment import Enrollment
from game_market_intel.services.experiment_reference_gate import Original
from game_market_intel.services.experiment_transfer import Window
from tools.experiment_reference_basis import Opening, Seal
from tools.experiment_reference_operator import Evidence


@pytest.fixture
def case(monkeypatch: pytest.MonkeyPatch) -> Context:
    return _case(monkeypatch)


def _read(case: Context, fault: str = "") -> None:
    event, citation, current = case
    view = current.prior
    reg = view.registration
    lookup = Lookup.start(
        reg.order,
        reg.targets[0],
        (),
        expected=reg.scope,
        owner=reg.order.owner,
        at=reg.order.opens,
    )
    prefix = current.prefix
    ticket = Ticket(
        ticket=uuid4() if fault == "ticket" else prefix.ticket,
        binding=lookup.key,
        lane=1,
        opens=lookup.opens,
        deadline=lookup.closes,
        stopped=event.closure.stopped,
    )
    window = Window(reg, ticket, citation.original, citation.archived, event.batch)
    reviewers = (digest(1), digest(2), digest(3))
    prefix = prefix.model_copy(
        update={
            "evaluation": digest([reg.scope, reviewers]),
            "fresh_until": view.trace.receipts[0].issued + timedelta(seconds=120),
        }
    )
    record = prefix.model_dump(mode="json", exclude={"ticket", "operations"})
    stamp = event.closure.stopped
    record.update(
        asof=stamp.isoformat(),
        at=(stamp + timedelta(seconds=5)).isoformat(),
        ledger=event.ledger,
        entries=7,
        answered=2,
        retained=5,
        proof=digest("independent metadata"),
        completed=prefix.key,
        plan=digest("read once"),
        source=digest("reviewed procedure"),
        build="b" * 40,
    )
    if fault in record:
        record[fault] = {
            "generated": event.failed.isoformat(),
            "fresh_until": view.now.isoformat(),
            "asof": (stamp - timedelta(seconds=1)).isoformat(),
            "at": (view.now + timedelta(seconds=1)).isoformat(),
            "retained": 4,
            "entries": "7",
            "answered": 1,
            "proof": "0" * 64,
        }.get(fault, digest("different"))
    if fault == "extra":
        record["unexpected"] = "sensitive synthetic value"
    raw = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("ascii")
    if fault == "duplicate":
        raw = b'{"entries":7,' + raw[1:]
    seal = Seal(
        sha256(raw).hexdigest(),
        digest("read once"),
        digest("reviewed procedure"),
        "b" * 40,
    )
    if fault == "hash":
        raw += b" "
    if fault == "stale":
        view = replace(view, now=view.until)
    restored = seal.restore(
        raw, event, view, Original(window, reviewers), journal=prefix.journal
    )
    assert restored == prefix


def test_restore_without_reacquiring_the_raw_archive(case: Context) -> None:
    _read(case)


@pytest.mark.parametrize(
    "fault",
    [
        "ledger",
        "ticket",
        "postings",
        "generated",
        "fresh_until",
        "completed",
        "collection",
        "rights",
        "evaluation",
        "incident",
        "journal",
        "output",
        "contacts",
        "at",
        "asof",
        "retained",
        "entries",
        "answered",
        "proof",
        "plan",
        "source",
        "build",
        "hash",
        "duplicate",
        "extra",
        "stale",
    ],
)
def test_reject_changed_or_unobserved(case: Context, fault: str) -> None:
    with pytest.raises((ValueError, PermissionError)) as caught:
        _read(case, fault)
    assert "sensitive synthetic value" not in str(caught.value)
    assert caught.value.__context__ is None


def test_draft_then_fresh_operator_observation(case: Context) -> None:
    event, citation, current = case
    suffix = current.suffix
    packet = suffix.target
    clean = packet.model_copy(
        update={
            "version": "paired-registration-v1",
            "continuation": None,
            "budget": Budget.quoted(packet.order, daily=packet.budget.daily),
        }
    )
    pending = replace(
        citation, decisions=citation.decisions.model_copy(update={"carry": "0" * 64})
    )
    sources = _sources(event, current, packet.targets)
    first, second = sources.live
    pending_sources = replace(sources, live=(first, replace(second, generated=None)))
    opening = Opening(
        event,
        current.prior,
        current.prefix,
        current.projections,
        pending_sources,
        pending,
        current.protocol,
        current.common,
        current.directory,
    )
    issued, live = opening.draft(clean)
    with pytest.raises(PermissionError, match="source assignment"):
        opening.sources.preflight(
            issued, digest("wrong"), current.prefix, current.prior
        )
    assert live == citation and issued == packet
    sealed = Enrollment.freeze(issued, opening.sources)
    assert sealed.review(issued) == pending_sources
    assert issued.budget.total == clean.budget.total - event.closure.posted
    with pytest.raises(PermissionError):
        opening.draft(issued)
    request = uuid4()
    decision = _decision(case, request)
    evidence = Evidence(decision, decision.key, packet.trial)
    bound = replace(opening, citation=live)

    def read(source: Opening, approval: str = current.approved) -> None:
        observation = source.observe(
            suffix,
            request=request,
            approved=approval,
            binding=decision.head,
            basis=decision.basis,
            operation=current.operation,
            day_used=0,
            ordinary=0,
            synthetic=True,
        )
        observation.check(evidence, current.prior.now)
        assert observation.decision == decision

    read(bound)
    with pytest.raises(PermissionError):
        read(opening)
    with pytest.raises(PermissionError):
        read(bound, digest("different rights"))
    changed = digest("changed independent evidence")
    for other in (
        replace(bound, protocol=changed),
        replace(bound, common=changed),
        replace(bound, directory=changed),
    ):
        with pytest.raises(PermissionError):
            other.draft(clean)
        with pytest.raises(PermissionError):
            read(other)
    with pytest.raises(PermissionError):
        read(replace(bound, projections=current.projections[::-1]))
    with pytest.raises((ValueError, PermissionError)):
        read(replace(bound, history=replace(current.prior, now=current.prior.until)))
