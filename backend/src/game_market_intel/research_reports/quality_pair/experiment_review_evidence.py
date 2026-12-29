"""Rebuild synthetic findings from frozen observations and bounded objections.

Subject, lineage, scope and direction are source-side inputs. This reducer
cannot infer the meaning of prose, collect evidence, vote or change a grade.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, StrictInt

from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_review_decision import Conclusion, Finding, ReviewScope

type Assessment = Literal["support", "oppose", "uncertain"]
type Rebuttal = Literal["none", "invalid", "insufficient", "valid"]
type _Resolution = Literal[
    "unchallenged", "refuted", "misreading", "report-defect", "insufficient"
]


class Claim(Frozen):
    """One report assertion and the judgment being checked independently."""

    unit: StrictInt = Field(ge=1, le=11)
    side: Literal["control", "candidate"]
    rubric: StrictInt = Field(ge=0)
    claim: Hash
    subject: Hash
    scope: Hash
    locations: tuple[Hash, ...] = Field(min_length=1)
    requirement: Literal["cited", "independent"] = "cited"
    # An explicit comparison language is required for a translation claim.
    comparison_language: ReportLanguage | None = None
    assessment: Assessment = "support"

    @property
    def key(self) -> Hash:
        # The object of an objection must not depend on a later ruling.
        subject = self.model_dump(mode="json", exclude={"assessment"})
        return digest(["review-claim-v1", subject])


class Observation(Frozen):
    """One location. Projections retain the original observation's identity."""

    location: Hash
    claim: Hash
    subject: Hash
    scope: Hash
    origin: Hash | None
    # Independently registered upstream observation, shared by syndications.
    # Omit when it cannot be established from the frozen sources.
    upstream: Hash | None = None
    direction: Literal["support", "oppose", "unknown"]
    equivalent_to: Hash | None = None
    # Name the specific locations corrected, independently of source identity.
    rebuts: tuple[Hash, ...] = ()

    def applicable(self, claim: Claim) -> bool:
        return (
            self.origin is not None
            and self.direction != "unknown"
            and self.scope == claim.scope
        )


class Objection(Frozen):
    """Bind both sides of an objection to the whole preregistered claim."""

    target: Hash
    locations: tuple[Hash, ...] = Field(min_length=1)
    rebuttal: tuple[Hash, ...] = ()


type _Rows = tuple[Observation, ...]


def _response(
    claim: Claim, cited: _Rows, objections: _Rows, responses: _Rows
) -> Rebuttal:
    if not responses:
        return "none"
    challenged = {v.location for v in objections}
    prior = (*objections, *cited)
    original = {key for v in prior for key in (v.origin, v.upstream) if key}
    covered = {location for row in responses for location in row.rebuts}
    if not covered <= challenged:
        raise ValueError("Different challenged observation.")
    if any(
        v.origin in original or v.upstream in original or v.scope != claim.scope
        for v in responses
    ):
        return "invalid"
    if not all(v.applicable(claim) and v.upstream for v in (*prior, *responses)):
        return "insufficient"
    if any(v.direction == claim.assessment for v in objections) or any(
        v.direction != claim.assessment or not v.rebuts for v in responses
    ):
        return "invalid"
    return "valid" if covered == challenged else "insufficient"


def _resolve(
    claim: Claim,
    cited: _Rows,
    challenge: Objection | None,
    reply: Rebuttal,
    additional_conflict: bool,
) -> _Resolution:
    required = 2 if claim.requirement == "independent" else 1
    applicable = [v for v in cited if v.applicable(claim)]
    support = {v.origin for v in applicable if v.direction == "support"}
    contrary = any(v.direction == "oppose" for v in applicable)
    if (
        claim.assessment == "uncertain"
        or len(applicable) < len(cited)
        or (contrary and support)
    ):
        return "insufficient"
    satisfied = len(support) >= required
    if required == 2 and satisfied:
        # Distinct publishers can repeat the same study. Both the native
        # origin and the independently frozen observation must differ.
        known = [v for v in applicable if v.upstream is not None]
        satisfied = any(
            a.origin != b.origin and a.upstream != b.upstream
            for a in known
            for b in known
        )
        if not satisfied and len(known) != len(applicable):
            return "insufficient"
    if satisfied != (claim.assessment == "support"):
        return "misreading"
    # An unused positive row cannot establish corroboration in the report.
    duplicate = not satisfied and not contrary
    if (additional_conflict and not duplicate) or (challenge and reply != "valid"):
        return "insufficient"
    if claim.assessment == "oppose":
        return "report-defect"
    return "refuted" if challenge else "unchallenged"


