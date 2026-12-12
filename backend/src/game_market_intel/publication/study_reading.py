"""One receipt-backed reading shared by a trial's browser and PDF projections."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from hashlib import sha256
from typing import Literal

from pydantic import Field

from game_market_intel.public_links import public_link
from game_market_intel.publication.commercial_layout import words
from game_market_intel.publication.copy import chapter_title
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.model import (
    Publication,
    PublicationFact,
    PublicationSection,
    PublicationSource,
    TextBlock,
)
from game_market_intel.publication.reader import reader_text
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    passage_vote,
    reading_coverage,
    saved_game_credit,
)
from game_market_intel.research_reports.quality_pair.cohort_estimates import (
    exact_estimate_text,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.saved_estimate import REFERENCES
from game_market_intel.research_reports.quality_pair.valley_review_manifest import ROOT
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.reviewed_reading import FINDING_DETAILS
from game_market_intel.research_reports.strategy_contract import StrategyEvidence
from game_market_intel.sources.itad_projection import Closed

StudyArm = Literal["baseline", "candidate"]
_LABELS = FINDING_DETAILS
_PRIORITY = {
    "high": ("High", "高", "高"),
    "medium": ("Medium", "中", "中"),
    "low": ("Low", "低", "低"),
}


class Detail(Closed):
    label: str
    text: str = Field(min_length=1, max_length=12000)


class Paragraph(Closed):
    unit_id: str
    text: str = Field(min_length=1, max_length=12000)
    credit: str = Field(max_length=300)
    details: tuple[Detail, ...]
    supporting: tuple[str, ...] = Field(min_length=1, max_length=32)
    opposing: tuple[str, ...] = Field(max_length=32)


class Section(Closed):
    key: str
    title: str
    paragraphs: tuple[Paragraph, ...]


class Evidence(Closed):
    key: str
    source_id: str
    source_name: str
    source_url: str
    text: str = Field(min_length=1, max_length=12000)
    locator: str
    retrieved_at: str
    qualifications: tuple[str, ...]


class StudyReading(Closed):
    report_id: str
    game_title: str
    arm: StudyArm
    language: ReportLanguage
    edition_sha256: str
    sections: tuple[Section, ...]
    evidence: tuple[Evidence, ...]


def _paragraph(
    key: str, unit: Row, wording: object, credit: str, lang: ReportLanguage
) -> Paragraph:
    fields = {"text": wording} if isinstance(wording, str) else wording
    if not isinstance(fields, dict) or fields.keys() - {"text", *_LABELS}:
        raise ValueError("Unrecognized reading fields.")
    details = []
    for name, labels in _LABELS.items():
        value = fields.get(name)
        if value is not None:
            if name == "priority" and value in _PRIORITY:
                value = words(lang, *_PRIORITY[value])
            details.append(Detail(label=words(lang, *labels), text=value))
    refs = unit["support"] + unit["contrary"]
    if len(set(refs)) != len(refs):
        raise ValueError("Evidence roles overlap or repeat.")
    return Paragraph(
        unit_id=key,
        text=fields["text"],
        credit=credit,
        details=tuple(details),
        supporting=tuple(unit["support"]),
        opposing=tuple(unit["contrary"]),
    )


def _paragraphs(
    original: JointReportExport,
    arm: StudyArm,
    language: ReportLanguage,
    editions: Row,
    proof: Row,
    units: Row,
    evidence: Row,
) -> Iterable[tuple[str, Paragraph]]:
    if arm == "baseline":
        claims = {claim.claim_id: claim for claim in original.report.report_claims}
        base = editions[arm][language]
        if base["language"] != language:
            raise ValueError("Wrong baseline language.")
        for reading in base["units"]:
            key = reading["unit_id"]
            unit = units[key]
            refs = reading["fact_ids"]
            claim = claims.get(key)
            if refs != unit["support"] + unit["contrary"] or (
                claim is not None and tuple(refs) != claim.fact_ids
            ):
                raise ValueError("Baseline evidence binding differs.")
            if reading["reading"] is not None:
                yield (
                    claim.section_id if claim is not None else unit["section"],
                    _paragraph(
                        key,
                        unit,
                        reading["reading"],
                        reading.get("reader_visible_source_credit", ""),
                        language,
                    ),
                )
        return
    if "review_progress" in editions:
        raise ValueError("A language review is still in progress.")
    published = editions[arm][language]
    final = proof["final"][language]
    locations = final["locations"]
    reviewed = final.get("reviewed_sha256")
    if "checklist" in proof or "coverage" in final:
        inventory = reading_coverage.checklist(
            units, saved_game_credit.critic_review_evidence(original, evidence)
        )
        if inventory != proof.get("checklist") or final.get(
            "coverage"
        ) != reading_coverage.reconcile(inventory, published, final):
            raise ValueError("Rendered edition differs from its content checklist.")
    passage_vote.check_duplicate_destinations(units, published, locations)
    if units.keys() != locations.keys() or published.keys() != {
        k for k, row in locations.items() if row["action"] == "retain"
    }:
        raise ValueError("Final reading and accepted sections differ.")
    for key, unit in published.items():
        vote = final["decisions"][key]
        source = units[key]
        if "feedback_placement_sha256" in vote and not (
            saved_game_credit.can_review_feedback_placement(
                original,
                source,
                evidence,
                language,
                unit.get("reader_visible_source_credit"),
                revised_wording=unit["draft"]
                if key in final.get("repair", {}).get("accepted", ())
                else None,
            )
        ):
            raise ValueError("Feedback placement lacks its original source or credit.")
        if reviewed is not None:
            if reviewed.get(key) != passage_vote.duplicate_reading_digest(unit):
                raise ValueError("Paragraph differs from the reviewed reading.")
        if (
            key != unit["unit_id"]
            or locations[key]["section"] != unit["section"]
            or vote["action"] != "accept"
            or set(vote["evidence_ids"]) != set(unit["support"] + unit["contrary"])
            or passage_vote.accepted_section(source, unit, vote) != unit["section"]
            or any(source[field] != unit[field] for field in ("support", "contrary"))
        ):
            raise ValueError("Final decision and printed paragraph differ.")
        yield (
            unit["section"],
            _paragraph(
                key,
                unit,
                unit["draft"],
                unit.get("reader_visible_source_credit", ""),
                language,
            ),
        )


def _evidence(
    original: JointReportExport,
    refs: Iterable[str],
    evidence: Row,
    language: ReportLanguage,
) -> tuple[Evidence, ...]:
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    result = []
    for key in dict.fromkeys(refs):
        row = evidence[key]
        if key in facts:
            fact = facts[key]
            src = sources[fact.source_id]
            fields = fact.model_dump(
                mode="json",
                include={
                    "stream",
                    "kind",
                    "statement",
                    "source_id",
                    "locator",
                    "section_id",
                    "language",
                    "polarity",
                },
            )
            at = src.model_dump(mode="json")["retrieved_at"]
            if row != {
                **fields,
                "url": src.canonical_url,
                "attribution": src.attribution,
                "retrieved_at": at,
            }:
                raise ValueError("Evidence differs from the saved fact or source.")
            item = Evidence(
                key=key,
                source_id=src.source_id,
                source_name=src.attribution,
                source_url=public_link(src.canonical_url),
                retrieved_at=at,
                locator=fact.locator,
                text=reader_text(original, fact, exact=True, technical_fields=False),
                qualifications=tuple(
                    x for x in (fact.kind, fact.language, fact.polarity) if x
                ),
            )
        else:
            bound = StrategyEvidence.model_validate_json(encoded(row))
            if bound.evidence_id != key or not (
                bound.web_allowed and bound.pdf_allowed
            ):
                raise ValueError(
                    "Supplemental evidence has no matching dual-channel grant."
                )
            item = Evidence(
                key=key,
                source_id=bound.source_id,
                source_name=bound.attribution,
                source_url=public_link(bound.source_url),
                retrieved_at=bound.model_dump(mode="json")["retrieved_at"],
                locator=bound.locator,
                text=exact_estimate_text(bound, language)
                if key in REFERENCES
                else bound.statement,
                qualifications=(bound.nature, bound.time_basis),
            )
        result.append(item)
    return tuple(result)


def project_reading(
    original: JointReportExport,
    original_sha256: str,
    arm: StudyArm,
    language: ReportLanguage,
    editions: Row,
    proof: Row,
    units: Row,
    evidence: Row,
    *,
    study_root: str = ROOT,
) -> StudyReading:
    sections: dict[str, list[Paragraph]] = {
        s.section_id: [] for s in original.report.sections
    }
    seen: set[str] = set()
    refs: list[str] = []
    for section, row in _paragraphs(
        original, arm, language, editions, proof, units, evidence
    ):
        if row.unit_id in seen or len(seen) >= 64:
            raise ValueError("Repeated or excessive paragraph count.")
        seen.add(row.unit_id)
        sections[section].append(row)
        refs.extend((*row.supporting, *row.opposing))
    chapters = tuple(
        Section(
            key=s.section_id,
            title=chapter_title(language, s.section_id, s.title),
            paragraphs=tuple(sections[s.section_id]),
        )
        for s in original.report.sections
    )
    sources = _evidence(original, refs, evidence, language)
    digest = canonical_sha256(
        [
            study_root,
            original_sha256,
            arm,
            language,
            [s.model_dump(mode="json") for s in chapters],
            [e.model_dump(mode="json") for e in sources],
        ]
    )
    return StudyReading(
        report_id=original.report.report_id,
        game_title=original.report.research_object.title,
        arm=arm,
        language=language,
        edition_sha256=digest,
        sections=chapters,
        evidence=sources,
    )


def as_publication(
    canonical: bytes, original: JointReportExport, reading: StudyReading, at: datetime
) -> Publication:
    r = original.report
    if (
        r.report_id != reading.report_id
        or r.research_object.title != reading.game_title
    ):
        raise ValueError("Reading belongs to another original.")
    language = reading.language
    sections = []
    for section in reading.sections:
        blocks = []
        for p in section.paragraphs:
            blocks.append(
                TextBlock(text=p.text, label=p.credit, references=p.supporting)
            )
            blocks.extend(TextBlock(text=d.text, label=d.label) for d in p.details)
            if p.opposing:
                blocks.append(
                    TextBlock(
                        text=words(language, "Counterevidence", "相反证据", "相反證據"),
                        references=p.opposing,
                    )
                )
        if (
            section.key == "executive_summary"
            and not blocks
            and any(other.paragraphs for other in reading.sections)
        ):
            sections.append(
                PublicationSection(
                    key=section.key,
                    title=words(language, "Reading guide", "阅读指引", "閱讀指引"),
                    blocks=(),
                    status="chapter_guide",
                    limitation=None,
                )
            )
            continue
        sections.append(
            PublicationSection(
                key=section.key,
                title=section.title,
                blocks=tuple(blocks),
                status="available" if blocks else "insufficient_evidence",
                limitation=None
                if blocks
                else words(
                    language,
                    "No passage in this edition.",
                    "本版此章未收录正文。",
                    "本版此章未收錄正文。",
                ),
            )
        )
    sources: dict[str, PublicationSource] = {}
    facts = []
    for item in reading.evidence:
        src = PublicationSource(
            key=item.source_id,
            attribution=item.source_name,
            url=item.source_url,
            retrieved_at=reader_timestamp(item.retrieved_at),
            scope="",
        )
        if sources.setdefault(src.key, src) != src:
            raise ValueError("Conflicting saved source details.")
        facts.append(
            PublicationFact(
                key=item.key,
                source=src.key,
                locator=item.locator,
                text=item.text,
                qualifications=" / ".join(item.qualifications),
                claims=(),
            )
        )
    scope = (
        words(language, "Five-stage edition", "五阶段阅读版", "五階段閱讀版")
        if reading.arm == "baseline"
        else words(language, "Six-stage edition", "六阶段阅读版", "六階段閱讀版")
    )
    return Publication(
        title=reading.game_title,
        report_id=reading.report_id,
        igdb_id=None,
        canonical_sha256=sha256(canonical).hexdigest(),
        report_language=language,
        generated_at=r.generated_at.isoformat(),
        exported_at=at.isoformat(),
        synthetic=r.provider_metadata.provider == "mock"
        or any(s.synthetic for s in r.source_records),
        coverage=original.coverage,
        scope=scope,
        metadata=(),
        highlights=(),
        metrics=(),
        claims=(),
        outcomes=(),
        sections=tuple(sections),
        facts=tuple(facts),
        sources=tuple(sources.values()),
    )
