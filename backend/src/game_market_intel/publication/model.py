"""Closed publication model projected from strict joint originals."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal
from urllib.parse import parse_qsl, urlsplit

from pydantic import Field, model_validator

from game_market_intel.publication.notes import reader_notes
from game_market_intel.publication.reader import (
    critic_exact,
    critic_owner,
    critic_text,
    offer_owner,
    offer_text,
    reader_text,
    rounded,
)
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.edition_subjects import edition_base_note
from game_market_intel.research_reports.joint_contract import JOINT_SECTIONS
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.itad_projection import Closed, safe_url

TEMPLATE_VERSION = "gamemarketlens-joint-a4-v12"
MAX_CANONICAL_BYTES = 1_048_576
MAX_PUBLICATION_CHARACTERS = 300_000
MAX_PAGES = 240
MAX_PDF_BYTES = 16_777_216


class PublicationLimit(RuntimeError):
    def __init__(self) -> None:
        super().__init__("This report exceeds the complete PDF publication limit.")


def public_link(value: str) -> str:
    safe_url(value)
    parts = urlsplit(value)
    host = parts.hostname or ""
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("Publication link is not public.")
    import ipaddress

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not ip.is_global:
            raise ValueError("Publication link is not public.")
    private_keys = {"token", "access_token", "key", "api_key", "secret", "code"}
    if any(k.casefold() in private_keys for k, _ in parse_qsl(parts.query)):
        raise ValueError("Publication link contains private parameters.")
    return value


class TextBlock(Closed):
    text: str = Field(min_length=1, max_length=12_000)
    label: str = Field(default="", max_length=300)
    references: tuple[str, ...] = ()
    url: str | None = None


class PublicationSection(Closed):
    key: str
    title: str
    status: str
    blocks: tuple[TextBlock, ...]
    limitation: str | None
    reader_notes: tuple[str, ...] = ()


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
    claims: tuple[str, ...]


class Metric(Closed):
    label: str
    value: str
    qualification: str


class PublicationClaim(Closed):
    key: str
    section: str
    classification: str
    facts: tuple[str, ...]
    sources: tuple[str, ...]


class Publication(Closed):
    template_version: Literal["gamemarketlens-joint-a4-v12"] = (
        "gamemarketlens-joint-a4-v12"
    )
    claims: tuple[PublicationClaim, ...]
    title: str
    report_id: str
    igdb_id: int | None
    canonical_sha256: str
    generated_at: str
    exported_at: str
    synthetic: bool
    coverage: str
    scope: str
    metadata: tuple[tuple[str, str], ...]
    highlights: tuple[TextBlock, ...]
    metrics: tuple[Metric, ...]
    sections: tuple[PublicationSection, ...]
    sources: tuple[PublicationSource, ...]
    facts: tuple[PublicationFact, ...]
    outcomes: tuple[TextBlock, ...]

    @model_validator(mode="after")
    def complete_bounded_publication(self) -> Publication:
        strings: list[str] = []

        def collect(value: object) -> None:
            if isinstance(value, str):
                strings.append(value)
            elif isinstance(value, dict):
                for item in value.values():
                    collect(item)
            elif isinstance(value, (tuple, list)):
                for item in value:
                    collect(item)

        collect(self.model_dump())
        if sum(map(len, strings)) > MAX_PUBLICATION_CHARACTERS:
            raise PublicationLimit()
        if tuple(s.key for s in self.sections) != JOINT_SECTIONS:
            raise ValueError("Publication must retain the fourteen ordered chapters.")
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
        return self


def _shown(value: object | None) -> str:
    return "Unknown" if value is None else str(value)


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


def _critic_blocks(value: JointReportExport) -> list[TextBlock]:
    evidence = value.critic_evidence
    if evidence is None:
        return []
    p, selected = evidence.projection, evidence.selection
    critic_source = next(
        s.source_id for s in value.report.source_records if s.stream == "opencritic"
    )
    metric_ids = tuple(
        f.fact_id for f in value.report.structured_facts if f.kind == "critic_metric"
    )
    result = [
        TextBlock(
            label="Professional critics / mixed-platform aggregates",
            text=(
                f"Top Critic Average: {rounded(p.top_critic_average)} / 100. "
                "All numeric review average: "
                f"{rounded(p.all_numeric_review_average)} / 100. "
                f"Critics recommend: {rounded(p.critics_recommend_percent)}%. "
                "Display rounded to one decimal; exact stored metrics are in "
                "the evidence appendix. "
                f"All / Top Critic reviews: {_shown(p.all_review_count)} / "
                f"{_shown(p.top_critic_review_count)}. "
                "Numeric-score and recommendation denominators are unknown. "
                "These metrics do not measure player sentiment, sales "
                "or commercial success."
            ),
            references=_references(value, *metric_ids) or (critic_source,),
        ),
        TextBlock(
            label="Sample and dates",
            text=(
                f"Retrieved: {p.retrieved_at.isoformat()}; supplier update: "
                f"{_shown(p.provider_updated_at)}. Returned / retained / excluded: "
                f"{p.returned_review_count} / {len(p.reviews)} / "
                f"{p.excluded_review_count}. Source-listed game platforms: "
                f"{', '.join(p.game_platforms or ()) or 'Unknown'}. "
                "First score-descending and score-ascending pages only; "
                "one per outlet. High/low means score order, not sentiment. "
                "Not a representative sample; no full article was read. "
                + (p.limitation or "")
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
        band = (
            "Selected higher-score excerpt"
            if key in selected.high
            else "Selected lower-score excerpt"
            if key in selected.low
            else "Retained evidence; not selected as an excerpt"
        )
        result.append(
            TextBlock(
                label=f"{row.outlet_name} / observation / {band}",
                text=critic_text(row, eligible=key is not None)
                + (
                    "\nExact retained source metadata: " + critic_exact(row)
                    if key is None
                    else ""
                ),
                references=_references(value, key) if key else (critic_source,),
                url=public_link(row.external_url),
            )
        )
    # The saved opinion is rendered by its owned claim, with its original prefix.
    return result


def _price_blocks(value: JointReportExport) -> list[TextBlock]:
    p = value.pricing
    if p is None:
        return []
    result = [
        TextBlock(
            label="Dated offers / US · USD · Windows base game",
            text=(
                "ITAD catalog mapping does not independently verify "
                "equivalent shop SKUs "
                "or editions. No currency conversion, ranking "
                "or current checkout guarantee. "
                f"Retrieval: {p.retrieved_at.isoformat()}. "
                "PDF export does not refresh prices. Prices are rounded to two "
                "decimals for display; the JSON export retains supplier precision."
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
                label=offer.shop.name + " / observation",
                text=offer_text(offer)
                + "\n"
                + (
                    "Quote is more than seven days older than retrieval; freshness "
                    "is not independently verified."
                    if stale
                    else ""
                ),
                references=_references(value, price_facts[f"/offers/{i}"]),
                url=public_link(offer.url),
            )
        )
    result.extend(
        TextBlock(label="Excluded offer", text=f"Shop {r.shop_id}: {r.reason}")
        for r in p.omissions
    )
    return result


def from_joint(canonical: bytes, *, exported_at: datetime) -> Publication:
    if not 1 <= len(canonical) <= MAX_CANONICAL_BYTES:
        raise PublicationLimit()
    if exported_at.utcoffset() != timedelta(0):
        raise ValueError("PDF export time must be UTC.")
    value = JointReportExport.model_validate_json(canonical, strict=True)
    r = value.report
    facts = {f.fact_id: f for f in r.structured_facts}
    claims = {c.claim_id: c for c in r.report_claims}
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
                for key in claim.fact_ids
                if facts[key].kind == "player_text"
            )
        )
        blocks[claim.claim_id] = TextBlock(
            text=text,
            label=" / ".join((claim.classification.replace("_", " "), *qualifiers)),
            references=(claim.claim_id, *claim.fact_ids),
        )
    sections = []
    for section in r.sections:
        # Consolidate only an exact typed owner in its own reading chapter.
        content = []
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
                and offer_owner(value, fact) is not None
            )
            if not consolidated:
                content.append(blocks[key])
        if section.section_id == "professional_critic_evaluation":
            content = _critic_blocks(value) + content
        if section.section_id == "pricing_and_promotions":
            content = _price_blocks(value) + content
        if section.section_id == "player_feedback_themes":
            content.append(
                TextBlock(
                    label="Bounded player evidence",
                    text="English / Simplified Chinese and positive / negative "
                    "strata remain separate. First 20 candidates and at most "
                    "four retained per stratum. Selected claims and retained "
                    "evidence are distinct; this sample is not an overall "
                    "approval rate.",
                )
            )
        note = edition_base_note(value, section)
        if note is not None:
            content.insert(0, TextBlock(label="Research scope", text=note))
        sections.append(
            PublicationSection(
                key=section.section_id,
                title=section.title,
                status=section.status,
                blocks=tuple(content),
                limitation=section.limitation,
                reader_notes=reader_notes(value, section),
            )
        )
    assert tuple(s.key for s in sections) == JOINT_SECTIONS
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
                label=(
                    "Base-game Top Critic Average"
                    if value.descriptor.scope.base_for("opencritic")
                    else "Top Critic Average"
                ),
                value=rounded(value.critic_evidence.projection.top_critic_average),
                qualification="/ 100 · mixed platforms · denominator unknown · rounded",
            )
        )
    if value.pricing:
        offer = value.pricing.offers[0]
        metrics.append(
            Metric(
                label=offer.shop.name
                + (
                    " base-game dated offer"
                    if value.descriptor.scope.base_for("itad")
                    else " dated offer"
                ),
                value=_money_label(offer.price.amount, offer.price.currency),
                qualification="US · "
                + offer.timestamp.isoformat()
                + " · not a checkout guarantee",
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
    publication = Publication(
        claims=tuple(
            PublicationClaim(
                key=claim.claim_id,
                section=claim.section_id,
                classification=claim.classification,
                facts=claim.fact_ids,
                sources=tuple(
                    dict.fromkeys(facts[key].source_id for key in claim.fact_ids)
                ),
            )
            for claim in r.report_claims
        ),
        title=r.research_object.title,
        report_id=r.report_id,
        igdb_id=bound_visual_game_id(value),
        canonical_sha256=hashlib.sha256(canonical).hexdigest(),
        generated_at=r.generated_at.isoformat(),
        exported_at=exported_at.isoformat(),
        synthetic=r.provider_metadata.provider == "mock"
        or any(s.synthetic for s in r.source_records),
        coverage=value.coverage,
        scope="Requested streams: "
        + ", ".join(scope.requested_streams)
        + "; locale: "
        + scope.locale
        + (
            f"; selected edition: {r.research_object.title}; "
            f"verified base game: {scope.edition_base.title}. "
            "Shared evidence is labelled by subject. Base-game prices do not "
            "establish the selected edition's price."
            if scope.edition_base is not None
            else "; selected-game scope."
        )
        + " Supported catalog: five provider groups, six streams.",
        metadata=tuple(metadata),
        highlights=tuple(highlights),
        metrics=tuple(metrics),
        sections=tuple(sections),
        sources=tuple(
            PublicationSource(
                key=s.source_id,
                attribution=s.attribution,
                url=public_link(s.canonical_url),
                retrieved_at=s.retrieved_at.isoformat(),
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
                text=reader_text(value, f, exact=True),
                qualifications=" / ".join(
                    x for x in (f.kind, f.language, f.polarity) if x
                ),
                claims=tuple(
                    c.claim_id for c in claims.values() if f.fact_id in c.fact_ids
                ),
            )
            for f in r.structured_facts
        ),
        outcomes=tuple(
            TextBlock(
                label=o.stream
                + " / "
                + o.disposition
                + " / "
                + (o.coverage or "not applicable"),
                text=o.reason.replace("_", " ") + ". " + " ".join(o.limitations),
            )
            for o in value.outcomes
        ),
    )
    # Validation bounds the complete projection without trimming any statement.
    return publication
