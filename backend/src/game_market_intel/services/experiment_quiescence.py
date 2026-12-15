"""Assess the impact of retiring all old grants. Never authorizes a request.

The trusted deployment controller separately pins all eligible routes and the
current journal head. Acknowledgements cover the same application-wide fence.
Even complete quiescence leaves prior issuance and free capacity unresolved.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Annotated, Literal, get_args

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_authentication import Journal
from .experiment_availability import Binding, Feature
from .experiment_slot_evidence import Estimate, Interval, estimate

type Count = Annotated[int, Field(strict=True, ge=0)] | None


class Consumer(Frozen):
    environment: Hash
    deployment: Hash
    worker: Hash
    features: tuple[Feature, ...]

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Population(Frozen):
    application: Hash
    members: tuple[Consumer, ...]
    inventory: Hash

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Acknowledgement(Frozen):
    """Non-overlapping counts for one process, including deferred cleanup."""

    consumer: Hash
    population: Hash
    fence: Hash
    receipt: Hash
    observed: datetime
    state: Literal["retired", "fenced", "running", "unreachable"]
    in_flight: Count
    reserved: Count
    dependent: Count
    cleanup: Count
    late: Count


class Observation(Frozen):
    population: Hash
    journal: Hash
    fence: Hash
    starts: datetime
    through: datetime
    until: datetime
    executor: Hash
    reviewer: Hash
    monitoring: Hash
    anomaly: bool | None
    acknowledgements: tuple[Acknowledgement, ...]

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Impact(Frozen):
    """No authority, release, supplier state, available count or ticket."""

    features: int
    workers: int
    unknown_operations: int
    dependent_operations: int | None
    constraints: tuple[str, ...]


def review(
    population: Population,
    journal: Journal,
    observation: Observation,
    *,
    pinned: Hash,
    deployments: Hash,
    exclusive: Hash,
    head: Hash,
    at: datetime,
) -> Impact:
    """Require a fresh independently observed cut, even with no known consumers."""
    item = observation
    for t in (at, item.starts, item.through, item.until):
        require_utc(t)
    null = "0" * 64
    if (
        Population.model_validate_json(population.model_dump_json()) != population
        or Journal.model_validate_json(journal.model_dump_json()) != journal
        or Observation.model_validate_json(item.model_dump_json()) != item
        or item.key != pinned
        or not population.key == item.population == deployments
        or not journal.key == item.journal == head
        or population.application != journal.application
        or item.fence != exclusive
        or item.executor == item.reviewer
        or not item.starts <= item.through <= at < item.until
        or item.until - item.starts > timedelta(minutes=10)
        or null
        in (
            population.application,
            population.inventory,
            item.executor,
            item.reviewer,
            item.fence,
            item.monitoring,
        )
    ):
        raise ValueError("Missing, stale or conflicting independent evidence.")
    identities = set()
    features: set[Feature] = set()
    for worker in population.members:
        identity = worker.environment, worker.deployment, worker.worker
        if (
            null in identity
            or identity in identities
            or not worker.features
            or len(set(worker.features)) != len(worker.features)
        ):
            raise ValueError("Invalid or duplicated consumer.")
        identities.add(identity)
        features.update(worker.features)
    required = set(get_args(Feature.__value__))
    missing = {member.key for member in population.members}
    receipts: set[Hash] = set()
    blockers: set[str] = set()
    if features != required:
        blockers.add("routes")
    if item.anomaly is not False:
        blockers.add("monitoring")
    for ack in item.acknowledgements:
        require_utc(ack.observed)
        if (
            ack.consumer not in missing
            or ack.fence != exclusive
            or ack.population != deployments
            or not item.starts <= ack.observed <= item.through
            or ack.receipt == null
            or ack.receipt in receipts
        ):
            raise ValueError("Foreign or reused acknowledgement.")
        receipts.add(ack.receipt)
        missing.remove(ack.consumer)
        if ack.state not in ("fenced", "retired"):
            blockers.add("unfenced")
        counts = (ack.in_flight, ack.reserved, ack.dependent, ack.cleanup, ack.late)
        if None in counts:
            blockers.add("incomplete")
        if any(count for count in counts):
            blockers.add("dependency")
    if missing:
        blockers.add("incomplete")
    last: dict[Hash, str] = {}
    for event in journal.events:
        require_utc(event.at)
        if event.operation == null or event.receipt == null:
            raise ValueError("Unbound operation.")
        if event.at > item.through:
            raise ValueError("Journal moved after the cut.")
        if event.at >= item.starts and event.phase in ("reserved", "issuing"):
            blockers.add("fence-violation")
        last[event.operation] = event.phase
    if any(
        v not in ("closed", "rejected", "cancelled", "unknown") for v in last.values()
    ):
        blockers.add("journal-pending")
    # Each operation can have at most one terminal event.
    unknowns = sum(e.phase == "unknown" for e in journal.events)
    return Impact(
        features=len(features),
        workers=len(identities),
        unknown_operations=unknowns,
        dependent_operations=None if blockers else 0,
        constraints=tuple(sorted(blockers)),
    )


class ApplicationReadback(Frozen):
    """One controller journal, irrespective of how many workers observe it.

    Markers count durable permissions, including sends with no known result.
    They cannot establish network traffic, available service or live tokens.
    """

    through: datetime
    impact: Impact
    capacity: Estimate | None
    issue_markers: int
    grants: int
    validations: int
    business_results: int
    revocation_markers: int
    closed: int
    issue_unknown: int
    revocation_unknown: int
    other_unknown: int


def readback(
    population: Population,
    journal: Journal,
    observation: Observation,
    interval: Interval,
    *,
    pinned: Hash,
    capacity_pin: Hash,
    deployments: Hash,
    exclusive: Hash,
    head: Hash,
    at: datetime,
    ceiling: int,
) -> ApplicationReadback:
    """Combine two independent attestations without issuing a decision."""
    impact = review(
        population,
        journal,
        observation,
        pinned=pinned,
        deployments=deployments,
        exclusive=exclusive,
        head=head,
        at=at,
    )
    if (
        interval.since != observation.starts
        or interval.through != observation.through
        or interval.audit == observation.monitoring
        or interval.executor == observation.reviewer
        or interval.reviewer == observation.executor
    ):
        raise ValueError("A common cut and distinct attestations are required.")
    capacity = estimate(
        interval,
        journal,
        current=capacity_pin,
        deployments=deployments,
        exclusive=exclusive,
        at=at,
        ceiling=ceiling,
    )
    counts = Counter(e.phase for e in journal.events)
    # Journal validates the complete transition sequence before this scan.
    unresolved = Counter(
        previous.phase
        for previous, event in pairwise(journal.events)
        if event.phase == "unknown"
    )
    return ApplicationReadback(
        through=observation.through,
        impact=impact,
        capacity=None if impact.constraints else capacity,
        issue_markers=counts["issuing"],
        grants=counts["granted"],
        validations=counts["validated"],
        business_results=counts["observed"],
        revocation_markers=counts["revoking"],
        closed=counts["closed"],
        issue_unknown=unresolved["issuing"],
        revocation_unknown=unresolved["revoking"],
        other_unknown=impact.unknown_operations
        - unresolved["issuing"]
        - unresolved["revoking"],
    )


class Attribution(Frozen):
    """An accountable project owner's statement, without a verified original."""

    basis: Literal["owner-attributed-email-v1"]
    application: Hash
    owner: Hash
    recorded: datetime
    statement: Hash
    withdrawn: StrictBool
    conditions: Literal["no-additional-conditions"]

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Alternative(Frozen):
    """Assess one lookup. No authority to release it.

    A trusted reader pins a verified source receipt or the distinct owner
    statement. Neither can replace the independent applicability opinion.
    """

    version: Literal["one-lookup-impact-v1", "one-product-read-v1"]
    request: Binding
    account: Hash
    incident: Hash
    drain: Hash
    inventory: Hash
    security_reviewer: Hash
    compatibility_reviewer: Hash
    issuer: Hash | Attribution | None
    applicability: Hash | None
    security: Hash | None
    compatibility: Hash | None
    no_reusable_grant: StrictBool
    known_full: StrictBool
    outstanding_security_risk: StrictBool
    withdrawn: StrictBool
    expires: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Consequences(Frozen):
    """Conservative assumptions for independent decision, no release authority."""

    proposal: Hash
    through: datetime
    expires: datetime
    old_operations_at_risk: int
    unresolved: int
    possible_invalidations: int
    additional_unknown: int
    maximum_http: Literal[4]
    unverified_origin: Hash | None


