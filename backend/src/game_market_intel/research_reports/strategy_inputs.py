"""Owner-read immutable originals to a newly permissioned strategic bundle."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import Stream, utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    StrategyBundle,
    StrategyEvidence,
    StrategyMetric,
    StrategyScope,
    StrategySubject,
    Text,
)
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from .quality_pair.experiment_fresh import Collection

type ComparisonRole = Literal[
    "target", "direct_competitor", "experience_reference", "commercial_reference"
]


class StrategySelection(Closed):
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    original_sha256: Hash
    role: ComparisonRole
    selection_reason: Text


class StrategyRequest(Closed):
    purpose: str = Field(min_length=1, max_length=300)
    platform: Literal["Windows"]
    region: Literal["US"]
    as_of: datetime
    recent_days: int = Field(default=90, ge=1, le=365)
    history_days: int = Field(default=365, ge=1, le=730)
    selections: tuple[StrategySelection, ...] = Field(min_length=1, max_length=6)
    _utc = field_validator("as_of")(utc)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if (
            self.selections[0].role != "target"
            or any(row.role == "target" for row in self.selections[1:])
            or len({row.report_id for row in self.selections}) != len(self.selections)
        ):
            raise ValueError("Select one target and distinct comparison originals.")
        return self


class StrategySourceGrant(Closed):
    """New-purpose configuration, never inferred from a historical use window."""

    version: Literal["strategic-source-use-v1"] = "strategic-source-use-v1"
    stream: Stream
    original_use_version: str = Field(min_length=1, max_length=160)
    authorization_reference: str = Field(min_length=1, max_length=160)
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool
    storage: bool
    synthetic: bool
    expires_at: datetime
    _utc = field_validator("expires_at")(utc)


def build_bundle(
    request: StrategyRequest,
    originals: Mapping[str, bytes],
    grants: tuple[StrategySourceGrant, ...],
    *,
    now: datetime,
) -> StrategyBundle:
    """Caller obtains bytes through the current owner's guarded report repository.

    A reuses existing originals. B adds direct multi-subject collection. Reuse
    never calls the original research pipeline or publishes comparator slots.
    """
    return _assemble_bundle(
        request, originals, grants, now=now, direct={}, deadline=now
    )


def _assemble_bundle(
    request: StrategyRequest,
    originals: Mapping[str, bytes],
    grants: tuple[StrategySourceGrant, ...],
    *,
    now: datetime,
    direct: Mapping[str, Collection],
    deadline: datetime,
) -> StrategyBundle:
    """Only the reviewed experiment adapter may supply source-only references."""
    if request.as_of > now or deadline < now:
        raise ValueError("Invalid strategic cutoff.")
    if direct and (
        set(direct) != {s.report_id for s in request.selections[1:]}
        or set(originals) != {request.selections[0].report_id}
    ):
        raise ValueError("Unexpected direct comparison selection.")
    permissions = {(g.stream, g.original_use_version): g for g in grants}
    if len(permissions) != len(grants):
        raise ValueError("Ambiguous strategic source permission.")
    subjects: list[StrategySubject] = []
    evidence: list[StrategyEvidence] = []
    metrics: list[StrategyMetric] = []
    limitations = [
        "The target uses a report. Comparisons use source snapshots only."
        if direct
        else "A reuses selected saved evidence; no fresh collection was requested.",
        "Retrieval snapshots are not publication or event dates.",
        "Retained quotations are selected examples, not population proportions.",
    ]
    synthetic: bool | None = None
    for index, selection in enumerate(request.selections):
        supplement = direct.get(selection.report_id)
        if supplement is None:
            raw = originals.get(selection.report_id)
            if (
                raw is None
                or not 1 <= len(raw) <= 1_048_576
                or hashlib.sha256(raw).hexdigest() != selection.original_sha256
            ):
                raise ValueError("Selected original is absent or changed.")
            original = JointReportExport.model_validate_json(raw)
            report, scope = original.report, original.descriptor.scope
            if report.report_id != selection.report_id:
                raise ValueError("Report identity mismatch.")
            pricing = original.pricing
            source_records = report.source_records
            structured_facts = report.structured_facts
        else:
            scope = supplement.descriptor.scope
            if (
                synthetic is None
                or selection.role != "experience_reference"
                or selection.report_id != "report-" + supplement.key[:12]
                or supplement.generated > request.as_of
                or scope.research_object.canonical_source != "Steam"
                or scope.requested_streams != ("steam_store", "steam_reviews")
            ):
                raise ValueError("Unexpected comparison input.")
            rows = supplement.resolve(
                expected=selection.original_sha256,
                deadline=deadline,
                synthetic=synthetic,
            )
            if tuple(r.source.stream for r in rows) != scope.requested_streams:
                raise ValueError("Incomplete comparison input.")
            pricing = None
            source_records = tuple(r.source for r in rows)
            structured_facts = tuple(f for r in rows for f in r.facts)
        subject_id = f"subject-{index}"
        identity = (
            f"{scope.research_object.canonical_source}:"
            f"{scope.research_object.canonical_source_id}"
        )
        subject = StrategySubject(
            subject_id=subject_id,
            title=scope.research_object.title,
            role=selection.role,
            original_sha256=selection.original_sha256,
            original_report_id=selection.report_id,
            identity=identity,
            selection_reason=selection.selection_reason,
        )
        subjects.append(subject)
        sources = {s.source_id: s for s in source_records}
        uses = {u.stream: u for u in scope.use_versions}
        for fact in structured_facts:
            source = sources[fact.source_id]
            use = uses[source.stream]
            grant = permissions.get((source.stream, use.version))
            if synthetic is None:
                synthetic = source.synthetic
            if synthetic != source.synthetic:
                raise ValueError("Synthetic and real evidence cannot be mixed.")
            if (
                grant is None
                or grant.synthetic != source.synthetic
                or grant.expires_at <= now
                or not grant.storage
                or not use.storage
                or (use.retention_until is not None and use.retention_until <= now)
            ):
                raise ValueError("Current source-use authority is unavailable.")
            if source.retrieved_at > request.as_of:
                raise ValueError("Evidence was retrieved after the selected cutoff.")
            # The legacy report can include separately attributed base evidence.
            # Do not silently promote it into the selected edition's own facts.
            if scope.base_for(source.stream) is not None:
                note = f"{subject_id}: separate base-game evidence excluded."
                if note not in limitations:
                    limitations.append(note)
                continue
            evidence_id = f"e-{index}-{fact.fact_id}"
            observed = source.retrieved_at
            time_basis: Literal["retrieved_snapshot", "source_observation"] = (
                "retrieved_snapshot"
            )
            metric: StrategyMetric | None = None
            if fact.kind == "offer" and pricing is not None:
                # Original validation checks exact offer bytes and locator.
                match = next(
                    (
                        offer
                        for i, offer in enumerate(pricing.offers)
                        if fact.locator == f"/offers/{i}"
                    ),
                    None,
                )
                if match is None or match.timestamp > source.retrieved_at:
                    limitations.append(f"{evidence_id}: observation time unavailable.")
                    continue
                # Keep the retained offer bytes and instant; strategic timestamps
                # use UTC even when the supplier quote carries another offset.
                observed = match.timestamp.astimezone(UTC)
                time_basis = "source_observation"
                metric = StrategyMetric(
                    metric_id=f"m-{index}-{fact.fact_id}",
                    subject_id=subject_id,
                    evidence_id=evidence_id,
                    name="dated_price",
                    value=match.price.amount,
                    currency=match.price.currency,
                    region=scope.country,
                    platform=scope.price_platform,
                    product=identity,
                    shop=f"itad-shop-{match.shop.id}",
                    observed_at=observed,
                    nature="observed",
                )
            model_allowed = fact.model_eligible and (
                use.model_metrics and grant.model_metrics
                if fact.kind in {"offer", "steam_offer", "critic_metric"}
                else use.model_text and grant.model_text
            )
            evidence.append(
                StrategyEvidence(
                    evidence_id=evidence_id,
                    subject_id=subject_id,
                    source_id=f"s-{index}-{source.source_id}",
                    source_url=source.canonical_url,
                    attribution=source.attribution,
                    original_fact_id=fact.fact_id,
                    locator=fact.locator,
                    section=fact.section_id,
                    statement=fact.statement,
                    observed_at=observed,
                    time_basis=time_basis,
                    retrieved_at=source.retrieved_at,
                    original_sha256=selection.original_sha256,
                    content_sha256=hashlib.sha256(fact.statement.encode()).hexdigest(),
                    nature="testimony"
                    if fact.kind in {"player_text", "critic_entry"}
                    else "source_fact",
                    reading_extent="retained_fact",
                    model_allowed=model_allowed,
                    web_allowed=use.display and grant.display,
                    pdf_allowed=use.export and grant.export,
                )
            )
            if metric is not None:
                metrics.append(metric)
    return StrategyBundle(
        scope=StrategyScope(
            purpose=request.purpose,
            platform=request.platform,
            region=request.region,
            as_of=request.as_of,
            recent_days=request.recent_days,
            history_days=request.history_days,
            subjects=tuple(subjects),
        ),
        evidence=tuple(evidence),
        metrics=tuple(metrics),
        limitations=tuple(limitations),
        synthetic=synthetic is True,
    )