def _finding(
    claim: Claim, index: dict[Hash, Observation], challenge: Objection | None
) -> tuple[Finding, Rebuttal]:
    def load(locations: tuple[Hash, ...]) -> _Rows:
        if len(set(locations)) != len(locations):
            raise ValueError("Repeated evidence location.")
        rows = []
        for key in locations:
            row = index.get(key)
            if row is None or (row.subject, row.claim) != (claim.subject, claim.claim):
                raise ValueError("Different evidence binding.")
            rows.append(row)
        return tuple(rows)

    cited = load(claim.locations)
    objections = load(challenge.locations) if challenge else ()
    responses = load(challenge.rebuttal) if challenge else ()
    reply = _response(claim, cited, objections, responses)
    # An uncited matching observation cannot repair the submitted support.
    # An applicable counterexample omitted from the objection still matters.
    addressed = {v.location for v in objections}
    other = tuple(
        v
        for v in index.values()
        if v.claim == claim.claim
        and v.subject == claim.subject
        and v.applicable(claim)
        and v.direction != claim.assessment
        and v.location not in addressed
        and v.location not in claim.locations
    )
    disposition = _resolve(claim, cited, challenge, reply, bool(other))
    basis = digest(
        [
            "review-basis-v1",
            claim.key,
            [v.model_dump(mode="json") for v in cited],
            [v.model_dump(mode="json") for v in objections],
            [v.model_dump(mode="json") for v in responses],
            [v.model_dump(mode="json") for v in other],
            reply,
        ]
    )
    objection = None
    if challenge:
        objection = digest(["review-objection-v1", challenge.model_dump(mode="json")])
    elif disposition != "unchallenged":
        objection = digest(["review-source-check-v1", claim.key, basis])
    observations = tuple(
        digest([v.subject, v.origin])
        if v.applicable(claim) and v.direction == claim.assessment
        else None
        for v in cited
    )
    finding = Finding(
        unit=claim.unit,
        side=claim.side,
        rubric=claim.rubric,
        claim=claim.claim,
        scope=claim.scope,
        locations=claim.locations,
        observations=observations,
        requirement=claim.requirement,
        objection=objection,
        basis=basis,
        resolution=disposition,
    )
    return finding, reply


class SourceReading(Frozen):
    """Independent synthetic register for a measured threshold objection.

    Freeze subject, scope (including unit and period), original observation
    and rule before dispatch. A translated row keeps its original source.
    The reader supplies a measured integer in the frozen unit, not a verdict.
    """

    original: Hash
    location: Hash
    subject: Hash
    claim: Hash
    scope: Hash
    actual: StrictInt | None
    minimum: StrictInt
    corrects: tuple[Hash, ...] = ()

    def observation(self) -> Observation:
        return Observation(
            location=self.location,
            origin=self.original,
            upstream=self.original,
            claim=self.claim,
            subject=self.subject,
            scope=self.scope,
            direction=(
                "unknown"
                if self.actual is None
                else "support"
                if self.actual >= self.minimum
                else "oppose"
            ),
            rebuts=self.corrects,
        )


class EvidenceSet(Frozen):
    readings: tuple[SourceReading, ...] = ()
    claims: tuple[Claim, ...] = Field(min_length=1)
    observations: tuple[Observation, ...] = Field(min_length=1)
    conclusions: tuple[Conclusion, ...] = Field(min_length=1)
    objections: tuple[Objection, ...] = ()

    def verify_register(self) -> None:
        """Never release a restriction from a direction or source label alone."""
        raw = {r.location: r for r in self.readings}
        facts = {v.location: v for v in self.observations}
        claims = {v.claim: v for v in self.claims}
        if len(raw) != len(self.readings):
            raise ValueError("Duplicate original reading.")
        minima: dict[Hash, int] = {}
        for key, reading in raw.items():
            row = facts.get(key)
            item = claims.get(reading.claim)
            if (
                item is None
                or reading.subject != item.subject
                or row != reading.observation()
                or minima.setdefault(reading.claim, reading.minimum) != reading.minimum
            ):
                raise ValueError("Different source reading.")
        for issue in self.objections:
            if not set(issue.locations + issue.rebuttal) <= raw.keys():
                raise ValueError("Missing source reading.")

    @property
    def discovery(self) -> Hash:
        """Freeze scope and sources without prescribing reviewer responses."""
        data = self.model_dump(mode="json", exclude={"objections"})
        for row in data["claims"]:
            del row["assessment"]
        return digest(["review-discovery-v1", data])

    @property
    def commitment(self) -> Hash:
        return digest(["review-evidence-v1", self.model_dump(mode="json")])

    def _read(self) -> tuple[ReviewScope, dict[Hash, Rebuttal]]:
        rows = {v.location: v for v in self.observations}
        if len(rows) != len(self.observations):
            raise ValueError("Repeated source location.")
        for row in self.observations:
            if row.origin is None and row.direction != "unknown":
                raise ValueError("Missing observation has a direction.")
            if len(set(row.rebuts)) != len(row.rebuts):
                raise ValueError("Repeated rebuttal target.")
        challenges = {v.target: v for v in self.objections}
        if len(challenges) != len(self.objections) or not challenges.keys() <= {
            v.key for v in self.claims
        }:
            raise ValueError("Different or repeated objection target.")
        findings = []
        replies = {}
        for claim in self.claims:
            result, reply = _finding(claim, rows, challenges.get(claim.key))
            findings.append(result)
            replies[claim.claim] = reply
        scope = ReviewScope(findings=tuple(findings), conclusions=self.conclusions)
        scope.resolve()
        return scope, replies

    def derive(self) -> ReviewScope:
        return self._read()[0]

    def rebuttals(self) -> dict[Hash, Rebuttal]:
        return self._read()[1]

    def verify(self, scope: ReviewScope, *, expected: Hash) -> None:
        if type(expected) is not str or self.commitment != expected:
            raise ValueError("Different frozen evidence.")
        checked = EvidenceSet.model_validate_json(self.model_dump_json())
        rebuilt = checked.derive()
        if (
            type(scope) is not ReviewScope
            or scope != rebuilt
            or scope.commitment != rebuilt.commitment
        ):
            raise ValueError("Different reconstructed review scope.")
