"""Bounded impact for one independently released exact lookup.

The trusted controller authenticates the owner and independent reviewers,
validates the named build and publishes the release digest under the live
application fence. Any change to monitoring, permissions, the population or
evidence must withdraw that digest before handoff. Input data is no authority.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, StrictBool, model_validator

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_archive_grant import ArchivedGrant
from .experiment_authentication import Journal, Mandate, is_request
from .experiment_availability import Feature, Review
from .experiment_quiescence import (
    Alternative,
    Attribution,
    Consequences,
    Observation,
    Population,
    alternative,
)
from .experiment_slot_evidence import Interval
from .provider_liability import JointRisk
from .research_risk import Dependency

_NULL = "0" * 64


class Decision(Frozen):
    """Separate records for accepting impact and permitting one normal request."""

    purpose: Literal[
        "exact-windows-base-lookup-v1",
        "ordinary-name-search-v1",
        "identity",
        "profile",
        "image",
        "discovery",
        "reference",
        "ordinary",
    ]
    game: int | None = Field(strict=True, gt=0)
    identity_proof: Hash
    account: UUID
    assignment: Hash
    generation: Hash
    mandate: Hash
    impact: Hash
    executor: Hash
    owner: Hash
    acceptance: Hash
    permission: Hash
    custody: Hash
    monitoring: Hash
    approved: datetime
    until: datetime
    withdrawn: StrictBool
    old_grants_at_risk: Literal[25]
    additional_unknown: Literal[1]
    max_http: Literal[4]
    maximum_nano: int = Field(strict=True, ge=0, le=0)

    @model_validator(mode="after")
    def target(self) -> Self:
        if (self.game is None) != (self.purpose == "ordinary-name-search-v1"):
            raise ValueError("Search and exact identity are separate purposes.")
        return self

    @property
    def feature(self) -> Feature:
        value = self.purpose
        if (
            value == "exact-windows-base-lookup-v1"
            or value == "ordinary-name-search-v1"
        ):
            return "lookup"
        return value

    @property
    def use(self) -> str:
        if self.purpose == "ordinary-name-search-v1":
            return "name"
        if self.purpose == "exact-windows-base-lookup-v1":
            return "exact"
        return self.purpose

    @property
    def subject(self) -> Hash:
        return digest([self.purpose, self.game, self.identity_proof])


def impact(result: Consequences, joint: JointRisk | None) -> Hash:
    """Keep the original journal assessment and bind the extra risk separately."""
    prior = result.model_dump(mode="json")
    if joint is None:
        return digest(prior)
    return digest(["joint-impact-v1", prior, joint.key, result.unresolved + 1])


class Release(Frozen):
    """Recompute the frozen cut, then check the only permitted journal suffix."""

    decision: Decision
    population: Population
    baseline: Journal
    original: Mandate | ArchivedGrant
    observation: Observation
    interval: Interval
    case: Alternative
    joint: JointRisk | None = Field(default=None, exclude_if=lambda v: v is None)

    def impact(self, result: Consequences) -> Hash:
        return impact(result, self.joint)

    @property
    def key(self) -> Hash:
        return digest(["reviewed-single-lookup-v1", self.model_dump(mode="json")])

    def check(
        self,
        journal: Journal,
        ticket: Mandate,
        review: Review,
        at: datetime,
        ceiling: int,
        remaining: int,
    ) -> None:
        d, case, prior = self.decision, self.case, self.baseline
        for stamp in (d.approved, d.until, at):
            require_utc(stamp)
        result = alternative(
            self.population,
            prior,
            self.observation,
            self.interval,
            case,
            expected=ticket.binding.key,
            current=case.key,
            deployments=self.population.key,
            exclusive=d.generation,
            head=prior.key,
            at=at,
        )
        actors = {case.security_reviewer, case.compatibility_reviewer, d.owner}
        controls = (d.acceptance, d.permission, d.custody, d.monitoring)
        issuer = case.issuer
        evidence = {
            case.security,
            case.compatibility,
            case.applicability,
            case.incident,
            case.key,
            case.inventory,
            case.drain,
            d.identity_proof,
            d.impact,
            self.observation.monitoring,
            self.interval.audit,
            self.original.key,
            self.original.ticket,
            self.original.admission,
            self.original.quota,
            ticket.ticket,
            ticket.quota,
            *(e.receipt for e in prior.events),
            *(risk.evidence for risk in review.exposures),
        }
        if isinstance(self.original, ArchivedGrant):
            origin = self.original
            proof = origin.evidence
            origin.verify(at)
            references = {proof.statement, proof.review, proof.key}
            channel = (
                {issuer.statement, issuer.key}
                if isinstance(issuer, Attribution)
                else {issuer}
            )
            if (
                references.intersection(channel)
                or references.intersection(evidence)
                or origin.opening() != prior
                or origin.account != case.account
                or proof.owner != d.owner
                or proof.reviewer != case.security_reviewer
                or proof.verified > d.approved
                or proof.until < d.until
                or origin.stopped > self.observation.starts
            ):
                raise PermissionError("Unbound legacy liability or owner evidence.")
            evidence.update((proof.key, proof.statement, proof.review, origin.scope))
        if isinstance(issuer, Attribution):
            if issuer.owner != d.owner or issuer.recorded > d.approved:
                raise PermissionError("Unverified attribution at decision time.")
            evidence.update((issuer.key, issuer.statement))
        else:
            evidence.add(issuer)
        if self.joint is not None:
            self.joint.check(self, at)
            inputs = {self.joint.inventory, self.joint.decision}
            if inputs.intersection(evidence) or inputs.intersection(controls):
                raise PermissionError("Reused joint decision or inventory evidence.")
        if (
            Release.model_validate_json(self.model_dump_json()) != self
            or d.withdrawn
            or not d.account.int
            or _NULL in d.model_dump().values()
            or len(actors) != 3
            or actors.intersection(
                (d.executor, self.observation.executor, self.interval.executor)
            )
            or d.executor in (self.observation.reviewer, self.interval.reviewer)
            or len(set(controls)) != len(controls)
            or set(controls).intersection(evidence)
            or d.mandate != ticket.key
            or d.executor != ticket.binding.worker
            or d.permission != ticket.admission
            or d.feature != ticket.binding.feature
            or d.subject != ticket.binding.subject
            or case.account != digest(str(d.account))
            or d.impact != self.impact(result)
            or not result.through <= d.approved <= ticket.opens <= at
            or not ticket.until <= d.until <= result.expires
            or d.until - d.approved > timedelta(minutes=10)
            or result.unresolved != 1
        ):
            raise PermissionError("Unbound independent lookup decision.")
        suffix = journal.events[len(prior.events) :]
        if (
            journal.events[: len(prior.events)] != prior.events
            or any(
                e.mandate != ticket.key
                or e.operation != ticket.binding.operation
                or not ticket.opens <= e.at < ticket.until
                for e in suffix
            )
            or remaining != d.max_http - sum(is_request(e.phase) for e in suffix)
            or ceiling != d.old_grants_at_risk
        ):
            raise PermissionError("Changed application history or request allowance.")
        self._risks(review, ticket)

    def _risks(self, review: Review, ticket: Mandate) -> None:
        cap = review.capacity
        expected = 1 if self.joint is None else 2
        if (
            not cap
            or cap.maximum != 25
            or cap.active is not None
            or cap.unknown != expected
            or cap.pending != 0
            or cap.reserved != 0
            or cap.application != self.population.application
            or cap.inventory != self.interval.key
            or cap.verified != self.interval.through
            or cap.expires != self.interval.until
            or review.expires < ticket.until
            or len(review.exposures) != expected
            or self.joint is not None
            and review.exposures[1] != self.joint.exposure(self.observation.fence)
        ):
            raise PermissionError("Missing, additional or changed capacity evidence.")
        grant = review.exposures[0]
        old = next(e for e in self.baseline.events if e.phase == "unknown")
        original = self.original
        if isinstance(original, ArchivedGrant):
            provider = digest("igdb")
            operation = original.operation
            application = original.evidence.application
            credential = original.evidence.credential
        else:
            provider = original.binding.provider
            operation = original.binding.operation
            application = original.binding.application
            credential = original.binding.credential
        if (
            original.key != old.mandate
            or operation != old.operation
            or application != cap.application
            or provider != ticket.binding.provider
            or credential != ticket.binding.credential
            or operation == ticket.binding.operation
            or original.ticket == ticket.ticket
            or original.quota == ticket.quota
            or grant.event != old.receipt
            or self.joint is not None
            and grant.evidence == self.joint.key
            or grant.kind != "credential-grant"
            or grant.resolution != "unresolved"
            or grant.finding is not None
            or grant.consequence != "bounded"
            or not grant.controlled
            or grant.sensitive
            or grant.maximum_nano != 0
            or grant.isolation != self.observation.fence
            or set(grant.impacted)
            != {
                Dependency(resource="operation", identity=old.operation),
                Dependency(resource="application", identity=cap.application),
                Dependency(resource="provider", identity=provider),
                Dependency(resource="credential", identity=credential),
            }
        ):
            raise PermissionError("Unreviewed dependency or uncontrolled incident.")
