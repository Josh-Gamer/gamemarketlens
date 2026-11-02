"""Country estimates keep their population, code and source snapshot together."""

from __future__ import annotations

import hashlib

from game_market_intel.research_reports.gamalytic_presentation import (
    GamalyticSubjectPresentation,
)
from game_market_intel.research_reports.strategy_contract import StrategyEvidence
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericFact,
    SubjectName,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)

COUNTRY_LIMITATIONS = (
    "Country shares describe Gamalytic's estimated players, not sales or owners.",
    "Country sample denominator and measurement period are not supplied.",
    "The bounded country list is not normalized; missing countries are not zero.",
    "Country codes do not establish language demand or another metric's geography.",
)


def country_semantics(
    row: GamalyticSubjectPresentation,
    name: SubjectName,
    permission: CollectionPermission,
) -> tuple[tuple[StrategyEvidence, ...], tuple[NumericFact, ...]]:
    """Use only the already purpose-filtered retained country distribution."""
    countries, source = row.countries, row.source
    if countries is None or not countries.outcome.rows:
        return (), ()
    if source is None or name.subject_id != row.subject_id:
        raise ValueError("Country estimates require the exact source and subject.")
    statement = countries.outcome.model_dump_json()
    evidence = StrategyEvidence(
        evidence_id=countries.evidence_id,
        subject_id=row.subject_id,
        source_id=source.source_id,
        source_url=f"https://api.gamalytic.com/game/{source.steam_app_id}",
        attribution="Gamalytic",
        original_fact_id="gamalytic-countrydata",
        locator=countries.locator,
        section="opportunities_and_risks",
        statement=statement,
        observed_at=source.retrieved_at,
        time_basis="retrieved_snapshot",
        retrieved_at=source.retrieved_at,
        original_sha256=source.snapshot_sha256,
        content_sha256=hashlib.sha256(statement.encode("utf-8")).hexdigest(),
        nature="supplier_estimate",
        reading_extent="retained_fact",
        model_allowed=permission.model_metrics,
        web_allowed=permission.display,
        pdf_allowed=permission.export,
    )
    facts = tuple(
        NumericFact(
            subject_id=row.subject_id,
            subject_title=name.title,
            evidence_id=evidence.evidence_id,
            evidence_sha256=evidence.content_sha256,
            meaning="estimated_country_player_share",
            value=country.percentage,
            unit="percent",
            observed_at=source.retrieved_at,
            scope="Gamalytic / Steam",
            qualification="gamalytic_country_coverage_unknown",
            country_code=country.source_code,
        )
        for country in countries.outcome.rows
    )
    return (evidence,), facts
