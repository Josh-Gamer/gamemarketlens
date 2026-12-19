"""One frozen approval covers paired work. Each observation is short lived."""

from dataclasses import replace
from datetime import timedelta
from typing import Literal
from uuid import UUID, uuid4

import pytest
from test_experiment_carry import following, ledger
from test_experiment_native_capacity import proposal
from test_experiment_reference_rights import reference_context

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.services.experiment_carry import quote
from game_market_intel.services.experiment_continuation import Current
from game_market_intel.services.experiment_incident import Incident
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_prefix_decision import (
    Decision,
    InFlight,
    SourceReview,
    confirm,
    evaluate,
    terms,
)
from game_market_intel.services.experiment_reference_rights import Citation

type Context = tuple[Incident, Citation, Current]


def _sources(
    event: Incident, state: Current, targets: tuple[Target, ...]
) -> SourceReview:
    allocation, live = proposal()
    order = state.suffix.target.order
    permits = frozenset(r.permit for r in state.prior.trace.receipts)
    permits |= frozenset(UUID(int=500 + i) for i in range(38 - len(permits)))
    lanes = []
    observations = []
    for i, target in enumerate(targets):
        base = live[i].plan
        plan = base.model_copy(
            update={
                "batch": event.batch,
                "owner": order.owner,
                "study": order.rules.study,
                "opens": order.opens,
                "closes": order.closes,
                "approval": order.approval,
                "target": target,
                "sources": tuple(
                    src.model_copy(update={"expires": order.closes})
                    for src in base.sources
                ),
            }
        )
        observed = replace(live[i], plan=plan)
        if not i:
            observed = replace(
                observed,
                completed=state.prefix.key,
                generated=state.prefix.generated,
                permits=permits,
            )
        observations.append(observed)
        lanes.append(
            allocation.lanes[i].model_copy(
                update={
                    "plan": plan.key,
                    "completed": observed.completed,
                    "original_cutoff": None if i else observed.generated,
                    "inventory_key": inventory(observed.permits),
                }
            )
        )
    selected = allocation.model_copy(
        update={
            "lanes": tuple(lanes),
            "batch": event.batch,
            "prior_permits": inventory(permits),
        }
    )
    return SourceReview(selected, tuple(observations), allocation.ledger)


def _target(packet: Registration, original: Target) -> Target:
    sample = uuid4()
    order = packet.order
    notice = ReleaseNotice(
        version="official-windows-release-v1",
        subject=ReleaseNotice.binding(
            order.owner,
            order.rules.study,
            order.approval,
            sample,
            original.title,
            original.steam,
        ),
        issuer="publisher",
        receipt=digest(["fixture", original.steam]),
        verification_count=1,
        edition="main-game",
        platform="Windows",
        status="full-release",
        checked=order.opens,
        expires=order.closes + timedelta(hours=1),
        released=order.opens.date(),
    )
    return original.model_copy(update={"sample": sample, "notice": notice})


def _case(monkeypatch: pytest.MonkeyPatch) -> Context:
    event, source, state = reference_context(monkeypatch)
    old = state.prior.registration
    assert b"continuation" not in old.pack()
    packet = state.suffix.target
    end = packet.order.closes
    source = replace(
        source, decisions=source.decisions.model_copy(update={"closes": end})
    )
    targets = tuple(_target(packet, item) for item in packet.targets)
    sources = _sources(event, state, targets)
    intent = Continuation(
        ticket=state.ticket,
        origin=state.prefix.ticket,
        original_seal=old.seal,
        operations=state.prefix.operations,
        allocation=sources.order.key,
        paths=tuple(x.path for x in sources.order.lanes),
        terms=terms(source),
        until=end,
    )
    pending = tuple(  # Bind each new sample to its independent release notice.
        choice.model_copy(update={"sample": t.sample, "target": t.key})
        for choice, t in zip(packet.order.selections, targets, strict=True)
    )
    order = packet.order.model_copy(update={"selections": pending})
    draft = Registration(
        version="paired-continuation-v1",
        continuation=intent,
        budget=Budget.quoted(order, daily=packet.budget.daily),
        order=order,
        scope=order.key,
        deployment=packet.deployment,
        targets=targets,
        trial=packet.trial,
    )
    carry = quote(event, state.prior, draft, batch=event.batch)
    new = draft.model_copy(update={"budget": carry.budget})
    assert new.seal == carry.destination
    source = replace(
        source, decisions=source.decisions.model_copy(update={"carry": carry.key})
    )
    assert terms(source) == intent.terms
    state = replace(
        state,
        deadline=end,
        suffix=replace(state.suffix, target=new),
        sample=targets[0].sample,
    )
    approved = source.intersect(state, synthetic=True)
    return event, source, replace(state, approved=approved.key)


def _decision(
    case: Context, request: UUID, outstanding: InFlight | None = None
) -> Decision:
    event, _, state = case
    return evaluate(
        *case,
        request=request,
        binding=digest("opening"),
        basis=digest("owner ledger"),
        sources=_sources(event, state, state.suffix.target.targets),
        outstanding=outstanding,
        synthetic=True,
    )


