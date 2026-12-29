"""Source-first synthetic review. No dispatch, grant, new vote or score override."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from pydantic import Field, StrictInt

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_freeze import batch_risk
from .experiment_review_budget import ReviewBudget
from .experiment_review_roster import VerifiedRoster
from .experiment_scoring import Comparison

if TYPE_CHECKING:
    from .experiment_review_evidence import EvidenceSet

VERSION = "paired-review-source-first-v1"
type Status = Literal["clear", "restricted", "unresolved"]


class Finding(Frozen):
    """One preregistered claim and the separately checked factual basis."""

    unit: StrictInt = Field(ge=1, le=11)
    side: Literal["control", "candidate"]
    rubric: StrictInt = Field(ge=0)
    claim: Hash
    scope: Hash
    locations: tuple[Hash, ...] = Field(min_length=1)
    observations: tuple[Hash | None, ...]
    requirement: Literal["cited", "independent"]
    objection: Hash | None
    basis: Hash
    resolution: Literal[
        "unchallenged", "refuted", "misreading", "report-defect", "insufficient"
    ]

    def status(self) -> Status:
        if (
            len(self.locations) != len(self.observations)
            or len(set(self.locations)) != len(self.locations)
            or (self.resolution == "unchallenged") != (self.objection is None)
            or self.basis == self.objection
        ):
            raise ValueError("Invalid evidence binding.")
        required = 2 if self.requirement == "independent" else 1
        known = len(set(self.observations) - {None})
        possible = known + self.observations.count(None)
        if self.resolution == "report-defect":
            return "clear"
        if self.resolution == "misreading":
            return "restricted"
        if self.resolution == "insufficient":
            return "unresolved"
        if possible < required:
            return "restricted"
        return "unresolved" if known < required else "clear"


class Conclusion(Frozen):
    key: Hash
    game: StrictInt = Field(ge=0, le=1)
    depends: tuple[Hash, ...] = Field(min_length=1)
    use: Literal["joint", "expansion", "adoption", "context"] = "joint"


class ReviewScope(Frozen):
    """The frozen scope determines dependencies. A query cannot pick a subset."""

    findings: tuple[Finding, ...] = Field(min_length=1)
    conclusions: tuple[Conclusion, ...] = Field(min_length=1)

    @property
    def commitment(self) -> Hash:
        return digest([VERSION, self.model_dump(mode="json")])

    def resolve(self) -> dict[Hash, Status]:
        claims = {v.claim: v for v in self.findings}
        seen: set[Hash] = set()
        results: dict[Hash, Status] = {}
        if len(claims) != len(self.findings):
            raise ValueError("Repeated reviewed claim.")
        for conclusion in self.conclusions:
            deps = set(conclusion.depends)
            if (
                len(deps) != len(conclusion.depends)
                or conclusion.key in results
                or not deps <= claims.keys()
                or any((claims[k].unit // 3) % 2 != conclusion.game for k in deps)
            ):
                raise ValueError("Unknown or misplaced dependency.")
            seen.update(deps)
            values = {claims[k].status() for k in deps}
            if "restricted" in values:
                results[conclusion.key] = "restricted"
            else:
                results[conclusion.key] = (
                    "unresolved" if "unresolved" in values else "clear"
                )
        if seen != claims.keys() or {v.game for v in self.conclusions} != {0, 1}:
            raise ValueError("Incomplete decision scope.")
        return results


@dataclass(frozen=True, repr=False)
class ReviewDecision:
    """Read back against an independent seal. Never a production permission."""

    roster: VerifiedRoster
    budget: ReviewBudget
    scope: ReviewScope
    results: tuple[Comparison, ...]
    journal: Hash
    purpose: Hash
    evidence: EvidenceSet
    coverage: Hash | None = None
    coverage_basis: Literal["applicable-v2"] | None = None

    @property
    def commitment(self) -> Hash:
        return digest(
            [
                VERSION,
                *([] if self.coverage_basis is None else [self.coverage_basis]),
                *([] if self.coverage is None else [self.coverage]),
                self.purpose,
                self.journal,
                self.roster.commitment,
                self.budget.commitment,
                self.scope.commitment,
                self.evidence.commitment,
                [v.checks.model_dump(mode="json") for v in self.results],
            ]
        )

    def identify(self, value: Comparison) -> int:
        game = self.roster.check(value)
        if self.results[game] != value:
            raise ValueError("Different comparison readback.")
        return game

    def permitted(
        self, game: int, use: Literal["expansion", "adoption"] = "expansion"
    ) -> bool:
        purposes = ("expansion", "adoption")
        if type(game) is not int or game not in (0, 1) or use not in purposes:
            raise ValueError("Unknown decision purpose.")
        if self.coverage is None or self.coverage_basis != "applicable-v2":
            return False
        status = self.scope.resolve()
        required = [
            c.key
            for c in self.scope.conclusions
            if c.game == game and c.use in ("joint", use)
        ]
        return bool(required) and all(status[key] == "clear" for key in required)

    def funded(self, results: tuple[Comparison, ...], net: int) -> bool:
        book = self.budget
        if (
            type(net) is not int
            or results != self.results
            or book.net_nano != net
            or sum(r.checks.actual_nano for r in results) != book.spent_nano
            or sum(r.checks.outstanding_nano for r in results) != book.held_nano
        ):
            raise ValueError("Wrong review accounting snapshot.")
        gross = (
            book.ceiling_nano
            - book.paid_history_nano
            - book.spent_nano
            - book.held_nano
        )
        if gross - book.prior_unresolved_nano != net:
            raise ValueError("Wrong unresolved exposure.")
        if not book.eligible or book.held_nano:
            return False
        batch_risk(
            tuple(v.plan for v in results),
            approved_nano=gross,
            prior_unresolved_nano=book.prior_unresolved_nano,
        )
        return True


def checked_review(
    decision: ReviewDecision | None, expected: Hash | None
) -> ReviewDecision:
    from .experiment_review_evidence import EvidenceSet

    if (
        type(decision) is not ReviewDecision
        or type(decision.evidence) is not EvidenceSet
        or type(decision.roster) is not VerifiedRoster
        or type(decision.budget) is not ReviewBudget
        or type(decision.scope) is not ReviewScope
        or len(decision.results) != 2
        or type(expected) is not str
        or decision.commitment != expected
        or tuple(decision.identify(r) for r in decision.results) != (0, 1)
    ):
        raise ValueError("Unverified synthetic review.")
    evidence = decision.evidence
    evidence.verify_register()
    evidence.verify(decision.scope, expected=evidence.commitment)
    return decision
