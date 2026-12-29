"""Blind paired scoring. This reducer cannot authorize expansion or adoption."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from secrets import randbits
from typing import TYPE_CHECKING, Literal, Self

from pydantic import Field, model_validator

from game_market_intel.publication.study_reading import StudyReading

from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash, Key
from .claim_graph import Frozen
from .content import Row
from .editions import LOCALE
from .experiment_freeze import Dimension, Freeze, Triple, batch_risk

if TYPE_CHECKING:
    from .experiment_review_decision import ReviewDecision

type Stage = Literal["raw", "automatic", "first_visible", "repair"]
type Side = Literal["left", "right"]
type Error = Literal[
    "reversal",
    "number_or_limit",
    "lost_feedback",
    "contradiction",
    "fabrication",
    "missed_counterevidence",
    "unsupported_commercial",
    "material_miscitation",
]


class Presentation(Frozen):
    freeze: Hash
    language: ReportLanguage
    stage: Stage
    # Digests of the blinded packages. The package producer keeps the key private.
    left: Hash
    right: Hash
    reviewer: Hash

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Assignment:
    display: Presentation
    candidate: Side

    @property
    def editions(self) -> tuple[Hash, Hash]:
        d = self.display
        return (d.left, d.right) if self.candidate == "left" else (d.right, d.left)


def blinded_reading(reader: StudyReading, *, expected: Hash) -> Row:
    """Only after authorized retrieval. Keep the edition binding outside the packet."""
    data = reader.model_dump(mode="json")
    if digest(data) != expected:
        raise ValueError("Different reading.")
    return {k: data[k] for k in ("game_title", "language", "sections", "evidence")}


def blind(
    plan: Freeze,
    language: ReportLanguage,
    stage: Stage,
    reviewer: Hash,
    *,
    control: Hash,
    candidate: Hash,
) -> Assignment:
    left = bool(randbits(1))
    display = Presentation(
        freeze=plan.key,
        language=language,
        stage=stage,
        reviewer=reviewer,
        left=candidate if left else control,
        right=control if left else candidate,
    )
    return Assignment(display, "left" if left else "right")


class Mark(Frozen):
    unit: Key
    points: int = Field(ge=0, le=2)
    retained: bool
    errors: tuple[Error, ...]
    # Private pointers to placements, omissions, rationale and evidence checks.
    rationale: Hash

    @model_validator(mode="after")
    def shape(self) -> Self:
        if (self.errors and self.points != 0) or (self.retained and self.points == 0):
            raise ValueError("A major error cannot earn credit.")
        return self


class Marks(Frozen):
    outcome: Literal["delivered", "partial", "failed", "missing", "not_applicable"]
    items: tuple[Mark, ...]

    def scores(self, plan: Freeze, stage: Stage) -> Summary:
        if self.outcome == "not_applicable":
            if self.items or stage == "first_visible":
                raise ValueError("First delivery is always in the denominator.")
            return Summary(0, 0, 0, 0, (), (), self.outcome)
        units = plan.inventory
        failed = self.outcome in ("failed", "missing")
        if failed:
            if self.items:
                raise ValueError("No credit without delivery.")
        elif tuple(i.unit for i in self.items) != tuple(u.key for u in units):
            raise ValueError("Changed scoring denominator.")
        dimensions = []
        retained = 0
        names: tuple[Dimension, ...] = (
            "fact",
            "feedback",
            "judgment",
            "recommendation",
            "language",
            "delivery",
        )
        for name in names:
            points = sum(
                i.points
                for i, u in zip(self.items, units, strict=not failed)
                if u.dimension == name
            )
            dimensions.append(
                (name, points, 2 * sum(u.dimension == name for u in units))
            )
        for item, unit in zip(self.items, units, strict=not failed):
            if unit.important and item.retained:
                retained += 1
        return Summary(
            sum(i.points for i in self.items),
            2 * len(units),
            retained,
            sum(u.important for u in units),
            tuple(dimensions),
            tuple(e for i in self.items for e in i.errors),
            self.outcome,
        )


@dataclass(frozen=True)
class Summary:
    points: int
    denominator: int
    retained: int
    important: int
    dimensions: tuple[tuple[str, int, int], ...]
    errors: tuple[Error, ...]
    outcome: str

    @property
    def score(self) -> Fraction | None:
        return Fraction(self.points, self.denominator) if self.denominator else None


class Ballot(Frozen):
    presentation: Hash
    kind: Literal["human", "model", "automatic"]
    independence: Hash
    left: Marks
    right: Marks
    preference: Literal["left", "right", "tie"]

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True)
class Audit:
    assignment: Assignment
    ballot: Ballot

    def read(self, plan: Freeze) -> tuple[Summary, Summary, bool]:
        p = self.assignment.display
        if p.freeze != plan.key or self.ballot.presentation != p.key:
            raise ValueError("Foreign vote.")
        left = self.ballot.left.scores(plan, p.stage)
        right = self.ballot.right.scores(plan, p.stage)
        if self.assignment.candidate == "left":
            return right, left, self.ballot.preference == "right"
        return left, right, self.ballot.preference == "left"

    def ordered(self) -> tuple[Marks, Marks]:
        if self.assignment.candidate == "left":
            return self.ballot.right, self.ballot.left
        return self.ballot.left, self.ballot.right

    def outcome(self) -> str:
        # Different rationale references alone do not change the grade.
        return digest(
            [[m.outcome, [_grade(i) for i in m.items]] for m in self.ordered()]
        )


def _grade(item: Mark) -> tuple[str, int, bool, tuple[Error, ...]]:
    return item.unit, item.points, item.retained, tuple(sorted(item.errors))


class UnresolvedGrade(ValueError):
    """A valid third assessment could not settle a primary grade."""


def _resolve(plan: Freeze, stage: Stage, a: Marks, b: Marks, third: Marks) -> Summary:
    # Delivery state comes from custody. It is never a majority decision.
    if a.outcome != b.outcome or third.outcome != a.outcome:
        raise ValueError("Conflicting delivery evidence.")
    selected = []
    for first, second, judge in zip(a.items, b.items, third.items, strict=True):
        x, y, z = map(_grade, (first, second, judge))
        if x == y:
            if x[-1] != z[-1]:
                raise UnresolvedGrade("Resolve the conflicting critical finding.")
            selected.append(first)
        elif z == x or z == y:
            selected.append(judge)
        else:
            raise UnresolvedGrade("No independent resolution of the disputed unit.")
    return Marks(outcome=a.outcome, items=tuple(selected)).scores(plan, stage)


@dataclass(frozen=True)
class Ruling:
    votes: tuple[Hash, Hash]
    adjudicator: Audit
    reason: Hash


@dataclass(frozen=True)
class Pair:
    first: Audit
    second: Audit
    ruling: Ruling | None = None
    # Original numerical grades survive an unresolved additional assessment.
    review_pending: bool = False
    # A third reviewer can be required by relationships alone. Preserve
    # reverse preference without giving that reviewer a casting grade.
    relationship_reverse: bool = False

    @property
    def roster(self) -> frozenset[tuple[str, str]]:
        return frozenset(
            (v.assignment.display.reviewer, v.ballot.kind)
            for v in (self.first, self.second)
        )

    def needs_ruling(self, plan: Freeze) -> bool:
        """Only compare two independently complete votes before requesting a third."""
        _, _, reverse = self.first.read(plan)
        _, _, other = self.second.read(plan)
        return (
            self.first.outcome() != self.second.outcome()
            or reverse != other
            or (self.first.ballot.preference == "tie")
            != (self.second.ballot.preference == "tie")
        )

    def scores_if_resolved(self, plan: Freeze) -> tuple[Summary, Summary, bool] | None:
        """Retain all votes when adjudication is inconclusive. Never impute a score."""
        try:
            return self.read(plan)
        except UnresolvedGrade:
            if not self.review_pending:
                raise
            return None

    def read(self, plan: Freeze) -> tuple[Summary, Summary, bool]:
        a = self.first.assignment.display
        seen = set()
        independent = set()

        def check(vote: Audit) -> tuple[Summary, Summary, bool]:
            p = vote.assignment.display
            if (
                p.reviewer in seen
                or vote.ballot.independence in independent
                or p.language != a.language
                or p.stage != a.stage
                or vote.assignment.editions != self.first.assignment.editions
                or vote.ballot.kind == "automatic"
            ):
                raise ValueError("Incomparable, automated or repeated blind vote.")
            seen.add(p.reviewer)
            independent.add(vote.ballot.independence)
            return vote.read(plan)

        left, right, reverse = check(self.first)
        _, _, other = check(self.second)
        disagree = self.needs_ruling(plan)
        if disagree or self.ruling:
            if not self.ruling or self.ruling.votes != (
                self.first.ballot.key,
                self.second.ballot.key,
            ):
                raise ValueError("Missing independent adjudication.")
            if not disagree:
                raise ValueError("Cannot replace agreeing votes.")
            judge = self.ruling.adjudicator
            _, _, against = check(judge)
            left, right = (
                _resolve(plan, a.stage, first, second, third)
                for first, second, third in zip(
                    self.first.ordered(),
                    self.second.ordered(),
                    judge.ordered(),
                    strict=True,
                )
            )
            reverse = reverse or against
        return left, right, reverse or other or self.relationship_reverse


class Checks(Frozen):
    freeze: Hash
    control_first: Triple
    candidate_first: Triple
    ledger_audit: Hash
    custody_audit: Hash
    recovery_audit: Hash
    security_audit: Hash
    reading_audit: Hash
    all_clear: bool
    expected_citations: int = Field(gt=0)
    verified_citations: int = Field(ge=0)
    elapsed_ms: int = Field(gt=0)
    actual_nano: int = Field(ge=0)
    outstanding_nano: int = Field(ge=0)


@dataclass(frozen=True)
class Comparison:
    plan: Freeze
    pairs: tuple[Pair, Pair, Pair]
    checks: Checks

    def improved(
        self, *, review: ReviewDecision | None = None, expected: Hash | None = None
    ) -> bool:
        origin = None
        if review is not None or expected is not None:
            from .experiment_review_decision import checked_review

            proof = checked_review(review, expected)
            game = proof.identify(self)
            # Preserve the observed grade. Decision-specific dependencies are
            # enforced separately when using it to recommend expansion.
            origin = proof.roster
        elif any(pair.roster != self.pairs[0].roster for pair in self.pairs):
            return False
        guard = self.checks
        if (
            not guard.all_clear
            or any(pair.review_pending for pair in self.pairs)
            or guard.freeze != self.plan.key
            or guard.expected_citations != guard.verified_citations
            or guard.elapsed_ms > 1000 * self.plan.rules.max_seconds
            or guard.outstanding_nano
            or guard.actual_nano > self.plan.rules.max_per_sample
        ):
            return False
        better = False
        for lang, pair, control, candidate in zip(
            LOCALE, self.pairs, guard.control_first, guard.candidate_first, strict=True
        ):
            if pair.first.assignment.editions != (candidate, control):
                raise ValueError("Votes do not match the verified first editions.")
            p = pair.first.assignment.display
            if p.language != lang or p.stage != "first_visible":
                raise ValueError("Need the three original first deliveries.")
            plan = self.plan if origin is None else origin.origin(game, lang)
            old, new, reverse = pair.read(plan)
            if (
                reverse
                or old.errors
                or new.errors
                or old.outcome != "delivered"
                or new.outcome != "delivered"
                or new.points < old.points
                or new.retained < old.retained
                or not new.important
            ):
                return False
            better |= new.points > old.points
        return better


def request_expansion(
    results: tuple[Comparison, ...],
    *,
    frozen: tuple[Hash, ...],
    budget: int,
    review: ReviewDecision | None = None,
    expected: Hash | None = None,
) -> bool:
    """Evidence for a separate user decision. No adoption flag exists here."""
    if len(results) < 2 or tuple(r.plan.key for r in results) != frozen:
        return False
    if review is not None or expected is not None:
        from .experiment_review_decision import checked_review

        proof = checked_review(review, expected)
        eligible = proof.funded(results, budget)
        grades = tuple(r.improved(review=proof, expected=expected) for r in results)
        return eligible and all(grades) and all(proof.permitted(i) for i in (0, 1))
    batch_risk(
        tuple(r.plan for r in results), approved_nano=budget, prior_unresolved_nano=0
    )
    roster = results[0].pairs[0].roster
    return all(r.pairs[0].roster == roster and r.improved() for r in results)