def supports_feature(
    population: Population,
    observation: Observation,
    request: Binding,
    feature: Feature,
) -> bool:
    """Bind a proposed purpose to the same fenced execution route."""
    route = request.environment, request.deployment, request.worker
    return any(
        route == (m.environment, m.deployment, m.worker)
        and feature in m.features
        and any(
            a.consumer == m.key and a.state == "fenced"
            for a in observation.acknowledgements
        )
        for m in population.members
    )


def alternative(
    population: Population,
    journal: Journal,
    observation: Observation,
    interval: Interval,
    case: Alternative,
    *,
    expected: Hash,
    current: Hash,
    deployments: Hash,
    exclusive: Hash,
    head: Hash,
    at: datetime,
) -> Consequences:
    """Assess an unknown opening balance without claiming spare capacity.

    The independent register pins both the proposed scope and its current
    evidence. Any change invalidates the assessment, including new traffic.
    The ordinary dispatch and historical incident checks remain in force.
    """
    require_utc(case.expires)
    result = readback(
        population,
        journal,
        observation,
        interval,
        pinned=case.drain,
        capacity_pin=case.inventory,
        deployments=deployments,
        exclusive=exclusive,
        head=head,
        at=at,
        ceiling=25,
    )
    request = case.request
    reviewers = {case.security_reviewer, case.compatibility_reviewer}
    attribution = case.issuer if isinstance(case.issuer, Attribution) else None
    issuer = attribution.key if attribution else case.issuer
    evidence = (issuer, case.applicability, case.security, case.compatibility)
    unknown = tuple(e for e in journal.events if e.phase == "unknown")
    null = "0" * 64
    if attribution:
        require_utc(attribution.recorded)
        if (
            attribution.owner in (null, observation.executor, interval.executor)
            or attribution.owner in reviewers
            or attribution.application != journal.application
            or attribution.recorded > at
            or attribution.withdrawn
            or attribution.statement in (null, *evidence)
        ):
            raise PermissionError("Unbound or revoked owner attribution.")
    until = min(case.expires, interval.until, observation.until)
    # Approval, applicability and deployment review remain independent.
    if (
        Alternative.model_validate_json(case.model_dump_json()) != case
        or case.key != current
        or request.key != expected
        or (case.version == "one-lookup-impact-v1") != (request.feature == "lookup")
        or request.feature == "study"
        or request.application != journal.application
        or request.extra
        or not supports_feature(population, observation, request, request.feature)
        or request.operation in {e.operation for e in journal.events}
        or len(unknown) != 1
        or unknown[0].receipt != case.incident
        or result.issue_unknown != 1
        or result.impact.dependent_operations != 0
        or result.capacity is None
        or result.capacity.blockers != ("no-upper-bound",)
        or any(
            n != 0
            for n in (
                interval.later_issues,
                interval.in_flight,
                interval.reservations,
                interval.dependents,
            )
        )
        or len(reviewers) != 2
        or reviewers.intersection((observation.executor, interval.executor))
        or None in evidence
        or len(set(evidence)) != len(evidence)
        or null in (case.account, *reviewers, *evidence)
        or null in request.model_dump().values()
        or not case.no_reusable_grant
        or case.known_full
        or case.outstanding_security_risk
        or case.withdrawn
        or at >= until
    ):
        raise PermissionError("Insufficient evidence for a bounded impact review.")
    return Consequences(
        proposal=current,
        through=result.through,
        expires=until,
        old_operations_at_risk=0,
        unresolved=result.impact.unknown_operations,
        possible_invalidations=25,
        additional_unknown=1,
        maximum_http=4,
        unverified_origin=attribution.key if attribution else None,
    )
