"""Versioned strategic extensions; immutable joint originals remain strict v1."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import JointSectionId, utc
from game_market_intel.sources.itad_projection import Closed, ItadOffer

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, Field(min_length=1, max_length=1600)]
Language = Literal["en", "zh-CN", "zh-TW"]


def fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


_MONTH_NAMES = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
_NAMED_MONTH = re.compile(r"\b(" + "|".join(_MONTH_NAMES) + r")\b", re.IGNORECASE)
_CHINESE_MONTH = re.compile(r"(?<![0-9.,])(0?[1-9]|1[0-2])\s*月")
_DIGITS = re.compile(r"[0-9]+(?:[.,][0-9]+)*")
_ISO_DAY = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
_OBSERVATION_WINDOW_EN = re.compile(
    rf"(?<![0-9.,-])(?P<count>[0-9]+) observations from "
    rf"(?P<start>{_ISO_DAY}) to (?P<end>{_ISO_DAY})(?![0-9-])",
    re.IGNORECASE,
)
_OBSERVATION_WINDOW_ZH = re.compile(
    rf"(?<![0-9-])(?P<start>{_ISO_DAY})\s*至\s*(?P<end>{_ISO_DAY})"
    r"\s*的期[间間][记記][录錄]\s*(?P<count>[0-9]+)\s*次[观觀]察"
)


def _observation_windows(
    text: str, *, chinese: bool = False
) -> list[tuple[int, int, str]]:
    """Bind one explicit count to its ordered dates, independent of word order."""
    pattern = _OBSERVATION_WINDOW_ZH if chinese else _OBSERVATION_WINDOW_EN
    windows = []
    for match in pattern.finditer(text):
        first, last = match["start"], match["end"]
        try:
            if date.fromisoformat(first) > date.fromisoformat(last):
                continue
        except ValueError:
            continue
        windows.append((match.start(), match.end(), f"{match['count']}/{first}/{last}"))
    return windows


def _english_months(text: str) -> list[tuple[int, int, str]]:
    months = []
    for match in _NAMED_MONTH.finditer(text):
        name = match[0].lower()
        # May and march also have non-calendar meanings; require calendar context.
        if name in {"may", "march"} and text.strip().lower() != name:
            before, after = text[: match.start()], text[match.end() :]
            if not (
                re.search(
                    r"\b(in|of|during|since|from|until|through|by|the)\s+$",
                    before,
                    re.I,
                )
                or re.match(r"\s+(?:[0-9]|observations?\b|snapshot\b)", after, re.I)
            ):
                continue
        months.append((match.start(), match.end(), str(_MONTH_NAMES.index(name) + 1)))
    return months


def _numeric_anchors(
    text: str,
    months: list[tuple[int, int, str]],
    windows: list[tuple[int, int, str]],
) -> list[tuple[str, str]]:
    # Sort positions, never values. Only a named observation window is atomic.
    tokens = [(start, ("month", value)) for start, _, value in months]
    tokens.extend((start, ("observation_window", value)) for start, _, value in windows)
    tokens.extend(
        (match.start(), ("number", match[0]))
        for match in _DIGITS.finditer(text)
        if not any(start <= match.start() < end for start, end, _ in months + windows)
    )
    return [token for _, token in sorted(tokens)]


class Wording(Closed):
    """One bound semantic unit, three presentations; never separate analyses."""

    en: Text = Field(
        description=(
            "English reference presentation. Keep numeric clauses short and in "
            "one fixed order, including counts, dates, ranges, prices and percentages."
        )
    )
    zh_cn: Text = Field(
        description=(
            "Complete Simplified Chinese presentation of en. Preserve its exact "
            "digit strings and left-to-right numeric order, including counts before "
            "date ranges. Do not move numeric clauses or omit, duplicate, round or "
            "spell out numbers; use short sentences when needed."
        )
    )
    zh_tw: Text = Field(
        description=(
            "Complete Traditional Chinese presentation of en. Preserve its exact "
            "digit strings and left-to-right numeric order, including counts before "
            "date ranges. Do not move numeric clauses or omit, duplicate, round or "
            "spell out numbers; use short sentences when needed."
        )
    )

    def read(self, language: Language) -> str:
        return (
            self.en
            if language == "en"
            else self.zh_cn
            if language == "zh-CN"
            else self.zh_tw
        )

    @model_validator(mode="after")
    def numeric_anchors(self) -> Self:
        digits = _DIGITS.findall(self.en)
        months = _english_months(self.en)
        windows = _observation_windows(self.en)
        anchors = _numeric_anchors(self.en, months, windows)
        for text in (self.zh_cn, self.zh_tw):
            # Preserve the existing acceptance/read contract for saved wording.
            # A mismatch can use only explicit calendar/window equivalences.
            if _DIGITS.findall(text) == digits:
                continue
            translated_months = (
                [
                    (m.start(), m.end(), str(int(m[1])))
                    for m in _CHINESE_MONTH.finditer(text)
                ]
                if months
                else []
            )
            translated_windows = (
                _observation_windows(text, chinese=True) if windows else []
            )
            if _numeric_anchors(text, translated_months, translated_windows) != anchors:
                raise ValueError("Language presentations changed numeric anchors.")
        return self


class StrategySubject(Closed):
    subject_id: Key
    title: str = Field(min_length=1, max_length=300)
    role: Literal[
        "target", "direct_competitor", "experience_reference", "commercial_reference"
    ]
    original_sha256: Hash
    original_report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    identity: str = Field(min_length=1, max_length=300)
    selection_reason: Text


class StrategyScope(Closed):
    purpose: str = Field(min_length=1, max_length=300)
    platform: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=2, max_length=100)
    as_of: datetime
    recent_days: int = Field(default=90, ge=1, le=365)
    history_days: int = Field(default=365, ge=1, le=730)
    subjects: tuple[StrategySubject, ...] = Field(min_length=1, max_length=6)
    _utc = field_validator("as_of")(utc)

    @model_validator(mode="after")
    def identities(self) -> Self:
        if (
            self.subjects[0].role != "target"
            or any(row.role == "target" for row in self.subjects[1:])
            or len({row.subject_id for row in self.subjects}) != len(self.subjects)
            or len({row.identity for row in self.subjects}) != len(self.subjects)
            or len({row.original_report_id for row in self.subjects})
            != len(self.subjects)
        ):
            raise ValueError(
                "Each strategic subject needs a distinct verified identity."
            )
        return self


class StrategyEvidence(Closed):
    evidence_id: Key
    subject_id: Key
    source_id: Key
    source_url: str = Field(min_length=1, max_length=2000)
    attribution: str = Field(min_length=1, max_length=300)
    original_fact_id: Key
    locator: str = Field(min_length=1, max_length=500)
    section: JointSectionId
    statement: str = Field(min_length=1, max_length=6000)
    observed_at: datetime
    time_basis: Literal["retrieved_snapshot", "source_observation"]
    retrieved_at: datetime
    original_sha256: Hash
    content_sha256: Hash
    nature: Literal["source_fact", "supplier_estimate", "testimony"]
    reading_extent: Literal["retained_fact", "bounded_excerpt"]
    model_allowed: bool
    web_allowed: bool
    pdf_allowed: bool
    _utc = field_validator("observed_at", "retrieved_at")(utc)

    @model_validator(mode="after")
    def retained_content(self) -> Self:
        from game_market_intel.publication.model import public_link

        public_link(self.source_url)
        if self.content_sha256 != hashlib.sha256(self.statement.encode()).hexdigest():
            raise ValueError("Evidence content fingerprint mismatch.")
        if self.observed_at > self.retrieved_at:
            raise ValueError("Observation cannot follow retrieval.")
        return self


class StrategyMetric(Closed):
    metric_id: Key
    subject_id: Key
    evidence_id: Key
    name: Literal["dated_price"]
    value: Decimal | None
    missing_reason: str | None = Field(default=None, min_length=1, max_length=300)
    unit: Literal["currency"] = "currency"
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    region: str = Field(min_length=2, max_length=100)
    platform: str = Field(min_length=1, max_length=100)
    product: str = Field(min_length=1, max_length=300)
    shop: str = Field(min_length=1, max_length=100)
    observed_at: datetime
    nature: Literal["observed", "estimated"]
    _utc = field_validator("observed_at")(utc)

    @model_validator(mode="after")
    def finite_value(self) -> Self:
        if (self.value is None) != (self.missing_reason is not None):
            raise ValueError("Null is explicit missing data, never zero.")
        if self.value is not None and (
            not self.value.is_finite() or not 0 <= self.value <= 10**12
        ):
            raise ValueError("Invalid dated price.")
        return self


class StrategyBundle(Closed):
    schema_version: Literal["strategy_evidence_v1"] = "strategy_evidence_v1"
    scope: StrategyScope
    evidence: tuple[StrategyEvidence, ...] = Field(min_length=1, max_length=192)
    metrics: tuple[StrategyMetric, ...] = Field(max_length=30)
    limitations: tuple[str, ...] = Field(max_length=30)
    synthetic: bool

    @model_validator(mode="after")
    def closed_graph(self) -> Self:
        subjects = {row.subject_id: row for row in self.scope.subjects}
        evidence = {row.evidence_id: row for row in self.evidence}
        if len(evidence) != len(self.evidence) or len(
            {m.metric_id for m in self.metrics}
        ) != len(self.metrics):
            raise ValueError("Duplicate evidence or metric IDs.")
        for row in self.evidence:
            subject = subjects.get(row.subject_id)
            if (
                subject is None
                or row.original_sha256 != subject.original_sha256
                or row.retrieved_at > self.scope.as_of
            ):
                raise ValueError(
                    "Evidence subject, original or observation cutoff mismatch."
                )
        for metric in self.metrics:
            source = evidence.get(metric.evidence_id)
            if (
                source is None
                or metric.subject_id != source.subject_id
                or metric.observed_at != source.observed_at
                or (metric.nature == "estimated")
                != (source.nature == "supplier_estimate")
            ):
                raise ValueError("Metric provenance mismatch.")
            payload = json.loads(source.statement)
            if (
                not isinstance(payload, dict)
                or payload.pop("country", None) != metric.region
            ):
                raise ValueError("Price evidence lacks its exact market.")
            offer = ItadOffer.model_validate_json(json.dumps(payload))
            if (
                metric.value != offer.price.amount
                or metric.currency != offer.price.currency
                or metric.shop != f"itad-shop-{offer.shop.id}"
                or metric.observed_at != offer.timestamp
                or metric.platform != "Windows"
                or metric.product != subjects[metric.subject_id].identity
                or metric.nature != "observed"
                or source.time_basis != "source_observation"
            ):
                raise ValueError("Price metric differs from its retained source value.")
        return self

    def model_input(self) -> dict[str, object]:
        eligible = tuple(row for row in self.evidence if row.model_allowed)
        allowed = {row.evidence_id for row in eligible}
        return {
            "scope": self.scope.model_dump(mode="json"),
            "evidence": [row.model_dump(mode="json") for row in eligible],
            "metrics": [
                row.model_dump(mode="json")
                for row in self.metrics
                if row.evidence_id in allowed
            ],
            "limitations": self.limitations,
        }

    @property
    def sha256(self) -> str:
        """Identity of the complete retained evidence bundle."""
        return fingerprint(self.model_dump(mode="json"))


class FindingContent[Word](Closed):
    finding_id: Key
    section: JointSectionId
    kind: Literal["analysis_judgement", "scenario_assumption", "recommendation"]
    text: Word
    rationale: Word
    subject_ids: tuple[Key, ...] = Field(min_length=1, max_length=6)
    supports: tuple[Key, ...] = Field(
        min_length=1,
        max_length=12,
        description=(
            "Distinct evidence IDs supporting this specific finding; "
            "none may also appear in this finding's counterevidence."
        ),
    )
    counterevidence: tuple[Key, ...] = Field(
        max_length=12,
        description=(
            "Distinct contrary evidence IDs, disjoint from this finding's supports. "
            "Preserve contrary signals; narrow or split mixed claims rather than "
            "listing the same ID in both arrays."
        ),
    )
    confidence: Literal["limited", "moderate", "strong"]
    limitations: Word
    condition: Word | None
    validation_metric: Word | None
    stop_condition: Word | None
    priority: Literal["high", "medium", "low"] | None

    @model_validator(mode="after")
    def actionable(self) -> Self:
        if self.kind == "recommendation" and any(
            value is None
            for value in (
                self.condition,
                self.validation_metric,
                self.stop_condition,
                self.priority,
            )
        ):
            raise ValueError(
                "Recommendations need conditions, a validation metric and a stop rule."
            )
        if (
            set(self.supports) & set(self.counterevidence)
            or len(set(self.supports)) != len(self.supports)
            or len(set(self.counterevidence)) != len(self.counterevidence)
            or len(set(self.subject_ids)) != len(self.subject_ids)
        ):
            raise ValueError("Finding references must be distinct and unambiguous.")
        return self


class StrategyFinding(FindingContent[Wording]):
    """Historical bound wording and unchanged finding semantics."""


class StrategySynthesisContent(Closed):
    findings: tuple[StrategyFinding, ...] = Field(min_length=1, max_length=16)
    executive_finding_ids: tuple[Key, ...] = Field(min_length=1, max_length=3)


class ReviewDecision(Closed):
    finding_id: Key
    status: Literal["supported", "reject", "limited"]
    reason: Wording
    checked_evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=24)


class StrategyReviewContent(Closed):
    decisions: tuple[ReviewDecision, ...] = Field(min_length=1, max_length=16)
    limitations: Wording


class StrategyRoleReceipt(Closed):
    role: Literal["strategy_synthesizer", "evidence_reviewer"]
    version: Literal["strategy-agents-v1"] = "strategy-agents-v1"
    input_sha256: Hash
    output_sha256: Hash
    evidence_ids: tuple[Key, ...] = Field(max_length=192)
    status: Literal["completed"] = "completed"


class StrategyArtifact(Closed):
    schema_version: Literal["strategic_research_v1"] = "strategic_research_v1"
    analysis_id: Key
    generated_at: datetime
    bundle: StrategyBundle
    synthesis: StrategySynthesisContent
    review: StrategyReviewContent
    roles: tuple[StrategyRoleReceipt, StrategyRoleReceipt]
    _utc = field_validator("generated_at")(utc)

    @model_validator(mode="after")
    def validated_support(self) -> Self:
        evidence = {e.evidence_id: e for e in self.bundle.evidence}
        subjects = {s.subject_id for s in self.bundle.scope.subjects}
        findings = {f.finding_id: f for f in self.synthesis.findings}
        decisions = {d.finding_id: d for d in self.review.decisions}
        if (
            len(findings) != len(self.synthesis.findings)
            or len(decisions) != len(self.review.decisions)
            or decisions.keys() != findings.keys()
            or not set(self.synthesis.executive_finding_ids) <= findings.keys()
            or self.generated_at < self.bundle.scope.as_of
        ):
            raise ValueError("Incomplete strategic review or analysis identity.")
        for finding in findings.values():
            refs = (*finding.supports, *finding.counterevidence)
            if (
                not set(finding.subject_ids) <= subjects
                or not set(refs) <= evidence.keys()
                or any(not evidence[key].model_allowed for key in refs)
                or not {evidence[key].subject_id for key in refs}
                <= set(finding.subject_ids)
                or set(decisions[finding.finding_id].checked_evidence_ids) != set(refs)
            ):
                raise ValueError(
                    "Finding support, subject or permission graph mismatch."
                )
        if tuple(r.role for r in self.roles) != (
            "strategy_synthesizer",
            "evidence_reviewer",
        ):
            raise ValueError("Two independently dispatched roles are required.")
        expected_outputs = (
            fingerprint(self.synthesis.model_dump(mode="json")),
            fingerprint(self.review.model_dump(mode="json")),
        )
        if tuple(r.output_sha256 for r in self.roles) != expected_outputs:
            raise ValueError("Role output fingerprints differ.")
        eligible = tuple(e.evidence_id for e in self.bundle.evidence if e.model_allowed)
        if any(r.evidence_ids != eligible for r in self.roles):
            raise ValueError("Role evidence manifests differ.")
        visible = self.bundle.model_input()
        if tuple(r.input_sha256 for r in self.roles) != (
            fingerprint(visible),
            fingerprint({**visible, "draft": self.synthesis.model_dump(mode="json")}),
        ):
            raise ValueError("Role input fingerprints differ.")
        return self

    @property
    def accepted(self) -> tuple[StrategyFinding, ...]:
        decisions = {row.finding_id: row for row in self.review.decisions}
        return tuple(
            row
            for row in self.synthesis.findings
            if decisions[row.finding_id].status != "reject"
        )

    @property
    def executive(self) -> tuple[StrategyFinding, ...]:
        return tuple(
            row
            for row in self.accepted
            if row.finding_id in self.synthesis.executive_finding_ids
        )