def test_independent_decision_survives_only_fresh_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event, citation, current = _case(monkeypatch)
    request = uuid4()
    first = _decision((event, citation, current), request)
    assert first.expires == current.suffix.target.order.closes
    assert first.operations == current.prefix.operations
    assert first.expires > current.prior.until
    row = following(current.suffix, 1, 3)
    assert row.sample == current.sample and row.slot == 3
    assert row.operation not in first.operations
    for hours in (3, 6):
        at = current.suffix.target.order.opens + timedelta(hours=hours)
        until = at + timedelta(seconds=30)
        live = replace(
            current,
            suffix=ledger(current.suffix, row),
            prior=replace(current.prior, now=at, until=until),
        )
        verified = _decision((event, citation, live), request)
        confirm(first, verified, approved=first.key, observed=at, audit_until=until)
        with pytest.raises(PermissionError):
            confirm(
                first, verified, approved=first.key, observed=until, audit_until=until
            )
        with pytest.raises(PermissionError):
            confirm(
                first,
                verified,
                approved=digest("foreign"),
                observed=at,
                audit_until=until,
            )


def test_old_tickets_missing_links_and_cross_use_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event, citation, current = _case(monkeypatch)
    packet = current.suffix.target
    intent = packet.continuation
    assert intent
    for path in (
        (),
        intent.paths[0][:-1],
        (17, *intent.paths[0]),
        route(completed=False, mapped=True, references=1),
        intent.paths[0] * 2,
    ):
        invalid = intent.model_copy(update={"paths": (path, *intent.paths[1:])})
        with pytest.raises(ValueError):
            packet.model_copy(update={"continuation": invalid}).pack()
    for changes in (
        {"continuation": None},
        {"version": "paired-registration-v1"},
        {"continuation": intent.model_copy(update={"ticket": intent.origin})},
        {"continuation": intent.model_copy(update={"until": current.prior.until})},
    ):
        with pytest.raises(ValueError):
            packet.model_copy(update=changes).pack()
    with pytest.raises(PermissionError):
        _decision((event, citation, current), intent.operations[0])
    with pytest.raises(PermissionError):
        _decision((event, citation, replace(current, ticket=uuid4())), uuid4())
    for index, item in enumerate(citation.decisions.uses):
        uses = list(citation.decisions.uses)
        uses[index] = item.model_copy(update={"withdrawn": True})
        revoked = replace(
            citation,
            decisions=citation.decisions.model_copy(update={"uses": tuple(uses)}),
        )
        with pytest.raises(PermissionError):
            _decision((event, revoked, current), request=uuid4())


def test_outstanding_rights_check_is_not_a_dispatch_permit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event, citation, current = _case(monkeypatch)
    receipt = uuid4()
    expected = _decision((event, citation, current), receipt)
    third = following(current.suffix, 1, 3)
    assert third.request
    stages: tuple[Literal["reserved", "unknown", "bound"], ...] = (
        "reserved",
        "unknown",
        "bound",
    )
    for stage in stages:
        row = third.model_copy(
            update={
                "postings": third.postings[:1],
                "response": third.response if stage == "bound" else None,
                "dispatched": None if stage == "reserved" else third.dispatched,
                "state": None,
                "bill": None,
                "evidence": None,
                "consumed": None,
            }
        )
        suffix = ledger(current.suffix, row)
        live = replace(current, suffix=suffix)
        pinned = InFlight(
            row.operation,
            row.sample,
            row.slot,
            row.pin,
            third.request,
            stage,
            suffix.head,
        )
        case = event, citation, live
        with pytest.raises(PermissionError):
            _decision(case, receipt)
        assert _decision(case, receipt, pinned) == expected
        for other in (
            replace(pinned, operation=uuid4()),
            replace(pinned, sample=uuid4()),
            replace(pinned, ledger=current.suffix.head),
            replace(pinned, pin=digest("wrong")),
            replace(pinned, request=digest("wrong")),
            replace(pinned, slot=4),
            replace(pinned, state="unknown" if stage == "reserved" else "reserved"),
        ):
            with pytest.raises(PermissionError):
                _decision(case, receipt, other)
        expired = replace(live, prior=replace(live.prior, now=live.prior.until))
        with pytest.raises(ValueError, match="Different closure or uncertain exposure"):
            _decision((event, citation, expired), receipt, pinned)


def test_current_terms_cannot_hide_wrong_lane_or_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event, _, current = _case(monkeypatch)
    reg = current.suffix.target
    grant = reg.continuation
    assert grant
    evidence = _sources(event, current, reg.targets)
    evidence.verify(current, event.batch)
    for wrong in (
        (route(completed=True, mapped=False, references=2), *grant.paths[1:]),
        (grant.paths[0], route(completed=False, mapped=True, references=1)),
    ):
        packet = reg.model_copy(
            update={"continuation": grant.model_copy(update={"paths": wrong})}
        )
        with pytest.raises(PermissionError):
            evidence.verify(
                replace(current, suffix=replace(current.suffix, target=packet)),
                event.batch,
            )
    with pytest.raises(PermissionError):
        evidence.verify(current, digest("changed batch"))
