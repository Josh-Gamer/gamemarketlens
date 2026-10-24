"""Per-finding validation for the numeric-reference generation protocol.

Identity and permission failures stay global. Invalid wording with a known unit
identity is isolated; independently valid findings and summary links survive.
This boundary is pure: it cannot dispatch, retry, charge, save or publish.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_contract import (
    FindingContent,
    Hash,
    Key,
    StrategyBundle,
    Text,
    fingerprint,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_numeric_facts import (
    LANGUAGES,
    NumericCatalog,
    NumericLanguage,
    NumericTemplate,
    NumericWordingProof,
)
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
from game_market_intel.sources.itad_projection import Closed

_WORD_FIELDS = (
    "text",
    "rationale",
    "limitations",
    "condition",
    "validation_metric",
    "stop_condition",
)
type ExclusionReason = Literal[
    "numeric_wording_invalid",
    "finding_content_invalid",
    "summary_reference_invalid",
    "review_wording_invalid",
    "review_missing",
    "review_incomplete",
    "review_rejected",
    "review_limitations_invalid",
]


class BoundWording(Closed):
    en: Text
    zh_cn: Text
    zh_tw: Text
    numeric_facts: NumericCatalog
    proof: NumericWordingProof

    def read(self, language: NumericLanguage) -> str:
        return (self.en, self.zh_cn, self.zh_tw)[LANGUAGES.index(language)]

    @model_validator(mode="after")
    def exact_render(self) -> Self:
        self.proof.validate_rendered(
            self.numeric_facts,
            {language: self.read(language) for language in LANGUAGES},
        )
        return self

    def require_catalog(self, catalog: NumericCatalog) -> None:
        if self.numeric_facts.version != catalog.version:
            raise ValueError("Wording catalog version differs from retained authority.")
        known = {row.reference: row for row in catalog.facts}
        if any(known.get(row.reference) != row for row in self.numeric_facts.facts):
            raise ValueError(
                "Wording facts differ from the retained numeric authority."
            )
        names = {row.reference: row for row in catalog.subject_names}
        if any(
            names.get(row.reference) != row for row in self.numeric_facts.subject_names
        ):
            raise ValueError("Wording name differs from its verified identity.")


def bind_wording(template: NumericTemplate, catalog: NumericCatalog) -> BoundWording:
    references = set(template.references("en"))
    selected = NumericCatalog(
        version=catalog.version,
        facts=tuple(row for row in catalog.facts if row.reference in references),
        subject_names=tuple(
            row for row in catalog.subject_names if row.reference in references
        ),
    )
    proof = NumericWordingProof.bind(template, selected)
    return BoundWording(
        en=template.render(selected, "en"),
        zh_cn=template.render(selected, "zh-CN"),
        zh_tw=template.render(selected, "zh-TW"),
        numeric_facts=selected,
        proof=proof,
    )


class DraftFinding(FindingContent[NumericTemplate]):
    """Bounded proposals are not releases; content rules run per unit below."""

    supports: tuple[Key, ...] = Field(
        max_length=12,
        description=FindingContent.model_fields["supports"].description,
    )

    @model_validator(mode="after")
    def actionable(self) -> Self:
        # BoundFinding retains the original actionable/reference checks.
        # Delaying them isolates a broken recommendation without publishing it.
        return self


class BoundFinding(FindingContent[BoundWording]):
    """Only exact numeric expansions enter the independently reviewed draft."""


class DraftSynthesis(Closed):
    findings: tuple[DraftFinding, ...] = Field(min_length=1, max_length=16)
    executive_finding_ids: tuple[Key, ...] = Field(min_length=1, max_length=3)


class UnitExclusion(Closed):
    unit_id: Key | None
    reason: ExclusionReason
    input_sha256: Hash


class PreparedSynthesis(Closed):
    findings: tuple[BoundFinding, ...] = Field(max_length=16)
    executive_finding_ids: tuple[Key, ...] = Field(max_length=3)
    # At most sixteen excluded findings plus three dangling summary references.
    excluded: tuple[UnitExclusion, ...] = Field(max_length=19)
    provider_output_sha256: Hash

    @model_validator(mode="after")
    def exact_partition(self) -> Self:
        ids = {row.finding_id for row in self.findings}
        excluded = {row.unit_id for row in self.excluded}
        summary = {
            row.unit_id
            for row in self.excluded
            if row.reason == "summary_reference_invalid"
        }
        if (
            len(ids) != len(self.findings)
            or len(excluded) != len(self.excluded)
            or None in excluded
            or any(
                row.reason
                not in {
                    "numeric_wording_invalid",
                    "finding_content_invalid",
                    "summary_reference_invalid",
                }
                for row in self.excluded
            )
            or ids & excluded
            or len(summary) + len(self.executive_finding_ids) > 3
            or any(
                row.input_sha256 != fingerprint({"executive_finding_id": row.unit_id})
                for row in self.excluded
                if row.reason == "summary_reference_invalid"
            )
            or not 1 <= len(ids) + len(excluded - summary) <= 16
            or not set(self.executive_finding_ids) <= ids
            or len(set(self.executive_finding_ids)) != len(self.executive_finding_ids)
        ):
            raise ValueError("Prepared synthesis has an invalid unit partition.")
        return self

    @property
    def partial(self) -> bool:
        return bool(self.excluded)


def _require_graph(
    draft: DraftSynthesis | PreparedSynthesis,
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    allow_dangling_summary: bool = False,
) -> None:
    evidence = {row.evidence_id: row for row in bundle.evidence}
    subjects = {row.subject_id for row in bundle.scope.subjects}
    ids = {row.finding_id for row in draft.findings}
    if len(ids) != len(draft.findings) or (
        not allow_dangling_summary and not set(draft.executive_finding_ids) <= ids
    ):
        raise ValueError("Synthesis identity or summary reference mismatch.")
    if len(set(draft.executive_finding_ids)) != len(draft.executive_finding_ids):
        raise ValueError("Duplicate summary identity.")
    for row in draft.findings:
        refs = set((*row.supports, *row.counterevidence))
        if (
            not set(row.subject_ids) <= subjects
            or not refs <= evidence.keys()
            or any(not evidence[key].model_allowed for key in refs)
            or not {evidence[key].subject_id for key in refs} <= set(row.subject_ids)
        ):
            raise ValueError("Synthesis subject or source permission mismatch.")


def _require_numeric_scope(row: DraftFinding, catalog: NumericCatalog) -> None:
    known = {fact.reference: fact for fact in catalog.facts}
    names = {row.reference: row for row in catalog.subject_names}
    for name in _WORD_FIELDS:
        value: NumericTemplate | None = getattr(row, name)
        if value is None:
            continue
        for language in LANGUAGES:
            try:
                refs = value.references(language)
            except ValueError:
                continue  # Isolated below; do not publish this wording.
            for reference in refs:
                subject_name = names.get(reference)
                if (
                    subject_name is not None
                    and subject_name.subject_id not in row.subject_ids
                ):
                    raise ValueError("Subject name is outside the finding's authority.")
                fact = known.get(reference)
                if fact is not None and (
                    fact.subject_id not in row.subject_ids
                    or fact.evidence_id not in (*row.supports, *row.counterevidence)
                ):
                    raise ValueError("Numeric fact is outside the finding's authority.")


def prepare_synthesis(
    draft: DraftSynthesis,
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    now: datetime,
) -> PreparedSynthesis:
    draft = DraftSynthesis.model_validate_json(draft.model_dump_json())
    catalog = build_numeric_catalog(bundle, now=now)
    # A dangling summary link authorizes no finding, evidence or subject.
    # Discard only that link; ambiguous finding identities and authority stay fatal.
    _require_graph(draft, bundle, allow_dangling_summary=True)
    for row in draft.findings:
        _require_numeric_scope(row, catalog)
    accepted: list[BoundFinding] = []
    known_ids = {row.finding_id for row in draft.findings}
    excluded = [
        UnitExclusion(
            unit_id=key,
            reason="summary_reference_invalid",
            input_sha256=fingerprint({"executive_finding_id": key}),
        )
        for key in draft.executive_finding_ids
        if key not in known_ids
    ]
    for row in draft.findings:
        data = row.model_dump()
        numeric_ready = False
        try:
            for name in _WORD_FIELDS:
                word: NumericTemplate | None = getattr(row, name)
                data[name] = (
                    None if word is None else bind_wording(word, catalog).model_dump()
                )
            numeric_ready = True
            accepted.append(BoundFinding.model_validate(data))
        except ValueError:
            excluded.append(
                UnitExclusion(
                    unit_id=row.finding_id,
                    reason="finding_content_invalid"
                    if numeric_ready
                    else "numeric_wording_invalid",
                    input_sha256=fingerprint(row.model_dump(mode="json")),
                )
            )
    valid_ids = {row.finding_id for row in accepted}
    return PreparedSynthesis(
        findings=tuple(accepted),
        executive_finding_ids=tuple(
            key for key in draft.executive_finding_ids if key in valid_ids
        ),
        excluded=tuple(excluded),
        provider_output_sha256=fingerprint(draft.model_dump(mode="json")),
    )


class DraftDecision(Closed):
    finding_id: Key
    status: Literal["supported", "reject", "limited"]
    reason: NumericTemplate
    checked_evidence_ids: tuple[Key, ...] = Field(max_length=24)


class DraftReview(Closed):
    decisions: tuple[DraftDecision, ...] = Field(min_length=1, max_length=16)
    limitations: NumericTemplate


class BoundDecision(Closed):
    finding_id: Key
    status: Literal["supported", "limited"]
    reason: BoundWording
    checked_evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=24)


class PreparedReview(Closed):
    decisions: tuple[BoundDecision, ...] = Field(max_length=16)
    limitations: BoundWording | None
    excluded: tuple[UnitExclusion, ...] = Field(max_length=17)
    executive_finding_ids: tuple[Key, ...] = Field(max_length=3)
    provider_output_sha256: Hash
    synthesis_output_sha256: Hash
    upstream_partial: bool

    @model_validator(mode="after")
    def exact_partition(self) -> Self:
        ids = {row.finding_id for row in self.decisions}
        omitted = {row.unit_id for row in self.excluded}
        if (
            len(ids) != len(self.decisions)
            or len(omitted) != len(self.excluded)
            or ids & omitted
            or len(ids) + len(omitted - {None}) > 16
            or not set(self.executive_finding_ids) <= ids
            or len(set(self.executive_finding_ids)) != len(self.executive_finding_ids)
            or (self.limitations is None) != (None in omitted)
            or any(
                (row.unit_id is None) != (row.reason == "review_limitations_invalid")
                or row.reason
                in {
                    "numeric_wording_invalid",
                    "finding_content_invalid",
                    "summary_reference_invalid",
                }
                for row in self.excluded
            )
        ):
            raise ValueError("Prepared review has an invalid unit partition.")
        return self

    @property
    def partial(self) -> bool:
        return self.upstream_partial or bool(self.excluded)


def prepare_review(
    review: DraftReview,
    synthesis: PreparedSynthesis,
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    now: datetime,
) -> PreparedReview:
    review = DraftReview.model_validate_json(review.model_dump_json())
    synthesis = PreparedSynthesis.model_validate_json(synthesis.model_dump_json())
    catalog = build_numeric_catalog(bundle, now=now)
    _require_graph(synthesis, bundle)
    findings = {row.finding_id: row for row in synthesis.findings}
    evidence = {row.evidence_id: row for row in bundle.evidence if row.model_allowed}
    decisions = {row.finding_id: row for row in review.decisions}
    if (
        len(decisions) != len(review.decisions)
        or not decisions.keys() <= findings.keys()
    ):
        raise ValueError("Review identity mismatch.")
    for decision in review.decisions:
        if (
            len(set(decision.checked_evidence_ids))
            != len(decision.checked_evidence_ids)
            or not set(decision.checked_evidence_ids) <= evidence.keys()
        ):
            raise ValueError("Review source permission mismatch.")
    # The reviewer cannot turn a forged prepared draft into a release authority.
    for finding in synthesis.findings:
        for name in _WORD_FIELDS:
            word: BoundWording | None = getattr(finding, name)
            if word is not None:
                word.require_catalog(catalog)
                if any(
                    fact.evidence_id
                    not in (*finding.supports, *finding.counterevidence)
                    or fact.subject_id not in finding.subject_ids
                    for fact in word.numeric_facts.facts
                ) or any(
                    name.subject_id not in finding.subject_ids
                    for name in word.numeric_facts.subject_names
                ):
                    raise ValueError("Prepared wording exceeds its source authority.")
    accepted: list[BoundDecision] = []
    excluded: list[UnitExclusion] = []
    for finding in synthesis.findings:
        row = decisions.get(finding.finding_id)
        reason: ExclusionReason | None = None
        bound = None
        if row is None:
            reason = "review_missing"
        elif set(row.checked_evidence_ids) != set(
            (*finding.supports, *finding.counterevidence)
        ):
            reason = "review_incomplete"
        elif row.status == "reject":
            reason = "review_rejected"
        else:
            try:
                bound = bind_wording(row.reason, catalog)
            except ValueError:
                reason = "review_wording_invalid"
        if reason is not None:
            excluded.append(
                UnitExclusion(
                    unit_id=finding.finding_id,
                    reason=reason,
                    input_sha256=fingerprint(
                        None if row is None else row.model_dump(mode="json")
                    ),
                )
            )
        else:
            assert row is not None and bound is not None and row.status != "reject"
            if any(
                fact.evidence_id not in row.checked_evidence_ids
                or fact.subject_id not in finding.subject_ids
                for fact in bound.numeric_facts.facts
            ) or any(
                name.subject_id not in finding.subject_ids
                for name in bound.numeric_facts.subject_names
            ):
                raise ValueError(
                    "Review numeric fact is outside the finding's authority."
                )
            accepted.append(
                BoundDecision(
                    finding_id=row.finding_id,
                    status=row.status,
                    reason=bound,
                    checked_evidence_ids=row.checked_evidence_ids,
                )
            )
    try:
        limitations = bind_wording(review.limitations, catalog)
    except ValueError:
        limitations = None
        excluded.append(
            UnitExclusion(
                unit_id=None,
                reason="review_limitations_invalid",
                input_sha256=fingerprint(review.limitations.model_dump(mode="json")),
            )
        )
    valid_ids = {row.finding_id for row in accepted}
    return PreparedReview(
        decisions=tuple(accepted),
        limitations=limitations,
        excluded=tuple(excluded),
        executive_finding_ids=tuple(
            key for key in synthesis.executive_finding_ids if key in valid_ids
        ),
        provider_output_sha256=fingerprint(review.model_dump(mode="json")),
        synthesis_output_sha256=fingerprint(synthesis.model_dump(mode="json")),
        upstream_partial=synthesis.partial,
    )


def validate_prepared(
    synthesis: PreparedSynthesis,
    review: PreparedReview,
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    now: datetime,
) -> None:
    """Rebind saved units, source permissions, review closure and partial state.

    Stored provider hashes identify the received outputs; they are not evidence
    that a fact is true. Every released numeric expansion is recomputed here.
    """
    synthesis = PreparedSynthesis.model_validate_json(synthesis.model_dump_json())
    review = PreparedReview.model_validate_json(review.model_dump_json())
    catalog = build_numeric_catalog(bundle, now=now)
    _require_graph(synthesis, bundle)
    findings = {row.finding_id: row for row in synthesis.findings}
    accepted = {row.finding_id: row for row in review.decisions}
    omitted = {row.unit_id for row in review.excluded if row.unit_id is not None}
    if (
        accepted.keys() | omitted != findings.keys()
        or review.upstream_partial != synthesis.partial
        or review.synthesis_output_sha256
        != fingerprint(synthesis.model_dump(mode="json"))
        or review.executive_finding_ids
        != tuple(key for key in synthesis.executive_finding_ids if key in accepted)
    ):
        raise ValueError("Prepared review differs from its exact synthesis.")

    for finding in findings.values():
        references = set((*finding.supports, *finding.counterevidence))
        words = [
            value
            for name in _WORD_FIELDS
            if (value := getattr(finding, name)) is not None
        ]
        decision = accepted.get(finding.finding_id)
        if decision is not None:
            if (
                len(set(decision.checked_evidence_ids))
                != len(decision.checked_evidence_ids)
                or set(decision.checked_evidence_ids) != references
            ):
                raise ValueError("Prepared review evidence closure mismatch.")
            words.append(decision.reason)
        for word in words:
            word.require_catalog(catalog)
            if any(
                fact.evidence_id not in references
                or fact.subject_id not in finding.subject_ids
                for fact in word.numeric_facts.facts
            ) or any(
                name.subject_id not in finding.subject_ids
                for name in word.numeric_facts.subject_names
            ):
                raise ValueError("Prepared numeric wording exceeds finding authority.")
    if review.limitations is not None:
        review.limitations.require_catalog(catalog)
