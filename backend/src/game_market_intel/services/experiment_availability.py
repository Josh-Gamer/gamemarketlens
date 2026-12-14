"""Read-only provider evidence. No network, secret reader or release authority.

A successful operation measures one feature in one deployment. Admission also
depends on a current incident register, route, permissions and separate limits.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .research_risk import Dependency, Exposure, Proposed, classify

type Feature = Literal[
    "lookup",
    "identity",
    "profile",
    "image",
    "ordinary",
    "discovery",
    "reference",
    "study",
]
type Result = Literal[
    "success",
    "configuration",
    "authentication",
    "permission",
    "quota",
    "timeout",
    "unavailable",
    "invalid",
    "unknown",
]
type Observed = Literal["unverified", "stale", "verified", "failed", "unknown"]


class Binding(Frozen):
    """Opaque configuration references, independent of token or secret bytes."""

    feature: Feature
    environment: Hash
    deployment: Hash
    worker: Hash
    provider: Hash
    application: Hash
    credential: Hash
    operation: Hash
    subject: Hash
    rights: Hash
    limits: Hash
    extra: tuple[Dependency, ...] = ()

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def dependencies(self) -> tuple[Dependency, ...]:
        return tuple(
            dict.fromkeys(
                (
                    Dependency(resource="feature", identity=digest(self.feature)),
                    Dependency(resource="application", identity=self.application),
                    Dependency(resource="credential", identity=self.credential),
                    Dependency(resource="operation", identity=self.operation),
                    Dependency(resource="provider", identity=self.provider),
                    Dependency(resource="sample", identity=self.subject),
                    Dependency(resource="source", identity=self.rights),
                    *self.extra,
                )
            )
        )


class Measurement(Frozen):
    binding: Binding
    observation: Hash
    start: datetime
    end: datetime
    expires: datetime
    result: Result
    # Each receipt must bind its own phase of the same business operation.
    authentication: Hash | None
    validation: Hash | None
    business: Hash | None
    cleanup: Hash | None
    accounting: Hash | None

    def check(self, at: datetime) -> None:
        for t in (self.start, self.end, self.expires):
            require_utc(t)
        proofs = (
            self.authentication,
            self.validation,
            self.business,
            self.cleanup,
            self.accounting,
        )
        if (
            not self.start <= self.end <= at
            or self.expires <= self.end
            or "0" * 64 in (self.observation, *proofs)
            or self.result == "success"
            and (None in proofs or len(set(proofs)) != len(proofs))
        ):
            raise ValueError("Incomplete or out-of-order availability receipt.")


class Capacity(Frozen):
    """Disjoint worst-case counts for the same application across all users."""

    application: Hash
    inventory: Hash
    verified: datetime
    expires: datetime
    maximum: int = Field(strict=True, gt=0)
    active: int | None = Field(strict=True, ge=0)
    pending: int | None = Field(strict=True, ge=0)
    unknown: int | None = Field(strict=True, ge=0)
    reserved: int | None = Field(strict=True, ge=0)

    def fits(self, application: Hash, at: datetime, *, ceiling: int) -> bool:
        for t in (at, self.verified, self.expires):
            require_utc(t)
        counts = (self.active, self.pending, self.unknown, self.reserved)
        return (
            application == self.application
            and self.inventory != "0" * 64
            and self.verified <= at < self.expires
            and type(ceiling) is int
            and self.maximum <= ceiling
            and all(type(n) is int and n >= 0 for n in counts)
            and sum(n for n in counts if n is not None) + 1 <= self.maximum
        )


class Review(Frozen):
    version: Literal["provider-observations-v1"]
    history: tuple[Measurement, ...]
    exposures: tuple[Exposure, ...]
    authority: Hash
    separation: Hash | None
    expires: datetime
    capacity: Capacity | None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Assessment(Frozen):
    state: Observed
    evidence: Hash | None
    # Empty constraints never confer a dispatch ticket.
    constraints: tuple[str, ...]


def assess(
    binding: Binding,
    review: Review,
    *,
    expected: Hash,
    current: Hash,
    at: datetime,
    ceiling: int,
) -> Assessment:
    """Summarize a pinned independent register, preserving every unresolved event."""
    require_utc(at)
    require_utc(review.expires)
    if (
        expected != binding.key
        or review.key != current
        or Binding.model_validate_json(binding.model_dump_json()) != binding
        or Review.model_validate_json(review.model_dump_json()) != review
        or "0" * 64
        in (
            binding.environment,
            binding.deployment,
            binding.worker,
            binding.limits,
            review.authority,
            review.separation,
        )
        or any(d.identity == "0" * 64 for d in binding.dependencies())
        or len({e.event for e in review.exposures}) != len(review.exposures)
        or len({m.binding.operation for m in review.history}) != len(review.history)
        or len({m.observation for m in review.history}) != len(review.history)
    ):
        raise ValueError("Foreign or incomplete availability register.")
    constraints: list[str] = []
    state: Observed = "unverified"
    evidence = None
    for m in review.history:
        m.check(at)
        if m.binding == binding:
            evidence = m.observation
            if m.result == "unknown":
                state = "unknown"
            elif m.expires <= at:
                state = "stale"
            else:
                state = "verified" if m.result == "success" else "failed"
        if m.result == "unknown":
            application = Dependency(
                resource="application", identity=m.binding.application
            )
            operation = Dependency(resource="operation", identity=m.binding.operation)
            if not any(
                event.event == m.observation
                and event.kind == "credential-grant"
                and application in event.impacted
                and operation in event.impacted
                for event in review.exposures
            ):
                constraints.append("missing-incident-review")
    if state != "verified":
        constraints.append("business-unverified")
    if not review.capacity or not review.capacity.fits(
        binding.application, at, ceiling=ceiling
    ):
        constraints.append("capacity")
    if review.expires <= at:
        constraints.append("authority-expired")
    else:
        proposal = Proposed(
            action=binding.operation,
            origin=binding.key,
            mode="dispatch",
            dependencies=binding.dependencies(),
            separation=review.separation,
            authority=review.authority,
            limits=binding.limits,
            monitoring=current,
            until=review.expires,
        )
        for event in review.exposures:
            if classify(event, proposal, at).grade != "independent":
                constraints.append("incident")
    return Assessment(
        state=state, evidence=evidence, constraints=tuple(dict.fromkeys(constraints))
    )
