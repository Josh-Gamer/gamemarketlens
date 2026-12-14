"""Classify dependencies of a specific action. This never grants authority.

The trusted host supplies a complete, versioned register, exact dependencies,
and current permissions. Scope equality alone cannot establish independence.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

type Hazard = Literal[
    "credential-grant",
    "unpriced-source",
    "paid-call",
    "commit",
    "evidence",
    "access",
    "duplicate",
]
type Tier = Literal["independent", "review", "hold"]
type Resolution = Literal["not-occurred", "contained", "unresolved"]
type Resource = Literal[
    "operation",
    "credential",
    "application",
    "provider",
    "source",
    "sample",
    "batch",
    "account",
    "feature",
]
type Mode = Literal["inspect", "associate", "process", "dispatch", "write"]


class Dependency(Frozen):
    resource: Resource
    identity: Hash


class Exposure(Frozen):
    """Known scope and worst case, with evidence for uncertainty and limits."""

    event: Hash
    kind: Hazard
    impacted: tuple[Dependency, ...] = Field(min_length=1)
    resolution: Resolution
    finding: Hash | None
    evidence: Hash
    likelihood: Literal["remote", "possible", "observed", "unknown"]
    consequence: Literal["local", "bounded", "unbounded"]
    reversible: bool = Field(strict=True)
    sensitive: bool = Field(strict=True)
    maximum_nano: int | None = Field(default=None, strict=True, ge=0)
    controlled: bool = Field(strict=True)
    isolation: Hash | None


class Proposed(Frozen):
    """An exact operation, not a wildcard grant or permission to issue requests."""

    action: Hash
    mode: Mode
    origin: Hash
    dependencies: tuple[Dependency, ...] = Field(min_length=1)
    # Pin includes the dependency inventory and proof of no indirect use.
    separation: Hash | None
    authority: Hash
    limits: Hash
    monitoring: Hash
    until: datetime

    def permit(self, actor: UUID) -> Hash:
        """Expected digest for a separately authenticated action permission."""
        return digest(["risk-action-v1", str(actor), self.model_dump(mode="json")])


class Evaluation(Frozen):
    exposure: Exposure
    action: Proposed
    impact: tuple[Dependency, ...]
    grade: Tier
    reason: Literal["resolved", "isolated", "bounded", "unverified", "prohibited"]

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


def classify(event: Exposure, action: Proposed, now: datetime) -> Evaluation:
    """A missing edge never establishes that an operation is safe."""
    require_utc(now)
    require_utc(action.until)
    if (
        Exposure.model_validate_json(event.model_dump_json()) != event
        or Proposed.model_validate_json(action.model_dump_json()) != action
        or action.until <= now
        or len(set(action.dependencies)) != len(action.dependencies)
        or len(set(event.impacted)) != len(event.impacted)
        or (event.resolution == "unresolved") != (event.finding is None)
        or "0" * 64
        in (
            event.event,
            event.evidence,
            event.isolation,
            event.finding,
            action.origin,
            action.separation,
            action.action,
            action.authority,
            action.limits,
            action.monitoring,
            *(i.identity for i in event.impacted + action.dependencies),
        )
    ):
        raise PermissionError("Unverifiable risk inputs or expired action.")
    edges = tuple(r for r in event.impacted if r in action.dependencies)

    def outcome(
        grade: Tier,
        reason: Literal["resolved", "isolated", "bounded", "unverified", "prohibited"],
    ) -> Evaluation:
        return Evaluation(
            exposure=event, action=action, impact=edges, grade=grade, reason=reason
        )

    if event.event in (action.origin, action.action):
        return outcome("hold", "prohibited")
    if event.resolution != "unresolved":
        return outcome("independent", "resolved")
    if not edges:
        if action.separation and event.isolation:
            return outcome("independent", "isolated")
        return outcome("hold", "unverified")
    if (
        event.kind not in ("credential-grant", "unpriced-source")
        or action.mode not in ("inspect", "associate")
        or any(
            r.resource
            in ("credential", "operation", "application", "provider", "source")
            for r in edges
        )
        or not event.controlled
        or not event.isolation
        or event.maximum_nano != 0
        or event.consequence == "unbounded"
        or (event.sensitive and not event.reversible)
        or event.likelihood == "unknown"
        and event.consequence != "local"
        or not action.separation
    ):
        return outcome("hold", "prohibited")
    return outcome("review", "bounded")


class Acceptance(Frozen):
    """Independent acceptance of a fixed set of bounded, named follow-ups."""

    version: Literal["research-risk-v1"]
    register_digest: Hash
    evaluations: tuple[Hash, ...] = Field(min_length=1)
    prohibited: Hash
    alternatives: Hash
    controls: Hash
    executor: UUID
    reviewer: UUID
    accountable: UUID
    review: Hash
    decision: Hash
    valid_from: datetime
    expires: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


def require_acceptance(
    register: tuple[Exposure, ...],
    action: Proposed,
    *,
    now: datetime,
    actual: Hash,
    accepted: Acceptance | None,
    approval: Hash | None,
    actor: UUID,
) -> Tier:
    """Recompute every edge against a fresh registry before each use.

    actual is the current independent action permit digest. approval is the
    currently effective, independently authenticated acceptance digest, or None
    on withdrawal. The host separately consumes its own operation fence.
    """
    if (
        not actor.int
        or not register
        or actual != action.permit(actor)
        or len({r.event for r in register}) != len(register)
    ):
        raise PermissionError("Missing register, actor or underlying authority.")
    rows = tuple(classify(r, action, now) for r in register)
    if any(e.grade == "hold" for e in rows):
        raise PermissionError("Uncontrolled dependency.")
    if all(e.grade == "independent" for e in rows):
        return "independent"
    if accepted is None or approval != accepted.key:
        raise PermissionError("No effective acceptance.")
    require_utc(accepted.valid_from)
    require_utc(accepted.expires)
    roles = {accepted.executor, accepted.reviewer, accepted.accountable}
    if (
        Acceptance.model_validate_json(accepted.model_dump_json()) != accepted
        or len(roles) != 3
        or not all(u.int for u in roles)
        or actor != accepted.executor
        or accepted.review == accepted.decision
        or "0" * 64
        in (
            accepted.review,
            accepted.decision,
            accepted.prohibited,
            accepted.alternatives,
            accepted.controls,
            *accepted.evaluations,
        )
        or not accepted.valid_from <= now < accepted.expires <= action.until
        or accepted.register_digest
        != digest([r.model_dump(mode="json") for r in register])
        or len(set(accepted.evaluations)) != len(accepted.evaluations)
        or any(e.grade == "review" and e.key not in accepted.evaluations for e in rows)
    ):
        raise PermissionError("Changed scope, evidence, authority or review.")
    return "review"
