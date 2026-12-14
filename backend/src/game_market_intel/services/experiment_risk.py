"""Independent residual risk decisions for a withdrawn study.

The only consumable action is an internal one-to-one custody association.
No result here is a supplier finding, grant, budget credit or admission.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID, uuid4

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_batch import Provider
from game_market_intel.research_reports.quality_pair.experiment_capacity import (
    combine,
    within,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Triple
from game_market_intel.research_reports.quality_pair.experiment_recovery import Contacts
from game_market_intel.research_reports.quality_pair.experiment_sources import CALLS
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_incident import Incident, Readback
from .experiment_paid import Association, Material, associate
from .experiment_transfer import Window
from .research_risk import (
    Acceptance,
    Dependency,
    Exposure,
    Proposed,
    require_acceptance,
)

type Grade = Literal["independent", "review", "hold"]
type Action = Literal[
    "audit-receipts", "associate-paid", "source", "repeat", "generate", "publish"
]
type Change = Literal["accept", "decline", "withdraw", "associate"]


class Evidence(Frozen):
    """Versioned host attestations. Never populated by an execution request."""

    incident: Hash
    application: Hash
    authority: Hash
    coverage: Hash
    accounts: Hash
    isolation: Hash
    protocol: Hash
    # A monotone evidence revision invalidates even a change back to old facts.
    revision: int = Field(strict=True, gt=0)
    credential: Literal["contained", "unbounded", "exposure"]
    integrity: Literal["verified", "conflict", "incomplete"]
    fees: Literal["settled", "unknown"]
    replay: Literal["fenced", "uncertain"]
    comparison: Literal["preserved", "changed", "unknown"]
    previous: Contacts
    maximum: Contacts
    allowed_until: datetime


class Assessment(Frozen):
    authentication: Grade
    integrity: Grade
    fees: Grade
    replay: Grade
    comparison: Grade
    direct_supplier: bool
    trial_fence: bool

    @property
    def grade(self) -> Grade:
        axes = (
            self.authentication,
            self.integrity,
            self.fees,
            self.replay,
            self.comparison,
        )
        if "hold" in axes:
            return "hold"
        return "review" if "review" in axes else "independent"


def assess(
    event: Incident, facts: Evidence, action: Action, supplier: Provider | None = None
) -> Assessment:
    """Classify dependencies. Only an independent receipt audit ignores the grant."""
    require_utc(facts.allowed_until)
    if (
        action
        not in (
            "audit-receipts",
            "associate-paid",
            "source",
            "repeat",
            "generate",
            "publish",
        )
        or supplier not in (None, "igdb", "steam", "itad")
        or (action == "source") != (supplier is not None)
        or facts.incident != event.key
        or facts.application != event.application
        or Evidence.model_validate_json(facts.model_dump_json()) != facts
        or Incident.model_validate_json(event.model_dump_json()) != event
        or "0" * 64
        in (
            facts.application,
            facts.authority,
            facts.coverage,
            facts.accounts,
            facts.isolation,
            facts.protocol,
            event.batch,
        )
    ):
        raise ValueError("Unbound assessment.")
    audit = action == "audit-receipts"
    source = action == "source"
    original = CALLS[event.slot - 1].provider
    baseline: Grade = "independent" if audit else "review"
    return Assessment(
        authentication=baseline if audit or facts.credential == "contained" else "hold",
        integrity=baseline if audit or facts.integrity == "verified" else "hold",
        fees=baseline
        if audit
        or (
            facts.fees == "settled"
            and within(combine(facts.previous, event.closure.usage), facts.maximum)
        )
        else "hold",
        replay=baseline
        if audit or (action == "associate-paid" and facts.replay == "fenced")
        else "hold",
        comparison=baseline if audit or facts.comparison == "preserved" else "hold",
        direct_supplier=source and supplier == original,
        trial_fence=source,
    )


class Review(Frozen):
    """Only references and a precise disposition. All other actions are excluded."""

    version: Literal["study-residual-v1"]
    event: Incident
    facts: Evidence
    axes: Assessment
    mapping: Association
    acceptance: Acceptance
    executor: UUID
    reviewer: UUID
    accountable: UUID
    worst_case: Literal["one-possibly-live-app-grant-full-cycle-held"]
    controls: Literal["local-reference-only-no-access-no-call-no-rebook"]
    reblock: Literal["any-change-expiry-or-withdrawal"]
    allowed: Literal["associate-paid"]
    maximum_uses: Literal[1]
    review_receipt: Hash
    reviewed: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Decision(Frozen):
    review: Review
    disposition: Literal["accept", "decline"]
    decision_receipt: Hash
    decided: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Entry(Frozen):
    request: UUID
    decision: Decision
    change: Change
    actor: UUID
    at: datetime
    previous: Hash | None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Authority:
    """Refreshed under the archive lock. Distinct authenticated principals.

    The registry pins the signed review and decision independently. The latter
    is the approved digest of the incident readback. Neither is caller input.
    """

    actor: UUID
    executor: UUID
    reviewer: UUID
    accountable: UUID
    review: Hash
    facts: Evidence
    readback: Readback
    material: Material
    target: Window
    reviewers: Triple
    register: tuple[Exposure, ...]
    permission: Hash
    acceptance: Hash | None


def proposal_for(event: Incident, facts: Evidence, plan: Association) -> Proposed:
    """Bind only the internal reference, never a new source or paid invocation."""
    return Proposed(
        action=plan.key,
        mode="associate",
        origin=plan.prefix.key,
        dependencies=(
            Dependency(resource="batch", identity=event.batch),
            Dependency(resource="sample", identity=digest(str(event.sample))),
            Dependency(resource="account", identity=facts.accounts),
        ),
        separation=facts.isolation,
        authority=facts.authority,
        limits=digest(facts.model_dump(mode="json")),
        monitoring=facts.coverage,
        until=plan.expires,
    )


def verify(decision: Decision, live: Authority, *, synthetic: bool = False) -> None:
    proposal = decision.review
    view = live.readback
    event = proposal.event
    facts = live.facts
    for stamp in (
        proposal.reviewed,
        decision.decided,
        view.now,
        facts.allowed_until,
        proposal.mapping.expires,
    ):
        require_utc(stamp)
    people = (live.executor, live.reviewer, live.accountable)
    if (
        Decision.model_validate_json(decision.model_dump_json()) != decision
        or live.review != proposal.key
        or view.approved != decision.key
        or people != (proposal.executor, proposal.reviewer, proposal.accountable)
        or len(set(people)) != 3
        or any(not p.int for p in people)
        or decision.decision_receipt == proposal.review_receipt
        or "0" * 64 in (decision.decision_receipt, proposal.review_receipt)
        or facts != proposal.facts
        or proposal.reviewed < live.target.ticket.opens
        or not event.closure.stopped
        <= proposal.reviewed
        <= decision.decided
        <= view.now
        or not view.now < proposal.mapping.expires <= facts.allowed_until
        or proposal.axes != assess(event, facts, proposal.allowed)
        or proposal.axes.grade != "review"
        or decision.disposition != "accept"
    ):
        raise PermissionError("No current independent acceptance for this action.")
    action = proposal_for(event, facts, proposal.mapping)
    acceptance = proposal.acceptance
    original = [r for r in live.register if r.event == event.key]
    if (
        len(original) != 1
        or original[0].kind != "credential-grant"
        or original[0].resolution != "unresolved"
        or original[0].isolation != facts.isolation
        or not set(action.dependencies).issubset(original[0].impacted)
        or Dependency(resource="application", identity=event.application)
        not in original[0].impacted
        or people != (acceptance.executor, acceptance.reviewer, acceptance.accountable)
        or acceptance.review != proposal.review_receipt
        or acceptance.decision != decision.decision_receipt
        or acceptance.expires != proposal.mapping.expires
        or require_acceptance(
            live.register,
            action,
            now=view.now,
            actual=live.permission,
            accepted=acceptance,
            approval=live.acceptance,
            actor=live.executor,
        )
        != "review"
    ):
        raise PermissionError("Invalid scope or unreviewed dependency.")
    mapping = associate(
        event,
        view,
        live.material,
        live.target,
        live.reviewers,
        proposal.mapping.expires,
        synthetic=synthetic,
    )
    if mapping != proposal.mapping:
        raise PermissionError("Changed predecessor or destination.")


class Archive(Protocol):
    """Restricted archive. Authenticate the actor and authority on every read.

    Lock the permit, prior operations and destination globally, run transition
    with fresh facts and trusted time at commit, then append atomically. Never
    overwrite or delete an entry. No contact, permission or posting side effects.
    """

    def independent(self, permit: UUID) -> tuple[Authority, tuple[Entry, ...]]: ...
    def append(self, expected: Entry) -> None: ...


def transition(
    decision: Decision,
    change: Change,
    live: Authority,
    history: tuple[Entry, ...],
    *,
    request: UUID,
    synthetic: bool = False,
) -> Entry:
    """One terminal disposition per permit. Revocation survives expiry and drift."""
    at = live.readback.now
    require_utc(at)
    if not request.int or any(r.request == request for r in history):
        raise ValueError("Repeated archive request.")
    prior = history[-1] if history else None
    actor = live.actor
    if change == "withdraw":
        if (
            not prior
            or prior.change not in ("accept", "associate")
            or prior.decision != decision
            or actor != live.accountable
            or not actor.int
            or actor in (live.executor, live.reviewer)
        ):
            raise PermissionError("Cannot withdraw this decision.")
    elif change == "decline":
        if (
            prior
            or actor != live.accountable
            or actor != decision.review.accountable
            or actor in (live.executor, live.reviewer)
            or not actor.int
            or decision.decided > at
            or decision.disposition != "decline"
            or live.readback.approved != decision.key
            or live.review != decision.review.key
            or live.readback.incident != decision.review.event.key
        ):
            raise PermissionError("Unapproved refusal.")
    else:
        verify(decision, live, synthetic=synthetic)
        if change == "accept":
            if prior or actor != live.accountable:
                raise PermissionError("Duplicate decision or wrong authority.")
        elif change == "associate":
            if (
                actor != live.executor
                or len(history) != 1
                or not prior
                or prior.change != "accept"
                or prior.decision != decision
                or prior.actor != live.accountable
                or prior.previous is not None
                or prior.at < decision.decided
            ):
                raise PermissionError("Missing, used or withdrawn acceptance.")
        else:
            raise ValueError("Unexpected action.")
    if prior and prior.at > at:
        raise ValueError("Nonmonotone archive.")
    return Entry(
        request=request,
        decision=decision,
        change=change,
        actor=actor,
        at=at,
        previous=prior.key if prior else None,
    )


def record(
    decision: Decision, change: Change, archive: Archive, *, synthetic: bool = False
) -> Hash:
    """Append once. On an uncertain outcome only a matching fresh read can confirm."""
    permit = decision.review.event.permit
    live, before = archive.independent(permit)
    proposed = transition(
        decision, change, live, before, request=uuid4(), synthetic=synthetic
    )
    try:
        archive.append(proposed)
    except (ConnectionError, TimeoutError):
        pass
    current, after = archive.independent(permit)
    if (
        len(after) != len(before) + 1
        or after[:-1] != before
        or after[-1].model_copy(update={"at": proposed.at}) != proposed
        or not proposed.at <= after[-1].at <= current.readback.now
    ):
        raise ValueError("Unconfirmed archive change. Preserve and read independently.")
    if change in ("accept", "associate"):
        verify(decision, current, synthetic=synthetic)
    return after[-1].key
