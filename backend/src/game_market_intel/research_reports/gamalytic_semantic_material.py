"""Exact commercial source facts for semantic wording and report composition.

This pure boundary uses saved typed records, not arbitrary prose or model values.
The caller still owns custody/readback, verified subject names and current access.
No collection, dispatch, publication, quota release or report success occurs here.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from game_market_intel.research_reports.gamalytic_country_semantics import (
    COUNTRY_LIMITATIONS,
    country_semantics,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    CommercialChannel,
    GamalyticMetricPresentation,
    GamalyticPresentation,
    present_gamalytic_phase,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, StrategyEvidence
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericCatalog,
    NumericFact,
    NumericMeaning,
    SubjectName,
)
from game_market_intel.sources.gamalytic_detail import GamalyticMetric

_MEANINGS: dict[GamalyticMetric, NumericMeaning] = {
    "copiesSold": "estimated_copies_sold",
    "players": "estimated_players",
    "owners": "estimated_owners",
    "avgPlaytime": "estimated_average_playtime",
}
LIMITATIONS = (
    "Gamalytic values are supplier estimates, not observed sales or audited accounts.",
    "Copies sold, players and owners are distinct measures and cannot be substituted.",
    "Retrieval is not the provider's as-of date; geographic coverage is unspecified.",
    "Average playtime is not completion time, a distribution or content volume.",
    "Short supplier descriptions are not full store text or independent testimony.",
    "Shared upstream material is not independent corroboration; overlap is unmeasured.",
)


@dataclass(frozen=True, slots=True)
class GamalyticSemanticMaterial:
    presentation: GamalyticPresentation
    evidence: tuple[StrategyEvidence, ...]
    catalog: NumericCatalog
    limitations: tuple[str, ...] = LIMITATIONS


def project_gamalytic_semantics(
    result: GamalyticPhaseResult,
    context: ProductExecutionContext,
    *,
    execution_sha256: Hash,
    subjects: tuple[SubjectName, ...],
    channel: CommercialChannel,
    now: datetime,
    check: Callable[[], None],
) -> GamalyticSemanticMaterial:
    """Rebuild each value/meaning from saved projections and a verified name map.

    The exact request binding is mandatory even for two reports by the same owner.
    Purpose/expiry filtering belongs to the shared presentation owner. Failed,
    withheld and identity-only inputs preserve gaps without fabricating evidence.
    The numeric catalog is rederived, never trusted from serialized calculations.
    """
    check()
    saved = GamalyticPhaseResult.model_validate_json(result.model_dump_json())
    binding = saved.binding
    if (
        binding.owner_user_id != context.owner_user_id
        or binding.attempt_id != context.attempt_id
        or binding.request_sha256 != context.request_sha256
        or binding.execution_sha256 != execution_sha256
    ):
        raise ValueError("Commercial material belongs to another product request.")
    names = {
        name.subject_id: SubjectName.model_validate_json(name.model_dump_json())
        for name in subjects
    }
    if len(names) != len(subjects) or len(names) > 6:
        raise ValueError("Commercial subject names are not distinct and bounded.")
    view = present_gamalytic_phase(
        saved,
        owner_user_id=context.owner_user_id,
        channel=channel,
        now=now,
        check=check,
    )
    records = {record.binding.request.subject_id: record for record in saved.records}
    evidence: list[StrategyEvidence] = []
    facts: list[NumericFact] = []
    used_names: list[SubjectName] = []
    for row in view.subjects:
        check()
        if row.state != "available":
            continue
        if row.subject_id not in names or row.source is None:
            raise ValueError("Commercial evidence has no verified subject name.")
        used_names.append(names[row.subject_id])
        source = row.source
        permission = records[row.subject_id].binding.permission
        values: list[tuple[str, str, str, str, GamalyticMetricPresentation | None]] = [
            (
                metric.evidence_id,
                metric.estimate.field,
                metric.locator,
                json.dumps(
                    {
                        "field": metric.estimate.field,
                        "value": str(metric.estimate.value),
                        "unit": metric.unit,
                        "basis": metric.estimate.basis,
                        "platform": source.platform,
                        "provider_as_of": source.provider_as_of,
                        "geographic_coverage": source.geographic_coverage,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                metric,
            )
            for metric in row.metrics
        ]
        if row.description is not None:
            description = row.description
            values.insert(
                0,
                (
                    description.evidence_id,
                    "description",
                    description.locator,
                    description.text,
                    None,
                ),
            )
        for evidence_id, field, locator, statement, metric in values:
            item = StrategyEvidence(
                evidence_id=evidence_id,
                subject_id=row.subject_id,
                source_id=source.source_id,
                source_url=f"https://api.gamalytic.com/game/{source.steam_app_id}",
                attribution="Gamalytic",
                original_fact_id="gamalytic-" + field.lower(),
                locator=locator,
                # These are analysis citation categories; the presentation keeps
                # its separate commercial_performance/playing_investment purpose.
                section="product_positioning"
                if metric is None
                else "core_experience_and_differentiation"
                if metric.estimate.field == "avgPlaytime"
                else "opportunities_and_risks",
                statement=statement,
                observed_at=source.retrieved_at,
                time_basis="retrieved_snapshot",
                retrieved_at=source.retrieved_at,
                original_sha256=source.snapshot_sha256,
                content_sha256=hashlib.sha256(statement.encode("utf-8")).hexdigest(),
                nature="source_fact" if metric is None else "supplier_estimate",
                reading_extent="bounded_excerpt" if metric is None else "retained_fact",
                model_allowed=permission.model_text
                if metric is None
                else permission.model_metrics,
                web_allowed=permission.display,
                pdf_allowed=permission.export,
            )
            evidence.append(item)
            if metric is not None:
                facts.append(
                    NumericFact(
                        subject_id=row.subject_id,
                        subject_title=names[row.subject_id].title,
                        evidence_id=item.evidence_id,
                        evidence_sha256=item.content_sha256,
                        meaning=_MEANINGS[metric.estimate.field],
                        value=metric.estimate.value,
                        unit=metric.unit,
                        observed_at=item.observed_at,
                        scope="Gamalytic / Steam",
                        qualification="gamalytic_estimate_unknown_coverage",
                    )
                )
        country_evidence, country_facts = country_semantics(
            row, names[row.subject_id], permission
        )
        evidence.extend(country_evidence)
        facts.extend(country_facts)
    catalog = NumericCatalog(
        version="semantic-numeric-catalog-v3",
        facts=tuple(facts),
        subject_names=tuple(used_names),
    )
    catalog.require_authority(
        evidence={
            item.evidence_id: (item.subject_id, item.content_sha256)
            for item in evidence
        },
        subjects={key: name.title for key, name in names.items()},
    )
    check()
    limits: tuple[str, ...] = LIMITATIONS
    if any(row.countries is not None for row in view.subjects):
        limits += COUNTRY_LIMITATIONS
    return GamalyticSemanticMaterial(view, tuple(evidence), catalog, limits)
