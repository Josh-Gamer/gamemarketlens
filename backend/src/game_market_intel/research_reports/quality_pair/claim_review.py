"""Evidence-bound review of shared decisions and their language realizations.

An answer cannot withdraw a shared fact. A conflict travels back to shared
review. A local defect travels to the language editor. Until those returns
are resolved their impact closure is withheld in every edition.
"""

from __future__ import annotations

from collections import Counter
from typing import Literal

from pydantic import Field

from game_market_intel.publication.reader import offer_owner, offer_text

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash, Key, Text
from . import editions, saved_game_credit
from .claim_graph import UNMEASURED, Claim, FieldText, Frozen, Graph, Relation, wording
from .content import Row
from .reading_coverage import Coverage


class SourceCheck(Frozen):
    evidence: Key
    role: Literal["support", "contrary"]
    # Offsets into the retained statement, never into arbitrary external material.
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    span_sha256: Hash


class FieldCheck(Frozen):
    field: Key
    source_sha256: Hash
    reading_sha256: Hash
    meaning: Literal["kept", "changed", "missing", "unsupported"]
    attribution: Literal["accurate", "changed", "missing"]
    limits: Literal["intact", "lost", "overstated"]
    figures: Literal["exact", "changed", "missing"]


class Decision(Frozen):
    unit_id: Key
    version: Hash
    action: Literal["accept", "unsupported", "revise", "omit", "exclude", "duplicate"]
    relation: Relation
    explanation: Text
    checked: tuple[SourceCheck, ...] = Field(min_length=1, max_length=24)
    fields: tuple[FieldCheck, ...] = Field(min_length=1, max_length=7)
    counterevidence: Literal["accounted", "ignored", "none"]
    shared_objection: bool


class Reading(Frozen):
    unit_id: Key
    version: Hash
    fields: tuple[FieldText, ...] = Field(min_length=1, max_length=7)
    credit: str = Field(max_length=300)
    deterministic: bool

    @property
    def draft(self) -> str | dict[str, str]:
        if len(self.fields) == 1 and self.fields[0].field == "text":
            return self.fields[0].text
        return {w.field: w.text for w in self.fields}


class Review(Frozen):
    graph_sha256: Hash
    language: ReportLanguage | None
    material_sha256: Hash
    decisions: tuple[Decision, ...] = Field(min_length=1, max_length=144)


type Issue = Literal[
    "unmeasured_relationship",
    "shared_dispute",
    "field_loss",
    "counterevidence",
    "review_return",
    "wrong_relation",
]


class Return(Frozen):
    unit_id: Key
    route: Literal["shared", "language", "exclude"]
    reason: Issue
    decision_sha256: Hash


def realize(
    original: JointReportExport,
    graph: Graph,
    packet: Row,
    language: ReportLanguage,
    prose: Row,
    targets: tuple[str, ...],
) -> tuple[Reading, ...]:
    """The language stage supplies only prose. Facts and credits come from custody."""
    if packet["edition_sha256"] != graph.packet_sha256 or len(targets) != len(
        set(targets)
    ):
        raise ValueError("Realization input differs.")
    units = {r["unit_id"]: r for r in packet["units"]}
    evidence = packet["evidence"]
    bound = saved_game_credit.review_credits(
        original, units, evidence, attribute_critic_analysis=True, include_store=True
    )
    typed = editions.localized_fact_fields(original, language)
    catalog = {f.fact_id: f for f in original.report.structured_facts}
    index = graph.index
    expected = set()
    result = []
    for key in targets:
        c = index[key]
        f = catalog.get(c.supports[0])
        if f and f.kind == "offer" and c.classification == "observation":
            offer = offer_owner(original, f)
            if not offer or key not in bound or len(c.refs) != 1:
                raise ValueError("Historical price needs an attributable saved offer.")
            typed[key] = offer_text(offer, language=language)
        if key in typed:
            draft: object = typed[key]
        else:
            expected.add(key)
            draft = prose.get(key)
        fields = wording(draft)
        if tuple(w.field for w in fields) != tuple(w.field for w in c.fields) or any(
            not w.text.strip() for w in fields
        ):
            raise ValueError("Language stage changed shared field inventory.")
        if key in bound:
            credit = bound[key][tuple(editions.LOCALE).index(language)]
        else:
            credit = (
                saved_game_credit.credit(
                    units[key],
                    evidence,
                    language,
                    {"reading": draft},
                    use_source_statement=True,
                    paraphrased=True,
                    attribute_critic_analysis=True,
                )
                or ""
            )
        result.append(
            Reading(
                unit_id=key,
                version=c.version,
                fields=fields,
                credit=credit,
                deterministic=key in typed,
            )
        )
    if prose.keys() != expected:
        raise ValueError("Missing or extra prose, or a typed fact override.")
    return tuple(result)


