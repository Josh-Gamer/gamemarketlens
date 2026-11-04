"""Reader provenance for C snapshots kept independently of the original report."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyEvidence,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.sources.itad_projection import Closed


class ReaderSourceBinding(Closed):
    family: Literal["steam_news", "official_web", "gamalytic"]
    evidence_id: Key
    subject_id: Key
    source_id: Key
    source_url: str = Field(min_length=1, max_length=2000)
    locator: str = Field(min_length=1, max_length=500)
    retrieved_at: datetime
    original_sha256: Hash
    content_sha256: Hash


def reader_source_bindings(
    bundle: NewsStrategyBundle, evidence: tuple[StrategyEvidence, ...]
) -> tuple[ReaderSourceBinding, ...]:
    # The caller revalidates the saved owner/request/custody graph first. Derive
    # each binding from its retained record, never from an arbitrary ID prefix.
    retained: dict[str, ReaderSourceBinding] = {}

    def add(
        family: Literal["steam_news", "official_web", "gamalytic"],
        row: StrategyEvidence,
    ) -> None:
        binding = ReaderSourceBinding.model_validate(
            {
                "family": family,
                **row.model_dump(
                    include=set(ReaderSourceBinding.model_fields) - {"family"}
                ),
            }
        )
        if row.evidence_id in retained:
            raise ValueError("Duplicate supplemental reader evidence.")
        retained[row.evidence_id] = binding

    for record in bundle.records:
        add(
            "steam_news" if isinstance(record, RetainedNewsExcerpt) else "official_web",
            record.evidence(
                str(bundle.news.context.owner_user_id), bundle.news.completed_at
            ),
        )
    for material in bundle.commercial_materials(
        now=bundle.news.completed_at, check=lambda: None
    ):
        for row in material.evidence:
            add("gamalytic", row)
    base_ids = {row.evidence_id for row in bundle.base.evidence}
    selected = []
    for row in evidence:
        if row.evidence_id in base_ids:
            continue
        binding = retained.get(row.evidence_id)
        if (
            binding is None
            or any(
                getattr(binding, field) != getattr(row, field)
                for field in ReaderSourceBinding.model_fields
                if field != "family"
            )
            or not row.web_allowed
            or not row.pdf_allowed
        ):
            raise ValueError("Supplemental reader custody or permission mismatch.")
        selected.append(binding)
    return tuple(selected)
