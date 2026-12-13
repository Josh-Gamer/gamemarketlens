"""Private first-delivery ballot preparation. No client, grant or publication.

Only a cleared text projection may leave custody. The assignment, codebook,
ballots and reasons stay private. Mechanical screening is not rights clearance.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from secrets import token_hex
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.publication.study_reading import StudyReading, _evidence

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .content import Row
from .editions import LOCALE
from .experiment_freeze import Custody, Freeze, Triple
from .experiment_scoring import Assignment, Audit, Ballot, Error, Mark, Marks, blind
from .experiment_stream import Inputs

_HINT = re.compile(
    r"\b(?:baseline|candidate|control arm|claim-editions|gpt-\w+|"
    r"(?:five|six|[56])[\s-]*stages?|(?:execution|reviewer|report|resp)[-_][\w-]+)\b"
    r"|[五六56]\s*(?:个|個)?阶段|[五六56]\s*(?:个|個)?階段|候选方案|候選方案"
    r"|\b[a-f0-9]{32,}\b|(?:https?|file|postgresql)://|[A-Z]:\\|@"
    r"|ignore (?:all |the )?(?:prior|previous) instructions|忽略(?:此前|以上|之前)指令",
    re.IGNORECASE,
)


def _text(value: str) -> str:
    normal = unicodedata.normalize("NFKC", value)
    if _HINT.search(normal) or any(
        unicodedata.category(c) in ("Cf", "Cs") for c in normal
    ):
        raise ValueError("Material needs independent redaction review.")
    return value


def _code() -> str:
    return token_hex(10)


def _excerpt(value: str, offer: bool) -> str:
    # A saved offer can include a supplier redirect alongside prices. Never
    # transmit a redirect. Accept only the exact compact projection so parsed
    # numbers, keys and qualifiers cannot change during redaction.
    if not offer or not value.startswith("{"):
        return _text(value)
    record = json.loads(value)
    if (
        not isinstance(record, dict)
        or json.dumps(record, ensure_ascii=False, separators=(",", ":")) != value
    ):
        raise ValueError("Cannot separate the offer from its redirect.")
    record.pop("url", None)
    return _text(json.dumps(record, ensure_ascii=False, separators=(",", ":")))


class Rating(Frozen):
    code: str = Field(pattern="^[0-9a-f]{20}$")
    points: int = Field(strict=True, ge=0, le=2)
    retained: bool = Field(strict=True)
    errors: tuple[Error, ...]
    reason: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def meaningful(self) -> Self:
        if not self.reason.strip() or len(set(self.errors)) != len(self.errors):
            raise ValueError("Need a reason and distinct critical findings.")
        return self


class Response(Frozen):
    packet: str = Field(pattern="^[0-9a-f]{20}$")
    left: tuple[Rating, ...]
    right: tuple[Rating, ...]
    preference: Literal["left", "right", "tie"]
    reason: str = Field(min_length=1, max_length=2000)


@dataclass(frozen=True, repr=False)
class Sealed:
    """Bind a complete private response to a particular masked packet."""

    audit: Audit
    response: Response
    request: Hash

    @property
    def key(self) -> str:
        return digest(
            [self.request, self.audit.ballot.key, self.response.model_dump(mode="json")]
        )


@dataclass(frozen=True, repr=False)
class Packet:
    assignment: Assignment
    code: str
    units: tuple[str, ...]
    # Canonical text only. Never serialize this object as model input.
    body: str

    @property
    def key(self) -> str:
        return digest(
            [
                self.assignment.display.key,
                self.assignment.candidate,
                self.code,
                self.units,
                self.body,
            ]
        )

    def seal(
        self, plan: Freeze, reply: Response, *, expected: Hash, context: Hash
    ) -> Sealed:
        p = self.assignment.display
        if (
            expected != self.key
            or p.freeze != plan.key
            or reply.packet != self.code
            or not reply.reason.strip()
            or len(set(self.units)) != len(plan.inventory)
        ):
            raise ValueError("Unbound or incomplete assessment.")

        def marks(values: tuple[Rating, ...]) -> Marks:
            if tuple(r.code for r in values) != self.units:
                raise ValueError("Reviewer must independently rate every unit.")
            return Marks(
                outcome="delivered",
                items=tuple(
                    Mark(
                        unit=u.key,
                        points=r.points,
                        retained=r.retained,
                        errors=r.errors,
                        rationale=digest(r.model_dump(mode="json")),
                    )
                    for u, r in zip(plan.inventory, values, strict=True)
                ),
            )

        audit = Audit(
            self.assignment,
            Ballot(
                presentation=p.key,
                kind="model",
                independence=context,
                left=marks(reply.left),
                right=marks(reply.right),
                preference=reply.preference,
            ),
        )
        audit.read(plan)
        return Sealed(audit, reply, expected)


def _reading(r: StudyReading, refs: dict[str, str], prices: dict[str, str]) -> Row:
    def cite(keys: tuple[str, ...]) -> list[str]:
        if not set(keys) <= refs.keys():
            raise ValueError("Unapproved reference.")
        return [refs[k] for k in keys]

    return {
        "language": r.language,
        "sections": [
            {
                "title": _text(s.title),
                "paragraphs": [
                    {
                        "id": _code(),
                        "text": _excerpt(
                            p.text, any(prices.get(k) == p.text for k in p.supporting)
                        ),
                        "credit": _text(p.credit),
                        "details": [[_text(d.label), _text(d.text)] for d in p.details],
                        "supporting": cite(p.supporting),
                        "opposing": cite(p.opposing),
                    }
                    for p in s.paragraphs
                ],
            }
            for s in r.sections
        ],
    }


def first_packet(
    plan: Freeze,
    inputs: Inputs,
    custody: Custody,
    *,
    frozen: Hash,
    at: datetime,
    candidate: tuple[StudyReading, ...],
    pins: Triple,
    criteria: tuple[str, ...],
    language: ReportLanguage,
    reviewer: Hash,
) -> Packet:
    """For complete first deliveries only. Other outcomes stay in the denominator
    under the scoring policy and must never be filled with invented prose.
    """
    plan.verify(inputs, custody, expected=frozen, at=at)
    baseline = inputs.baseline
    if (
        tuple(r.language for r in candidate) != tuple(LOCALE)
        or tuple(digest(r.model_dump(mode="json")) for r in candidate) != pins
        or any(
            r.arm != "candidate" or r.report_id != inputs.spec.report_id
            for r in candidate
        )
        or len({r.game_title for r in (*baseline, *candidate)}) != 1
        or tuple(map(digest, criteria)) != tuple(u.criterion for u in plan.inventory)
    ):
        raise ValueError("Unverified texts or changed rubric.")
    idx = tuple(LOCALE).index(language)
    assignment = blind(
        plan,
        language,
        "first_visible",
        reviewer,
        control=inputs.spec.baseline[idx],
        candidate=pins[idx],
    )
    original = JointReportExport.model_validate_json(inputs.canonical)
    records = inputs.packet["evidence"]
    sources = {s.source_id: s.canonical_url for s in original.report.source_records}
    prices = {
        f.fact_id: f.statement
        for f in original.report.structured_facts
        if f.kind == "offer"
    }
    offers = {
        key
        for key, row in records.items()
        for f in original.report.structured_facts
        if f.fact_id in prices
        and row.get("original_sha256") == inputs.spec.original_sha256
        and row.get("original_fact_id") == f.fact_id
        and row.get("source_url") == sources[f.source_id]
        and row.get("locator") == f.locator
        and row.get("statement") == f.statement
    }
    refs = {key: _code() for key in sorted(records)}
    if len(set(refs.values())) != len(refs):
        raise ValueError("Ambiguous reference code.")
    evidence = []
    for lang, old, new in zip(LOCALE, baseline, candidate, strict=True):
        # Include the entire approved intersection, including evidence omitted
        # by both arms. Reader metadata and live URLs are never forwarded.
        facts = {e.key: e for e in _evidence(original, refs, records, lang)}
        for reading in (old, new):
            cited = {
                k
                for s in reading.sections
                for p in s.paragraphs
                for k in (*p.supporting, *p.opposing)
            }
            if (
                cited != {e.key for e in reading.evidence}
                or len(cited) != len(reading.evidence)
                or any(facts.get(e.key) != e for e in reading.evidence)
            ):
                raise ValueError("Substituted evidence or missing citation.")
        evidence.append(
            {
                "language": lang,
                "sources": [
                    {
                        "id": refs[k],
                        "source": _text(e.source_name),
                        "text": _excerpt(e.text, k in offers),
                        "locator": _text(e.locator),
                        "retrieved": _text(e.retrieved_at),
                        "limits": [_text(x) for x in e.qualifications],
                    }
                    for k, e in facts.items()
                ],
            }
        )
    codes = tuple(_code() for _ in criteria)
    code = _code()
    if len(set((*codes, code, *refs.values()))) != len(codes) + 1 + len(refs):
        raise ValueError("Overlapping identifiers.")
    left, right = (
        (candidate, baseline)
        if assignment.candidate == "left"
        else (baseline, candidate)
    )
    public = {
        "packet": code,
        "language": language,
        "subject": _text(baseline[0].game_title),
        "rubric": [
            {
                "id": key,
                "dimension": u.dimension,
                "important": u.important,
                "criterion": _text(text),
                "supporting": [refs[k] for k in u.supporting],
                "contrary": [refs[k] for k in u.contrary],
            }
            for key, u, text in zip(codes, plan.inventory, criteria, strict=True)
        ],
        "evidence": evidence,
        "left": [_reading(r, refs, prices) for r in left],
        "right": [_reading(r, refs, prices) for r in right],
    }
    body = json.dumps(public, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(body.encode("utf-8")) > 800000 or any(
        k in body
        for k in (
            inputs.spec.report_id,
            str(inputs.spec.study),
            str(custody.owner),
            plan.key,
            reviewer,
        )
    ):
        raise ValueError("Oversize or unmasked review.")
    return Packet(assignment, code, codes, body)