def material(
    graph: Graph,
    language: ReportLanguage | None,
    targets: tuple[str, ...],
    readings: tuple[Reading, ...],
) -> str:
    if (
        not targets
        or len(targets) != len(set(targets))
        or (language is None and readings)
        or (language is not None and tuple(r.unit_id for r in readings) != targets)
    ):
        raise ValueError("Review requires the exact target inventory.")
    return digest(
        [graph.sha256, language, targets, [r.model_dump(mode="json") for r in readings]]
    )


def _check_sources(c: Claim, vote: Decision, evidence: Row) -> None:
    if tuple(v.evidence for v in vote.checked) != c.refs:
        raise ValueError("Review skipped, repeated or substituted evidence.")
    for check in vote.checked:
        text = evidence[check.evidence]["statement"]
        span = text[check.start : check.end]
        if (
            check.role != ("support" if check.evidence in c.supports else "contrary")
            or check.end > len(text)
            or not span.strip()
            or digest(span) != check.span_sha256
        ):
            raise ValueError("Review cites a different role or source span.")


def _field_loss(c: Claim, vote: Decision, reading: Reading | None) -> bool:
    actual = reading.fields if reading else c.fields
    if tuple(w.field for w in vote.fields) != tuple(w.field for w in c.fields):
        raise ValueError("Review incompletely accounts for the wording.")
    loss = False
    for source, target, grade in zip(c.fields, actual, vote.fields, strict=True):
        if (
            target.field != source.field
            or grade.source_sha256 != digest(source.text)
            or grade.reading_sha256 != digest(target.text)
        ):
            raise ValueError("Review concerns another field or reading.")
        if (
            grade.meaning != "kept"
            or grade.limits != "intact"
            or grade.figures != "exact"
            or grade.attribution != "accurate"
        ):
            loss = True
        if reading and not reading.deterministic:
            if source.field == "priority" and source.text != target.text:
                loss = True
            # Same multiset per field, including repeated measurements. Source
            # and unit bindings are additionally reviewed in their own context.
            if _anchors(source.text) != _anchors(target.text):
                loss = True
    return loss


def _anchors(text: str) -> Counter[str]:
    import re

    from ..report_language import NUMERIC_ANCHOR_PATTERN, SOURCE_LINK_PATTERN

    return Counter(re.findall(rf"{SOURCE_LINK_PATTERN}|{NUMERIC_ANCHOR_PATTERN}", text))


def assess(
    graph: Graph,
    evidence: Row,
    targets: tuple[str, ...],
    ballot: Review,
    *,
    language: ReportLanguage | None = None,
    readings: tuple[Reading, ...] = (),
) -> tuple[Return, ...]:
    if (
        ballot.graph_sha256 != graph.sha256
        or ballot.language != language
        or ballot.material_sha256 != material(graph, language, targets, readings)
        or tuple(v.unit_id for v in ballot.decisions) != targets
        or {k: digest(v) for k, v in evidence.items()}
        != {f.evidence: f.record_sha256 for f in graph.facts}
    ):
        raise ValueError("Review does not match this stage, revision or evidence.")
    index = graph.index
    by_key = {r.unit_id: r for r in readings}
    issues = []
    for v in ballot.decisions:
        c = index[v.unit_id]
        r = by_key.get(c.key)
        if (
            v.version != c.version
            or (r and r.version != c.version)
            or not v.explanation.strip()
        ):
            raise ValueError("Stale or unexplained review.")
        _check_sources(c, v, evidence)
        loss = _field_loss(c, v, r)
        route: Literal["shared", "language", "exclude"] = (
            "shared" if not r else "language"
        )
        reason: Issue
        if v.shared_objection or (
            r
            and (
                v.action == "unsupported"
                or any(g.meaning == "unsupported" for g in v.fields)
            )
        ):
            route, reason = "shared", "shared_dispute"
        elif v.relation != c.link.relation:
            reason = "wrong_relation"
        elif v.counterevidence != ("accounted" if c.contradicts else "none"):
            reason = "counterevidence"
        elif loss:
            reason = "field_loss"
        elif c.link.relation in UNMEASURED:
            route, reason = "exclude", "unmeasured_relationship"
        elif v.action != "accept":
            reason = "review_return"
        else:
            continue
        issues.append(
            Return(
                unit_id=c.key,
                route=route,
                reason=reason,
                decision_sha256=digest(v.model_dump(mode="json")),
            )
        )
    return tuple(issues)


def retained_vote(claim: Claim, vote: Decision) -> Row:
    """Adapter for the existing receipt-backed Web and PDF reader after assess."""
    if (
        vote.action != "accept"
        or vote.unit_id != claim.key
        or vote.version != claim.version
    ):
        raise ValueError("Only the reviewed version can be retained.")
    return dict(
        action="accept",
        reason="supported",
        evidence_ids=list(claim.refs),
        explanation=vote.explanation,
        coverage=Coverage(meaning="kept", scope="kept", figures="kept").model_dump(),
    )
