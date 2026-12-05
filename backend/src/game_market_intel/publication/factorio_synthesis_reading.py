"""Bind the accepted Factorio passages to the facts of their original library report."""

from datetime import datetime

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as scope,
)
from game_market_intel.research_reports.quality_pair import remaining_editions
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.reviewed_reading import (
    FINDING_DETAILS,
    ReviewedParagraph,
    ReviewedReading,
)
from game_market_intel.research_reports.strategy_contract import StrategyEvidence

from .study_reading import StudyReading, project_reading


def library_paragraphs(
    original: JointReportExport, edition: StudyReading, evidence: Row
) -> tuple[ReviewedParagraph, ...]:
    facts = {fact.fact_id: fact for fact in original.report.structured_facts}
    sources = {record.source_id: record for record in original.report.source_records}
    aliases = {}
    for card in edition.evidence:
        key = card.key
        if key in facts:
            aliases[key] = key
            continue
        bound = StrategyEvidence.model_validate_json(encoded(evidence[key]))
        fact = facts[bound.original_fact_id]
        source = sources[fact.source_id]
        if (
            bound.original_sha256 != scope.SAMPLE.original
            or bound.subject_id != "subject-0"
            or bound.evidence_id != key
            or bound.source_id != f"s-0-{source.source_id}"
            or not (bound.web_allowed and bound.pdf_allowed)
            or bound.statement != fact.statement
            or bound.locator != fact.locator
            or bound.source_url != source.canonical_url
            or bound.attribution != source.attribution
            or bound.retrieved_at != source.retrieved_at
        ):
            raise ValueError("Finding citation differs from the saved source.")
        aliases[key] = fact.fact_id

    locale = LANGUAGES.index(edition.language)
    fields = {labels[locale]: key for key, labels in FINDING_DETAILS.items()}
    rows = []
    for section in edition.sections:
        for p in section.paragraphs:
            details = {fields[d.label]: d.text for d in p.details}
            if len(details) != len(p.details):
                raise ValueError("Repeated finding detail in the saved edition.")
            rows.append(
                ReviewedParagraph(
                    unit_id=p.unit_id,
                    section=section.key,
                    text=p.text,
                    credit=p.credit,
                    supporting=tuple(aliases[ref] for ref in p.supporting),
                    opposing=tuple(aliases[ref] for ref in p.opposing),
                    **details,
                )
            )
    return tuple(rows)


def edition(
    canonical: bytes,
    language: ReportLanguage,
    editions: Row,
    proof: Row,
    units: Row,
    evidence: Row,
    selected: Row,
    decisions: Row,
    review_hash: str,
    *,
    now: datetime,
) -> ReviewedReading:
    original = JointReportExport.model_validate_json(canonical, strict=True)
    root = canonical_sha256(
        [
            remaining_editions.ROOT,
            scope.SAMPLE.original,
            [list(receipt) for receipt in scope.RECEIPTS.values()],
        ]
    )

    def project(all_editions: Row, all_proof: Row, edition_root: str) -> StudyReading:
        return project_reading(
            original,
            scope.SAMPLE.original,
            "candidate",
            language,
            all_editions,
            all_proof,
            units,
            evidence,
            study_root=edition_root,
        )

    first = project(editions, proof, root)
    if (
        original.report.report_id != scope.REPORT
        or first.edition_sha256 != scope.FIRST_EDITION[language]
        or selected.keys() != scope.TARGETS.keys()
        or decisions.keys() != selected.keys()
    ):
        raise ValueError("Different Factorio first edition or final scope.")
    prior = editions["candidate"][language]
    final = proof["final"][language]
    if prior.keys() & selected.keys():
        raise ValueError("A proposed addition already has a reader-visible paragraph.")
    for key, unit in selected.items():
        if decisions[key]["action"] != "accept" or any(
            unit[field] != units[key][field]
            for field in ("support", "contrary", "section")
        ):
            raise ValueError("The language final has not accepted both cited analyses.")
    new_final = {
        **final,
        "locations": {
            **final["locations"],
            **{
                k: {"action": "retain", "section": u["section"]}
                for k, u in selected.items()
            },
        },
        "decisions": {**final["decisions"], **decisions},
    }
    revised = project(
        {
            **editions,
            "candidate": {**editions["candidate"], language: {**prior, **selected}},
        },
        {**proof, "final": {**proof["final"], language: new_final}},
        canonical_sha256([scope.ROOT, first.edition_sha256, review_hash]),
    )
    previous = library_paragraphs(original, first, evidence)
    rows = library_paragraphs(original, revised, evidence)
    if (
        len(previous) != 31
        or tuple(p for p in rows if p.unit_id not in selected) != previous
    ):
        raise ValueError(
            "The revised reading changed an existing paragraph or citation."
        )
    reading = ReviewedReading(
        version="reviewed-reading-v1",
        language=language,
        original_sha256=scope.SAMPLE.original,
        edition_sha256=revised.edition_sha256,
        review_sha256=review_hash,
        paragraphs=rows,
    )
    reading.check_original(canonical, language, now=now)
    return reading
