"""Render the same source-bound reviewed paragraphs as the saved web edition."""

from game_market_intel.publication.model import Publication, TextBlock
from game_market_intel.research_reports.reviewed_reading import ReviewedReading


def reviewed_publication(
    original: Publication, reading: ReviewedReading
) -> Publication:
    if (
        original.canonical_sha256 != reading.original_sha256
        or original.report_language != reading.language
    ):
        raise ValueError("PDF reading and original differ.")
    retained = {p.unit_id: p for p in reading.paragraphs}
    language = reading.language
    rationale, limits, counterevidence, empty_section = {
        "en": (
            "Rationale",
            "Limitations",
            "Counterevidence",
            "This edition has no reviewed paragraph in this section.",
        ),
        "zh-CN": (
            "依据",
            "局限",
            "相反证据",
            "此阅读版未收录本节的段落。",
        ),
        "zh-TW": (
            "依據",
            "限制",
            "相反證據",
            "此閱讀版未收錄本節的段落。",
        ),
    }[language]
    blocks: dict[str, list[TextBlock]] = {}
    referenced: set[str] = set()
    for paragraph in reading.paragraphs:
        section = blocks.setdefault(paragraph.section, [])
        refs = paragraph.supporting
        section.append(
            TextBlock(text=paragraph.text, label=paragraph.credit, references=refs)
        )
        for label, content in (
            (rationale, paragraph.rationale),
            (limits, paragraph.limitations),
        ):
            if content:
                section.append(TextBlock(text=content, label=label))
        if paragraph.opposing:
            section.append(
                TextBlock(text=counterevidence, references=paragraph.opposing)
            )
        referenced.update(refs + paragraph.opposing)
    claims = tuple(
        claim.model_copy(
            update={"section": retained[claim.key].section, "original_text": None}
        )
        for claim in original.claims
        if claim.key in retained
    )
    facts = tuple(
        fact.model_copy(
            update={
                "claims": tuple(c.key for c in claims if fact.key in c.facts),
                "translation_claims": (),
                "translation_reading": False,
            }
        )
        for fact in original.facts
        if fact.key in referenced
    )
    source_ids = {fact.source for fact in facts}
    sections = tuple(
        section.model_copy(
            update={
                "blocks": tuple(blocks.get(section.key, ())),
                "status": "available"
                if section.key in blocks
                else "insufficient_evidence",
                "reader_notes": (),
                "cited_base_gap": False,
                "limitation": None if section.key in blocks else empty_section,
            }
        )
        for section in original.sections
    )
    projected = original.model_copy(
        update={
            "sections": sections,
            "claims": claims,
            "facts": facts,
            "sources": tuple(
                source for source in original.sources if source.key in source_ids
            ),
            "metadata": (*original.metadata, ("Reviewed edition", original.title)),
            "highlights": (),
            "metrics": (),
            "critic_numbers": (),
            "outcomes": (),
            "translation_limitations": (),
            "reading_notes": (),
        }
    )
    return Publication.model_validate(projected.model_dump())
