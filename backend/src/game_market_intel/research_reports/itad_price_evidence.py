"""Deterministic price evidence isolated from all model contracts and inputs."""

from __future__ import annotations

import hashlib
import json
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.models import ReportId, ResearchObjectId
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    _table_cell_literal,
)
from game_market_intel.sources.itad_projection import Closed, ItadOffer, ItadSnapshot


def projection_hash(snapshot: ItadSnapshot) -> str:
    return hashlib.sha256(
        json.dumps(
            snapshot.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


class PriceSource(Closed):
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    research_object_id: ResearchObjectId
    report_id: ReportId
    source_type: Literal["multi_store_price_snapshot"] = "multi_store_price_snapshot"
    attribution: Literal["ITAD — third-party price aggregator"] = (
        "ITAD — third-party price aggregator"
    )
    projection_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    projection: ItadSnapshot


class PriceLocator(Closed):
    kind: Literal["canonical_projection_json_pointer"] = (
        "canonical_projection_json_pointer"
    )
    pointer: str = Field(pattern=r"^/offers/[01]$")
    projection_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PriceFact(Closed):
    fact_id: str = Field(pattern=r"^price-fact-[0-9a-f]{12}$")
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    research_object_id: ResearchObjectId
    report_id: ReportId
    locator: PriceLocator
    observation: ItadOffer


class PriceClaim(Closed):
    claim_id: str = Field(pattern=r"^price-claim-[0-9a-f]{12}$")
    fact_id: str = Field(pattern=r"^price-fact-[0-9a-f]{12}$")
    research_object_id: ResearchObjectId
    report_id: ReportId
    kind: Literal["supplier_offer_observation"] = "supplier_offer_observation"


def _parts(
    snapshot: ItadSnapshot,
    object_id: str,
    report_id: str,
) -> tuple[PriceSource, tuple[PriceFact, ...], tuple[PriceClaim, ...]]:
    digest = projection_hash(snapshot)
    source_id = (
        "src-"
        + hashlib.sha256((object_id + report_id + digest).encode("utf-8")).hexdigest()[
            :12
        ]
    )
    source = PriceSource(
        source_id=source_id,
        research_object_id=object_id,
        report_id=report_id,
        projection_sha256=digest,
        projection=snapshot,
    )
    facts: list[PriceFact] = []
    claims: list[PriceClaim] = []
    for i, offer in enumerate(snapshot.offers):
        suffix = hashlib.sha256(f"{source_id}/{i}".encode()).hexdigest()[:12]
        fact = PriceFact(
            fact_id="price-fact-" + suffix,
            source_id=source_id,
            research_object_id=object_id,
            report_id=report_id,
            locator=PriceLocator(pointer=f"/offers/{i}", projection_sha256=digest),
            observation=offer,
        )
        facts.append(fact)
        claims.append(
            PriceClaim(
                claim_id="price-claim-" + suffix,
                fact_id=fact.fact_id,
                research_object_id=object_id,
                report_id=report_id,
            )
        )
    return source, tuple(facts), tuple(claims)


class ItadPriceEvidence(Closed):
    schema_version: Literal["itad_price_evidence_v1"] = "itad_price_evidence_v1"
    source: PriceSource
    facts: tuple[PriceFact, ...] = Field(min_length=1, max_length=2)
    claims: tuple[PriceClaim, ...] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def closed_references(self) -> Self:
        expected = _parts(
            self.source.projection,
            self.source.research_object_id,
            self.source.report_id,
        )
        if (self.source, self.facts, self.claims) != expected:
            raise ValueError("Price evidence references or observations are invalid.")
        return self


def build_price_evidence(
    snapshot: ItadSnapshot,
    object_id: str,
    report_id: str,
) -> ItadPriceEvidence:
    source, facts, claims = _parts(snapshot, object_id, report_id)
    return ItadPriceEvidence(source=source, facts=facts, claims=claims)


def render_price_evidence(evidence: ItadPriceEvidence) -> str:
    snapshot = evidence.source.projection
    literal = _table_cell_literal
    lines = [
        "## ITAD price snapshot",
        "",
        "ITAD — third-party price aggregator. 依据 ITAD 目录映射。",
        "The common catalog mapping is not independent verification of equivalent "
        "shop SKUs or editions. Windows base game; US; Steam 61 / GOG 35; "
        "vouchers=false. Supplier quotes are not a checkout guarantee.",
        "",
        f"- Coverage: {snapshot.coverage}",
        f"- Retrieved UTC: {snapshot.retrieved_at.isoformat()}",
        f"- ITAD catalog: {literal(snapshot.canonical_url)}",
        f"- Source: {evidence.source.source_id}",
        f"- Canonical projection SHA-256: {evidence.source.projection_sha256}",
        "- Prices are dated observations. No currency conversion or price ranking. "
        "amountInt is separate supplier evidence with unspecified scaling.",
        "- Empty DRM means unspecified; null expiry means unknown.",
        "",
        "| Shop | Price | Regular | Supplier cut | Supplier timestamp | Expiry | "
        "Platforms | DRM | Full offer URL | Fact / Claim |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for fact, claim in zip(evidence.facts, evidence.claims, strict=True):
        offer = fact.observation
        values = (
            f"{offer.shop.name} ({offer.shop.id})",
            f"{format(offer.price.amount, 'f')} {offer.price.currency} "
            f"[amountInt={offer.price.amountInt}]",
            f"{format(offer.regular.amount, 'f')} {offer.regular.currency} "
            f"[amountInt={offer.regular.amountInt}]",
            f"{offer.cut}%",
            offer.timestamp.isoformat(),
            offer.expiry.isoformat() if offer.expiry else "Unknown",
            ", ".join(f"{p.name} ({p.id})" for p in offer.platforms),
            ", ".join(f"{p.name} ({p.id})" for p in offer.drm) or "Unspecified",
            offer.url,
            f"{fact.fact_id} / {claim.claim_id}",
        )
        lines.append("| " + " | ".join(literal(v) for v in values) + " |")
    lines.append("")
    for shop in (61, 35):
        observed = next((o for o in snapshot.offers if o.shop.id == shop), None)
        if observed is None:
            lines.append(f"- Shop {shop}: no valid observation.")
        elif (snapshot.retrieved_at - observed.timestamp).total_seconds() > 7 * 86400:
            lines.append(
                f"- Shop {shop}: supplier timestamp is more than seven days "
                "before retrieval; quote freshness is not independently verified."
            )
    for omission in snapshot.omissions:
        lines.append(f"- Excluded shop {omission.shop_id}: {omission.reason}.")
    return "\n".join(lines) + "\n"
