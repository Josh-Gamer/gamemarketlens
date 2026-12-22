"""Closed publication model projected from strict joint originals."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import TYPE_CHECKING, Literal

from pydantic import Field, model_validator

if TYPE_CHECKING:
    from game_market_intel.research_reports.reviewed_reading import ReviewedReading

from game_market_intel.public_links import public_link as public_link
from game_market_intel.publication.appendix import validate_saved_evidence_url
from game_market_intel.publication.audience_layout import title as audience_title
from game_market_intel.publication.commercial import (
    AUDIENCE_CHAPTER,
    COMMERCIAL_CHAPTER,
    PublicationCommercial,
)
from game_market_intel.publication.commercial_layout import title as commercial_title
from game_market_intel.publication.copy import chapter_title, publication_text
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.publication.igdb_metadata import metadata_items as igdb_metadata
from game_market_intel.publication.news import PublicationNews
from game_market_intel.publication.notes import reader_notes
from game_market_intel.publication.reader import (
    critic_exact,
    critic_owner,
    critic_text,
    offer_owner,
    offer_text,
    reader_text,
    rounded,
    shown,
)
from game_market_intel.publication.reading_notes import (
    MAX_READING_NOTES,
    analysis_notes,
    translation_notes,
)
from game_market_intel.publication.source_copy import reason_label, stream_label
from game_market_intel.publication.steam_purchase import (
    purchase_catalog_note,
    purchase_offer_text,
    purchase_selection_text,
    purchase_text,
)
from game_market_intel.publication.text_budget import text_characters
from game_market_intel.publication.translation import validate_translation_navigation
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.edition_subjects import edition_base_note
from game_market_intel.research_reports.joint_contract import (
    JOINT_SECTIONS,
    NO_SECTION_CLAIMS,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    matching_language_units,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    missing_reader_translations,
)
from game_market_intel.research_reports.strategy_contract import StrategySubject
from game_market_intel.research_reports.strategy_presentation import (
    CompetitionPresentation,
    StrategyPresentation,
)
from game_market_intel.research_reports.strategy_semantic_presentation import (
    SemanticPresentation,
)
from game_market_intel.sources.itad_projection import Closed

TEMPLATE_VERSION: Literal["gamemarketlens-joint-a4-v44"] = "gamemarketlens-joint-a4-v44"
MAX_CANONICAL_BYTES = 1_048_576
MAX_PUBLICATION_CHARACTERS = 300_000
# Selected audience tables add bounded shared text; retained multilingual text
# keeps its existing independent ceiling. Legacy report limits are unchanged.
MAX_AUDIENCE_PUBLICATION_CHARACTERS = 400_000
MAX_RETAINED_PUBLICATION_CHARACTERS = 900_000
MAX_PAGES = 240
MAX_PDF_BYTES = 16_777_216


class PublicationLimit(RuntimeError):
    def __init__(self) -> None:
        super().__init__("This report exceeds the complete PDF publication limit.")


class TextBlock(Closed):
    text: str = Field(min_length=1, max_length=12_000)
    label: str = Field(default="", max_length=300)
    references: tuple[str, ...] = ()
    original_reference: str | None = None
    url: str | None = None
    supporting_detail: bool = False


class PublicationSection(Closed):
    key: str
    title: str
    status: str
    blocks: tuple[TextBlock, ...]
    limitation: str | None
    reader_notes: tuple[str, ...] = ()
    cited_base_gap: bool = False


class PublicationSource(Closed):
    key: str
    attribution: str
    url: str
    retrieved_at: str
    scope: str


class PublicationFact(Closed):
    key: str
    source: str
    locator: str
    text: str
    qualifications: str
    translation_claims: tuple[str, ...] = ()
    translation_reading: bool = False
    claims: tuple[str, ...]


class Metric(Closed):
    kind: Literal["critic", "price"]
    label: str
    value: str
    qualification: str


class PublicationClaim(Closed):
    key: str
    section: str
    classification: str
    original_text: str | None = Field(default=None, min_length=1, max_length=12_000)
    facts: tuple[str, ...]
    sources: tuple[str, ...]


class Publication(Closed):
    template_version: Literal[
        "gamemarketlens-joint-a4-v22",
        "gamemarketlens-joint-a4-v23",
        "gamemarketlens-joint-a4-v24",
        "gamemarketlens-joint-a4-v25",
        "gamemarketlens-joint-a4-v26",
        "gamemarketlens-joint-a4-v27",
        "gamemarketlens-joint-a4-v28",
        "gamemarketlens-joint-a4-v29",
        "gamemarketlens-joint-a4-v30",
        "gamemarketlens-joint-a4-v31",
        "gamemarketlens-joint-a4-v32",
        "gamemarketlens-joint-a4-v33",
        "gamemarketlens-joint-a4-v34",
        "gamemarketlens-joint-a4-v35",
        "gamemarketlens-joint-a4-v36",
        "gamemarketlens-joint-a4-v37",
        "gamemarketlens-joint-a4-v38",
        "gamemarketlens-joint-a4-v39",
        "gamemarketlens-joint-a4-v40",
        "gamemarketlens-joint-a4-v41",
        "gamemarketlens-joint-a4-v42",
        "gamemarketlens-joint-a4-v43",
        "gamemarketlens-joint-a4-v44",
    ] = TEMPLATE_VERSION
    strategy: (
        StrategyPresentation | CompetitionPresentation | SemanticPresentation | None
    ) = None
    news: PublicationNews | None = None
    event_review_not_run: bool = False
    commercial: PublicationCommercial | None = None
    claims: tuple[PublicationClaim, ...]
    title: str
    report_id: str
    saved_evidence_url: str | None = None
    igdb_id: int | None
    canonical_sha256: str
    report_language: ReportLanguage | None = None
    translation_limitations: tuple[str, ...] = ()
    reading_notes: tuple[tuple[str, str], ...] = Field(
        default=(), max_length=MAX_READING_NOTES
    )
    generated_at: str
    exported_at: str
    synthetic: bool
    coverage: str
    scope: str
    metadata: tuple[tuple[str, str], ...]
    highlights: tuple[TextBlock, ...]
    metrics: tuple[Metric, ...]
    critic_numbers: tuple[Decimal, ...] = Field(default=(), max_length=3)
    sections: tuple[PublicationSection, ...]
    sources: tuple[PublicationSource, ...]
    facts: tuple[PublicationFact, ...]
    outcomes: tuple[TextBlock, ...]

    @model_validator(mode="after")
    def complete_bounded_publication(self) -> Publication:
        expected_template = TEMPLATE_VERSION
        if self.saved_evidence_url is not None:
            validate_saved_evidence_url(self.saved_evidence_url, self.report_id)
        if self.template_version != expected_template:
            raise ValueError("Strategic publication template mismatch.")
        if self.strategy is not None:
            target = self.strategy.scope.subjects[0]
            if (
                not isinstance(target, StrategySubject)
                or target.original_report_id != self.report_id
                or target.original_sha256 != self.canonical_sha256
                or self.strategy.synthetic != self.synthetic
            ):
                raise ValueError("Strategic publication original mismatch.")
        if self.news is not None and (
            self.event_review_not_run
            or self.news.report_id != self.report_id
            or self.news.original_sha256 != self.canonical_sha256
        ):
            raise ValueError("News publication original mismatch.")
        if self.commercial is not None and (
            self.commercial.report_id != self.report_id
            or self.commercial.presentation.original_sha256 != self.canonical_sha256
        ):
            raise ValueError("Commercial publication original mismatch.")
        # Only one language is rendered; still bound all retained wording.
        selected_limit = (
            MAX_AUDIENCE_PUBLICATION_CHARACTERS
            if self.commercial is not None
            and self.commercial.presentation.audience is not None
            else MAX_PUBLICATION_CHARACTERS
        )
        if (
            text_characters(self, self.report_language or "en") > selected_limit
            or text_characters(self) > MAX_RETAINED_PUBLICATION_CHARACTERS
        ):
            raise PublicationLimit()
        expected_sections: list[str] = list(JOINT_SECTIONS)
        if self.commercial is not None:
            expected_sections.insert(2, COMMERCIAL_CHAPTER)
            if self.commercial.presentation.audience is not None:
                expected_sections.insert(3, AUDIENCE_CHAPTER)
        if tuple(s.key for s in self.sections) != tuple(expected_sections):
            raise ValueError("Publication chapters must match their retained content.")
        sources = {s.key for s in self.sources}
        facts = {f.key: f for f in self.facts}
        claims = {c.key: c for c in self.claims}
        sections = {s.key for s in self.sections}
        if (
            len(sources) != len(self.sources)
            or len(facts) != len(self.facts)
            or len(claims) != len(self.claims)
            or len(sources | facts.keys() | claims.keys())
            != len(sources) + len(facts) + len(claims)
        ):
            raise ValueError("Publication reference IDs must be unique.")
        for claim in self.claims:
            if (
                claim.section not in sections
                or not claim.facts
                or not set(claim.facts) <= facts.keys()
                or claim.sources
                != tuple(dict.fromkeys(facts[key].source for key in claim.facts))
            ):
                raise ValueError("Publication claim mapping is incomplete.")
        for fact in self.facts:
            expected = tuple(c.key for c in self.claims if fact.key in c.facts)
            if fact.source not in sources or fact.claims != expected:
                raise ValueError("Publication fact mapping is incomplete.")
        for source in self.sources:
            public_link(source.url)
        blocks = (
            *self.highlights,
            *self.outcomes,
            *(b for section in self.sections for b in section.blocks),
        )
        for block in blocks:
            if not set(block.references) <= sources | facts.keys() | claims.keys():
                raise ValueError("Publication contains an unknown reference.")
            if block.url:
                public_link(block.url)
        validate_translation_navigation(self)
        return self


def _money_label(amount: Decimal, currency: str) -> str:
    """Display only; strict source amounts and stored originals remain exact."""
    with localcontext() as context:
        context.prec = 40
        shown = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{currency} {shown:.2f}"


def _references(value: JointReportExport, *fact_ids: str) -> tuple[str, ...]:
    facts = {fact.fact_id: fact for fact in value.report.structured_facts}
    return tuple(
        dict.fromkeys(
            (
                *(
                    claim.claim_id
                    for claim in value.report.report_claims
                    if any(key in claim.fact_ids for key in fact_ids)
                ),
                *fact_ids,
                *(facts[key].source_id for key in fact_ids),
            )
        )
    )


def _critic_blocks(
    value: JointReportExport, translations: dict[str, str]
) -> list[TextBlock]:
    evidence = value.critic_evidence
    if evidence is None:
        return []
    p, selected = evidence.projection, evidence.selection
    language = value.reader_language or (
        value.presentation.language if value.presentation else None
    )
    critic_source = next(
        s.source_id for s in value.report.source_records if s.stream == "opencritic"
    )
    metric_ids = tuple(
        f.fact_id for f in value.report.structured_facts if f.kind == "critic_metric"
    )
    dates = sorted(row.published_date for row in p.reviews if row.published_date)
    sample_dates = ""
    if dates:
        period = str(dates[0]) if dates[0] == dates[-1] else f"{dates[0]} – {dates[-1]}"
        sample_dates = evidence_text(
            language,
            "review_dates",
            period=period,
            dated=str(len(dates)),
            total=str(len(p.reviews)),
        )
    elif p.reviews:
        sample_dates = evidence_text(language, "review_dates_unknown")
    result = [
        TextBlock(
            label=evidence_text(language, "critic_heading"),
            text=evidence_text(
                language,
                "critic_summary",
                top=rounded(p.top_critic_average, 2, language=language),
                all_average=rounded(p.all_numeric_review_average, 2, language=language),
                recommend=rounded(p.critics_recommend_percent, 2, language=language),
                all_count=shown(p.all_review_count, language=language),
                top_count=shown(p.top_critic_review_count, language=language),
            )
            + "\n"
            + evidence_text(language, "critic_attribution"),
            references=_references(value, *metric_ids) or (critic_source,),
        ),
        TextBlock(
            label=evidence_text(language, "sample_heading"),
            text=(sample_dates + "\n" if sample_dates else "")
            + evidence_text(
                language,
                "critic_sample",
                retrieved=reader_timestamp(p.retrieved_at),
                updated=reader_timestamp(p.provider_updated_at)
                if p.provider_updated_at is not None
                else evidence_text(language, "unknown"),
                returned=str(p.returned_review_count),
                retained=str(len(p.reviews)),
                excluded=str(p.excluded_review_count),
                platforms=", ".join(p.game_platforms or ())
                or evidence_text(language, "unknown"),
            )
            + (
                publication_text(
                    language, "Original saved note: see Sources & evidence."
                )
                if p.limitation and language in ("zh-CN", "zh-TW")
                else p.limitation or ""
            ),
            references=(critic_source,),
        ),
    ]
    entry_facts = {
        f.locator: f.fact_id
        for f in value.report.structured_facts
        if critic_owner(value, f) is not None
    }
    for i, row in enumerate(p.reviews):
        key = entry_facts.get(f"/reviews/{i}")
        band = evidence_text(
            language,
            "higher"
            if key in selected.high
            else "lower"
            if key in selected.low
            else "unselected",
        )
        result.append(
            TextBlock(
                label=row.outlet_name
                + " / "
                + evidence_text(language, "observation")
                + " / "
                + band,
                text=critic_text(
                    row,
                    eligible=key is not None,
                    translated_excerpt=translations.get(key) if key else None,
                    language=language,
                )
                + (
                    "\nExact retained source metadata: " + critic_exact(row)
                    if key is None and language in (None, "en")
                    else "\n"
                    + publication_text(
                        language, "Original saved note: see Sources & evidence."
                    )
                    if key is None
                    else ""
                ),
                references=_references(value, key) if key else (critic_source,),
                original_reference=key if key in translations else None,
                url=public_link(row.external_url),
                supporting_detail=key not in (*selected.high, *selected.low),
            )
        )
    # The saved opinion is rendered by its owned claim, with its original prefix.
    return result


def _steam_purchase_blocks(value: JointReportExport) -> list[TextBlock]:
    original = value.steam_purchase
    selection = value.descriptor.scope.purchase_selection
    language = value.reader_language or (
        value.presentation.language if value.presentation else None
    )
    result: list[TextBlock] = []
    if selection is not None:
        result.append(
            TextBlock(
                label=purchase_text("selected", language),
                text=purchase_selection_text(selection, language),
                url=public_link(selection.product.canonical_url),
            )
        )
        if original is None:
            result.append(
                TextBlock(text=purchase_text("selection_price_missing", language))
            )
    if original is None:
        return result
    result.append(
        TextBlock(
            label=purchase_text("catalog", language),
            text=purchase_catalog_note(original.catalog, language),
        )
    )
    facts = {
        f.locator: f.fact_id
        for f in value.report.structured_facts
        if f.kind == "steam_offer"
    }
    for index, offer in enumerate(original.catalog.offers):
        result.append(
            TextBlock(
                label=offer.title,
                text=purchase_offer_text(offer, language),
                references=_references(
                    value, facts[f"/purchase_options/offers/{index}"]
                ),
                url=public_link(offer.product.canonical_url),
            )
        )
    return result


def _price_blocks(value: JointReportExport) -> list[TextBlock]:
    p = value.pricing
    if p is None:
        return []
    language = value.reader_language or (
        value.presentation.language if value.presentation else None
    )
    result = [
        TextBlock(
            label=evidence_text(language, "price_heading"),
            text=evidence_text(
                language, "price_scope", retrieved=reader_timestamp(p.retrieved_at)
            ),
        )
    ]
    price_facts = {
        f.locator: f.fact_id
        for f in value.report.structured_facts
        if offer_owner(value, f) is not None
    }
    for i, offer in enumerate(p.offers):
        stale = p.retrieved_at - offer.timestamp > timedelta(days=7)
        result.append(
            TextBlock(
                label=offer.shop.name + " / " + evidence_text(language, "observation"),
                text=offer_text(offer, language=language)
                + "\n"
                + (evidence_text(language, "stale_offer") if stale else ""),
                references=_references(value, price_facts[f"/offers/{i}"]),
                url=public_link(offer.url),
            )
        )
    result.extend(
        TextBlock(
            label=evidence_text(language, "excluded_offer"),
            text=evidence_text(
                language,
                "shop_reason",
                shop=str(r.shop_id),
                reason=evidence_text(language, r.reason),
            ),
        )
        for r in p.omissions
    )
    return result


def _critic_appendix(value: JointReportExport) -> tuple[TextBlock, ...]:
    """Keep exact unselected metadata and source notes out of translated prose."""
    evidence = value.critic_evidence
    if not evidence or not value.presentation or value.presentation.language == "en":
        return ()
    source = next(
        s.source_id for s in value.report.source_records if s.stream == "opencritic"
    )
    owned = {
        fact.locator
        for fact in value.report.structured_facts
        if critic_owner(value, fact) is not None
    }
    result = [
        TextBlock(
            label=row.outlet_name + " / exact retained source metadata",
            text=critic_exact(row),
            references=(source,),
            url=public_link(row.external_url),
        )
        for i, row in enumerate(evidence.projection.reviews)
        if f"/reviews/{i}" not in owned
    ]
    if evidence.projection.limitation:
        result.append(
            TextBlock(
                label="OpenCritic / original saved limitation",
                text=evidence.projection.limitation,
                references=(source,),
            )
        )
    return tuple(result)


def from_joint(
    canonical: bytes,
    *,
    exported_at: datetime,
    presentation: JointReportPresentation | None = None,
    reader_language: ReportLanguage | None = None,
    reviewed: ReviewedReading | None = None,
    strategy: (
        StrategyPresentation | CompetitionPresentation | SemanticPresentation | None
    ) = None,
    news: PublicationNews | None = None,
    event_review_not_run: bool = False,
    commercial: PublicationCommercial | None = None,
    saved_evidence_url: str | None = None,
) -> Publication:
    if not 1 <= len(canonical) <= MAX_CANONICAL_BYTES:
        raise PublicationLimit()
    if exported_at.utcoffset() != timedelta(0):
        raise ValueError("PDF export time must be UTC.")
    value = JointReportExport.model_validate_json(canonical, strict=True)
    if reviewed is not None:
        if any(
            item is not None
            for item in (presentation, reader_language, strategy, news, commercial)
        ):
            raise ValueError("Conflicting publication versions.")
        reviewed.check_original(canonical, reviewed.language, now=exported_at)
    if presentation is not None:
        if value.presentation is not None:
            raise ValueError("Canonical report already has a presentation.")
        if reader_language is not None and reader_language != presentation.language:
            raise ValueError("PDF language differs from its saved presentation.")
        value = JointReportExport.model_validate_json(
            value.model_copy(
                update={
                    "presentation": presentation,
                    "reader_language": presentation.language,
                }
            ).model_dump_json()
        )
    elif reader_language is not None:
        value = JointReportExport.model_validate_json(
            value.model_copy(
                update={"reader_language": reader_language}
            ).model_dump_json()
        )
    r = value.report
    language = value.reader_language or (
        value.presentation.language if value.presentation else None
    )
    if reviewed is not None:
        language = reviewed.language
    facts = {f.fact_id: f for f in r.structured_facts}
    claims = {c.claim_id: c for c in r.report_claims}
    # Exact application-owned metadata templates use deterministic field labels.
    # Saved translations and canonical evidence remain untouched; these displayed
    # fields must not be mislabelled as AI translation or reopen a provider request.
    metadata_units = {
        f.fact_id for f in r.structured_facts if igdb_metadata(value, f) is not None
    }
    same_language = (
        matching_language_units(value, language) if language else frozenset()
    )
    translations = (
        {
            row.unit_id: row.text
            for row in value.presentation.translations
            if row.unit_id not in metadata_units and row.unit_id not in same_language
        }
        if value.presentation
        else {}
    )
    blocks: dict[str, TextBlock] = {}
    for claim in r.report_claims:
        # Integrity has already bound observations to their exact typed originals.
        text = (
            reader_text(value, facts[claim.fact_ids[0]])
            if claim.classification != "analysis_inference"
            else claim.statement
        )
        qualifiers = tuple(
            dict.fromkeys(
                f"{facts[key].language} / {facts[key].polarity}"
                if language in (None, "en")
                else " / ".join(
                    (
                        publication_text(
                            language,
                            {
                                "english": "English",
                                "schinese": "Simplified Chinese",
                                "en": "English",
                                "zh-CN": "Simplified Chinese",
                            }.get(facts[key].language or "", "Unknown"),
                        ),
                        publication_text(language, facts[key].polarity or "Unknown"),
                    )
                )
                for key in claim.fact_ids
                if facts[key].kind == "player_text"
            )
        )
        unit = (
            claim.claim_id
            if claim.classification == "analysis_inference"
            else claim.fact_ids[0]
        )
        translated = translations.get(unit)
        if translated is not None:
            row = critic_owner(value, facts[claim.fact_ids[0]])
            text = (
                row.outlet_name
                + ": "
                + critic_text(
                    row, eligible=True, translated_excerpt=translated, language=language
                )
                if row is not None and claim.classification != "analysis_inference"
                else translated
            )
        blocks[claim.claim_id] = TextBlock(
            text=text,
            label=" / ".join(
                (evidence_text(language, claim.classification), *qualifiers)
            ),
            references=(claim.claim_id, *claim.fact_ids),
            original_reference=unit if translated is not None else None,
        )
    store_age_gate = next(
        (
            row
            for row in value.outcomes
            if row.stream == "steam_store"
            and row.disposition == "missing"
            and row.reason == "age_gate"
        ),
        None,
    )
    store_note = reason_label(language or "en", "age_gate", "steam_store")
    sections: list[PublicationSection] = []
    cited_sections = (
        {row.finding.section for row in strategy.findings if row.finding.supports}
        if strategy
        else set()
    )
    metadata_note_shown = False
    for section in r.sections:
        # Consolidate only an exact typed owner in its own reading chapter.
        content = []
        if section.section_id == "product_positioning" and store_age_gate is not None:
            content.append(TextBlock(text=store_note))
        for key in section.claim_ids:
            claim = claims[key]
            fact = facts[claim.fact_ids[0]]
            consolidated = claim.classification != "analysis_inference" and (
                section.section_id == "professional_critic_evaluation"
                and (
                    critic_owner(value, fact) is not None
                    or fact.kind == "critic_metric"
                    and fact.locator
                    in {
                        "/top_critic_average",
                        "/all_numeric_review_average",
                        "/critics_recommend_percent",
                    }
                )
                or section.section_id == "pricing_and_promotions"
                and (offer_owner(value, fact) is not None or fact.kind == "steam_offer")
            )
            if not consolidated:
                if fact.fact_id in metadata_units and not metadata_note_shown:
                    content.append(
                        TextBlock(text=evidence_text(language, "igdb_metadata_note"))
                    )
                    metadata_note_shown = True
                content.append(blocks[key])
        if section.section_id == "professional_critic_evaluation":
            content = _critic_blocks(value, translations) + content
        if section.section_id == "pricing_and_promotions":
            content = _steam_purchase_blocks(value) + _price_blocks(value) + content
        if section.section_id == "player_feedback_themes":
            content.append(
                TextBlock(
                    label=evidence_text(language, "player_heading"),
                    text=evidence_text(language, "player_scope"),
                )
            )
        note = edition_base_note(value, section)
        if note is not None:
            base = value.descriptor.scope.edition_base
            assert base is not None
            note = evidence_text(
                language,
                "edition_prices"
                if section.section_id == "pricing_and_promotions"
                and value.descriptor.scope.base_for("itad") is not None
                and value.pricing is not None
                else "edition_chapter",
                selected=r.research_object.title,
                base=base.title,
            )
            if (
                section.section_id == "pricing_and_promotions"
                and value.descriptor.scope.base_for("itad") is not None
                and value.pricing is not None
                and value.steam_purchase is not None
            ):
                note = purchase_text("edition_price_scope", language).format(
                    base=base.title
                )
            content.insert(
                0, TextBlock(label=evidence_text(language, "scope_heading"), text=note)
            )
        cited_base_gap = (
            section.section_id in cited_sections
            and section.status == "insufficient_evidence"
            and not section.claim_ids
            and section.limitation == NO_SECTION_CLAIMS
        )
        sections.append(
            PublicationSection(
                key=section.section_id,
                title=chapter_title(language, section.section_id, section.title),
                status=section.status,
                blocks=tuple(content),
                limitation=section.limitation,
                reader_notes=reader_notes(
                    value, section, cited_base_gap=cited_base_gap
                ),
                cited_base_gap=cited_base_gap,
            )
        )
    assert tuple(s.key for s in sections) == JOINT_SECTIONS
    if commercial is not None:
        sections.insert(
            2,
            PublicationSection(
                key=COMMERCIAL_CHAPTER,
                title=commercial_title(language),
                status="saved",
                blocks=(),
                limitation=None,
            ),
        )
        if commercial.presentation.audience is not None:
            sections.insert(
                3,
                PublicationSection(
                    key=AUDIENCE_CHAPTER,
                    title=audience_title(language),
                    status="saved",
                    blocks=(),
                    limitation=None,
                ),
            )
    highlights: list[TextBlock] = []
    total = 0
    for key in r.top_finding_claim_ids:
        block = blocks[key]
        if (
            len(block.text) <= 450
            and total + len(block.text) <= 1000
            and len(highlights) < 3
        ):
            highlights.append(block)
            total += len(block.text)
    metrics: list[Metric] = []
    if (
        value.critic_evidence
        and value.critic_evidence.projection.top_critic_average is not None
    ):
        metrics.append(
            Metric(
                kind="critic",
                label=evidence_text(
                    language,
                    "base_top_critic"
                    if value.descriptor.scope.base_for("opencritic")
                    else "top_critic_average",
                ),
                value=rounded(value.critic_evidence.projection.top_critic_average, 2),
                qualification=evidence_text(language, "metric_scope"),
            )
        )
    if value.pricing:
        offer = value.pricing.offers[0]
        metrics.append(
            Metric(
                kind="price",
                label=offer.shop.name
                + evidence_text(
                    language,
                    "base_dated_offer"
                    if value.descriptor.scope.base_for("itad")
                    else "dated_offer",
                ),
                value=_money_label(offer.price.amount, offer.price.currency),
                qualification=evidence_text(
                    language,
                    "checkout_note",
                    observed=reader_timestamp(offer.timestamp),
                ),
            )
        )
    metadata: list[tuple[str, str]] = []
    p = value.igdb_projection
    if p:
        for label, items in (
            (
                "Source-listed platforms (release not independently verified)",
                p.platforms,
            ),
            ("Developer", p.developers),
            ("Publisher", p.publishers),
        ):
            if items:
                metadata.append((label, ", ".join(items)))
        if p.first_release_date:
            metadata.append(
                (
                    "First release",
                    datetime.fromtimestamp(p.first_release_date, UTC)
                    .date()
                    .isoformat(),
                )
            )
    scope = value.descriptor.scope
    missing = (
        tuple(
            unit
            for unit in missing_reader_translations(
                value.presentation,
                r.structured_facts,
                r.report_claims,
                value.critic_evidence,
            )
            if unit.unit_id not in same_language
        )
        if value.presentation
        else ()
    )
    publication = Publication(
        template_version=TEMPLATE_VERSION,
        critic_numbers=tuple(
            number
            for number in (
                value.critic_evidence.projection.top_critic_average,
                value.critic_evidence.projection.all_numeric_review_average,
                value.critic_evidence.projection.critics_recommend_percent,
            )
            if number is not None
        )
        if value.critic_evidence is not None
        else (),
        strategy=strategy,
        news=news,
        event_review_not_run=event_review_not_run,
        commercial=commercial,
        claims=tuple(
            PublicationClaim(
                key=claim.claim_id,
                section=claim.section_id,
                classification=claim.classification,
                original_text=(
                    claim.statement if claim.claim_id in translations else None
                ),
                facts=claim.fact_ids,
                sources=tuple(
                    dict.fromkeys(facts[key].source_id for key in claim.fact_ids)
                ),
            )
            for claim in r.report_claims
        ),
        title=r.research_object.title,
        report_id=r.report_id,
        saved_evidence_url=saved_evidence_url,
        igdb_id=bound_visual_game_id(value),
        canonical_sha256=hashlib.sha256(canonical).hexdigest(),
        report_language=language,
        translation_limitations=tuple(
            evidence_text(language, key)
            for key, applies in (
                (
                    "translation_validation_gap"
                    if value.presentation is not None
                    and value.presentation.version == "joint-report-translation-v3"
                    else "translation_legacy_gap",
                    any(row.model_eligible for row in missing),
                ),
                (
                    "translation_permission_gap",
                    any(not row.model_eligible for row in missing),
                ),
            )
            if applies
        ),
        reading_notes=analysis_notes(strategy, language)
        + translation_notes(value, missing, language),
        generated_at=r.generated_at.isoformat(),
        exported_at=exported_at.isoformat(),
        synthetic=r.provider_metadata.provider == "mock"
        or any(s.synthetic for s in r.source_records),
        coverage=value.coverage,
        scope=evidence_text(
            language,
            "requested_streams",
            streams=", ".join(scope.requested_streams),
            locale=scope.locale,
        )
        + (
            evidence_text(
                language,
                "edition_scope",
                selected=r.research_object.title,
                base=scope.edition_base.title,
            )
            if scope.edition_base is not None
            else evidence_text(language, "selected_scope")
        )
        + evidence_text(language, "catalog_scope"),
        metadata=tuple(metadata),
        highlights=(
            tuple(
                TextBlock(text=row.finding.text.read(language or "en"))
                for row in strategy.findings
                if row.finding.finding_id in strategy.executive_finding_ids
            )
            if strategy is not None
            else tuple(highlights)
        ),
        metrics=tuple(metrics),
        sections=tuple(sections),
        sources=tuple(
            PublicationSource(
                key=s.source_id,
                attribution=s.attribution,
                url=public_link(s.canonical_url),
                retrieved_at=reader_timestamp(s.retrieved_at),
                scope=" / ".join(
                    x for x in (s.stream, s.language, s.platform, s.region) if x
                ),
            )
            for s in r.source_records
        ),
        facts=tuple(
            PublicationFact(
                key=f.fact_id,
                source=f.source_id,
                locator=f.locator,
                text=reader_text(
                    value, f, exact=True, technical_fields=saved_evidence_url is None
                ),
                qualifications=" / ".join(
                    x for x in (f.kind, f.language, f.polarity) if x
                ),
                translation_claims=tuple(
                    c.claim_id
                    for c in claims.values()
                    if f.fact_id in translations
                    and c.classification != "analysis_inference"
                    and c.fact_ids == (f.fact_id,)
                ),
                translation_reading=(
                    f.fact_id in translations
                    and critic_owner(value, f) is not None
                    and not any(
                        c.classification != "analysis_inference"
                        and c.fact_ids == (f.fact_id,)
                        for c in claims.values()
                    )
                ),
                claims=tuple(
                    c.claim_id for c in claims.values() if f.fact_id in c.fact_ids
                ),
            )
            for f in r.structured_facts
        ),
        outcomes=tuple(
            TextBlock(
                label=stream_label(language or "en", o.stream)
                if o is store_age_gate
                else f"{o.stream} / {o.disposition} / {o.coverage or 'not applicable'}",
                text=" ".join(
                    (store_note, *(s for s in o.limitations if s != o.reason))
                )
                if o is store_age_gate
                else o.reason.replace("_", " ") + ". " + " ".join(o.limitations),
            )
            for o in value.outcomes
        )
        + _critic_appendix(value),
    )
    # Validation bounds the complete projection without trimming any statement.
    if reviewed is not None:
        from game_market_intel.publication.reviewed_reading import reviewed_publication

        return reviewed_publication(publication, reviewed)
    return publication
