"""Closed publication model projected from strict joint originals."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal
from urllib.parse import parse_qsl, urlsplit

from pydantic import Field, model_validator

from game_market_intel.research_reports.joint_contract import JOINT_SECTIONS, JointFact
from game_market_intel.research_reports.joint_rendering import fact_text
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.itad_projection import Closed, safe_url

TEMPLATE_VERSION = "gamemarketlens-joint-a4-v5"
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


class Publication(Closed):
    template_version: Literal["gamemarketlens-joint-a4-v5"] = (
        "gamemarketlens-joint-a4-v5"
    )
    title: str
    report_id: str
    igdb_id: int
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
        for source in self.sources:
            public_link(source.url)
        for section in self.sections:
            for block in section.blocks:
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


def _publication_fact_text(fact: JointFact) -> str:
    if fact.kind == "offer":
        row = json.loads(fact.statement)
        price = _money_label(Decimal(row["price"]["amount"]), row["price"]["currency"])
        return f"{row['shop']['name']}: {price}; observed {row['timestamp']}."
    return fact_text(fact)


def _critic_blocks(value: JointReportExport) -> list[TextBlock]:
    evidence = value.critic_evidence
    if evidence is None:
        return []
    p, selected = evidence.projection, evidence.selection
    result = [
        TextBlock(
            label="Professional critics / mixed-platform aggregates",
            text=(
                f"Top Critic Average / 100: {_shown(p.top_critic_average)}. "
                "All numeric review average / 100: "
                f"{_shown(p.all_numeric_review_average)}. "
                f"Critics recommend percent: {_shown(p.critics_recommend_percent)}. "
                f"All / Top Critic reviews: {_shown(p.all_review_count)} / "
                f"{_shown(p.top_critic_review_count)}. "
                "Numeric-score and recommendation "
                "denominators are unknown. These metrics do not measure "
                "player sentiment, "
                "sales or commercial success."
            ),
        ),
        TextBlock(
            label="Sample and dates",
            text=(
                f"Retrieved: {p.retrieved_at.isoformat()}; supplier update: "
                f"{_shown(p.provider_updated_at)}. Returned / retained / excluded: "
                f"{p.returned_review_count} / {len(p.reviews)} / "
                f"{p.excluded_review_count}. "
                "First score-descending and score-ascending pages only; "
                "one per outlet. "
                "High/low means score order, not sentiment. "
                "Not a representative sample; "
                "no full article was read. " + (p.limitation or "")
            ),
        ),
    ]
    entry_facts = {
        int(f.locator.removeprefix("/reviews/")): f.fact_id
        for f in value.report.structured_facts
        if f.kind == "critic_entry"
    }
    critic_source = next(
        s.source_id for s in value.report.source_records if s.stream == "opencritic"
    )
    for i, row in enumerate(p.reviews):
        key = entry_facts.get(i)
        scale = row.score_format_short_name or row.score_format_name or "scale unknown"
        band = (
            "Selected higher-score excerpt"
            if key in selected.high
            else "Selected lower-score excerpt"
            if key in selected.low
            else "Retained evidence; not selected as an excerpt"
        )
        result.append(
            TextBlock(
                label=f"{row.outlet_name} / {band}",
                text=(
                    (
                        row.snippet
                        if key and row.snippet is not None
                        else "No eligible excerpt retained as a fact."
                    )
                    + "\n"
                    + f"Normalized score: {_shown(row.normalized_score)} / 100; "
                    f"original numeric verdict: {_shown(row.original_numeric_score)} "
                    f"{scale}. "
                    f"Published: {_shown(row.published_date)}. Platforms: "
                    f"{', '.join(row.platforms or ()) or 'Unknown'}. "
                    "Individual author not present in the saved projection; "
                    "outlet attribution retained."
                ),
                references=(key or critic_source,),
                url=public_link(row.external_url),
            )
        )
    if selected.opinion:
        result.append(
            TextBlock(
                label="Agent opinion / selected excerpts only",
                text=selected.opinion,
                references=selected.opinion_fact_ids,
            )
        )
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
    for offer in p.offers:
        stale = p.retrieved_at - offer.timestamp > timedelta(days=7)
        result.append(
            TextBlock(
                label=offer.shop.name,
                text=(
                    f"Offer: {_money_label(offer.price.amount, offer.price.currency)}; "
                    "regular: "
                    f"{_money_label(offer.regular.amount, offer.regular.currency)}; "
                    f"supplier discount: {offer.cut}%.\n"
                    f"DRM: {', '.join(d.name for d in offer.drm) or 'Unspecified'}. "
                    f"Platforms: {', '.join(p.name for p in offer.platforms)}.\n"
                    f"Supplier observed: {offer.timestamp.isoformat()}. "
                    "Expiry: "
                    f"{offer.expiry.isoformat() if offer.expiry else 'Unknown'}.\n"
                    f"amountInt / regular amountInt: {offer.price.amountInt} / "
                    f"{offer.regular.amountInt}; supplier scale unspecified. "
                    + (
                        "Quote is more than seven days older than retrieval; freshness "
                        "is not independently verified."
                        if stale
                        else ""
                    )
                ),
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
        # Saved conclusions and their qualifications are immutable publication text.
        # Readable fact formatting belongs in the separate evidence appendix.
        text = claim.statement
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
        # Strict JointReport validates summary == the first owned claim.
        # Render the complete saved claim once, including its qualifications.
        # Typed fact formatting in the appendix never replaces a claim.
        content = [blocks[key] for key in section.claim_ids]
        if section.section_id == "professional_critic_evaluation":
            content.extend(_critic_blocks(value))
        if section.section_id == "pricing_and_promotions":
            content.extend(_price_blocks(value))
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
        sections.append(
            PublicationSection(
                key=section.section_id,
                title=section.title,
                status=section.status,
                blocks=tuple(content),
                limitation=section.limitation,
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
                label="Top Critic Average",
                value=str(value.critic_evidence.projection.top_critic_average),
                qualification="/ 100 · mixed platforms · numeric denominator unknown",
            )
        )
    if value.pricing:
        offer = value.pricing.offers[0]
        metrics.append(
            Metric(
                label=offer.shop.name + " dated offer",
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
            ("Platforms", p.platforms),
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
        title=r.research_object.title,
        report_id=r.report_id,
        igdb_id=int(r.research_object.canonical_source_id),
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
        + "; base-game scope. Supported catalog: five provider groups, six streams.",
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
                text=_publication_fact_text(f),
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
