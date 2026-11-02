"""Permission-closed commercial material for report, PDF and model composition.

Only the owning service may pass a validated saved phase. This deterministic
projection neither publishes a report nor grants collection/model authority.
Execution expiry does not expire lawful saved reading; external custody does.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticProjectionOutcome,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, Key, fingerprint
from game_market_intel.sources.gamalytic_countries import GamalyticCountries
from game_market_intel.sources.gamalytic_detail import (
    GamalyticDetailSnapshot,
    GamalyticEstimate,
    GamalyticField,
)
from game_market_intel.sources.itad_projection import Closed

type CommercialChannel = Literal["model", "web", "pdf"]


class GamalyticProvenance(Closed):
    source_id: Key
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    name: str | None = Field(min_length=1, max_length=300)
    snapshot_sha256: Hash
    response_sha256: Hash
    retrieved_at: datetime
    provider_as_of: Literal["not_supplied"] = "not_supplied"
    platform: Literal["Steam"] = "Steam"
    geographic_coverage: Literal["not_supplied"] = "not_supplied"
    capture_extent: Literal["bounded_projection_only"] = "bounded_projection_only"
    _utc = field_validator("retrieved_at")(utc)


class GamalyticDescriptionPresentation(Closed):
    evidence_id: Key
    source_id: Key
    text: str = Field(min_length=1, max_length=1024)
    locator: Literal["/description"] = "/description"
    section: Literal["product_positioning"] = "product_positioning"
    extent: Literal["short_description"] = "short_description"
    nature: Literal["supplier_description"] = "supplier_description"


class GamalyticMetricPresentation(Closed):
    evidence_id: Key
    source_id: Key
    estimate: GamalyticEstimate
    unit: Literal["copies", "players", "owners", "hours"]
    locator: str
    section: Literal["commercial_performance", "playing_investment"]

    @model_validator(mode="after")
    def exact_unit(self) -> Self:
        if (
            self.unit != self.estimate.qualified_unit
            or self.locator != self.estimate.locator
            or self.section
            != (
                "playing_investment"
                if self.estimate.field == "avgPlaytime"
                else "commercial_performance"
            )
        ):
            raise ValueError("Commercial metric unit or report purpose differs.")
        return self


class GamalyticCountryDistribution(Closed):
    evidence_id: Key
    source_id: Key
    outcome: GamalyticCountries
    locator: Literal["/countryData"] = "/countryData"


class GamalyticFieldGap(Closed):
    field: GamalyticField | Literal["countryData"]
    reason: Literal[
        "not_returned", "null", "invalid", "currency_unverified", "purpose_withheld"
    ]


class GamalyticSubjectPresentation(Closed):
    subject_id: Key
    state: Literal[
        "available", "no_qualified_material", "failed", "not_collected", "withheld"
    ]
    reason: str | None = Field(default=None, min_length=1, max_length=80)
    source: GamalyticProvenance | None = None
    description: GamalyticDescriptionPresentation | None = None
    metrics: tuple[GamalyticMetricPresentation, ...] = Field(default=(), max_length=4)
    countries: GamalyticCountryDistribution | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    field_gaps: tuple[GamalyticFieldGap, ...] = Field(default=(), max_length=8)


class GamalyticPresentation(Closed):
    version: Literal["gamalytic-material-v1"] = "gamalytic-material-v1"
    saved_sha256: Hash
    phase: Literal["commercial_target", "commercial_comparisons"]
    completed_at: datetime
    discovery_unavailable: bool
    subjects: tuple[GamalyticSubjectPresentation, ...] = Field(max_length=5)


def _reference(snapshot: GamalyticDetailSnapshot, field: str) -> str:
    return (
        "e-gamalytic-"
        + fingerprint([fingerprint(snapshot.model_dump(mode="json")), field])[:24]
    )


def _subject(
    record: GamalyticCollectionRecord, channel: CommercialChannel, now: datetime
) -> GamalyticSubjectPresentation:
    binding, receipt, snapshot = record.binding, record.receipt, record.snapshot
    subject = binding.request.subject_id
    outcome = receipt.outcome
    if receipt.state == "dispatched":
        # A V2 saved phase explicitly omits this unknown call. No result, cost,
        # quota refund or new collection authority is inferred from the gap.
        return GamalyticSubjectPresentation(
            subject_id=subject,
            state="not_collected",
            reason="collection_result_unknown",
        )
    if outcome is None:
        raise ValueError("Saved commercial outcome is missing.")
    if not isinstance(outcome, GamalyticProjectionOutcome):
        return GamalyticSubjectPresentation(
            subject_id=subject,
            state="not_collected" if receipt.state == "released" else "failed",
            reason=outcome.reason,
        )
    assert snapshot is not None  # Full record validation already checked this graph.
    permission = binding.permission
    if channel == "model" and (
        permission.expires_at is None or now >= permission.expires_at
    ):
        raise ValueError("Commercial model-use authority is unavailable.")
    if permission.retention_until is not None and now >= permission.retention_until:
        return GamalyticSubjectPresentation(
            subject_id=subject, state="withheld", reason="retention_expired"
        )
    text_allowed = (
        permission.model_text
        if channel == "model"
        else permission.display
        if channel == "web"
        else permission.export
    )
    metrics_allowed = permission.model_metrics if channel == "model" else text_allowed
    if not text_allowed and not metrics_allowed:
        return GamalyticSubjectPresentation(
            subject_id=subject, state="withheld", reason="purpose_withheld"
        )
    source = GamalyticProvenance(
        source_id="s-gamalytic-" + str(binding.request.steam_app_id),
        steam_app_id=binding.request.steam_app_id,
        name=snapshot.name if text_allowed else None,
        snapshot_sha256=fingerprint(snapshot.model_dump(mode="json")),
        response_sha256=snapshot.response_sha256,
        retrieved_at=snapshot.retrieved_at,
    )
    gaps = [
        GamalyticFieldGap(field=row.field, reason=row.reason)
        for row in snapshot.omissions
    ]
    description = None
    if snapshot.description is not None:
        if text_allowed:
            description = GamalyticDescriptionPresentation(
                evidence_id=_reference(snapshot, "description"),
                source_id=source.source_id,
                text=snapshot.description,
            )
        else:
            gaps.append(
                GamalyticFieldGap(field="description", reason="purpose_withheld")
            )
    metrics = []
    for row in snapshot.estimates:
        if not metrics_allowed or row.qualified_unit is None:
            gaps.append(
                GamalyticFieldGap(
                    field=row.field,
                    reason="purpose_withheld"
                    if not metrics_allowed
                    else "currency_unverified",
                )
            )
            continue
        metrics.append(
            GamalyticMetricPresentation(
                evidence_id=_reference(snapshot, row.field),
                source_id=source.source_id,
                estimate=row,
                unit=row.qualified_unit,
                locator=row.locator,
                section="playing_investment"
                if row.field == "avgPlaytime"
                else "commercial_performance",
            )
        )
    countries = None
    if snapshot.countries is not None:
        if metrics_allowed:
            countries = GamalyticCountryDistribution(
                evidence_id=_reference(snapshot, "countryData"),
                source_id=source.source_id,
                outcome=snapshot.countries,
            )
        else:
            gaps.append(
                GamalyticFieldGap(field="countryData", reason="purpose_withheld")
            )
    return GamalyticSubjectPresentation(
        subject_id=subject,
        state="available"
        if description is not None or metrics or (countries and countries.outcome.rows)
        else "no_qualified_material",
        source=source,
        description=description,
        metrics=tuple(metrics),
        countries=countries,
        field_gaps=tuple(gaps),
    )


def present_gamalytic_phase(
    value: GamalyticPhaseResult,
    *,
    owner_user_id: UUID,
    channel: CommercialChannel,
    now: datetime,
    check: Callable[[], None],
) -> GamalyticPresentation:
    """Use only exact saved results; names and identity alone are not report facts.

    A model caller must separately validate its current purpose and execution;
    a reader caller checks present access/revocation. No private binding, quota,
    operation, request or authorization reference is copied into the output.
    """
    check()
    utc(now)
    saved = GamalyticPhaseResult.model_validate_json(value.model_dump_json())
    if (
        saved.binding.owner_user_id != owner_user_id
        or now < saved.completed_at
        or channel not in {"model", "web", "pdf"}
    ):
        raise ValueError("Owned commercial report material is unavailable.")
    preview = saved.binding.preview
    records = {row.binding.request.subject_id: row for row in saved.records}
    subjects = (
        (("subject-0", preview.omission),)
        if isinstance(preview, AutomaticGamalyticTarget)
        else tuple((f"igdb-{row.igdb_id}", row.omission) for row in preview.subjects)
    )
    rows = []
    for subject, omission in subjects:
        check()
        reason: str | None = omission
        if reason is None and subject not in records:
            # Only a sealed expiry outcome may prove that a bound call never
            # acquired a journal. Missing ordinary results remain invalid.
            if saved.version != "gamalytic-phase-result-v3":
                raise ValueError("Saved commercial call is missing.")
            reason = "source_phase_expired"
        rows.append(
            GamalyticSubjectPresentation(
                subject_id=subject, state="not_collected", reason=reason
            )
            if reason is not None
            else _subject(records[subject], channel, now)
        )
    result = GamalyticPresentation(
        saved_sha256=saved.sha256,
        phase="commercial_target"
        if isinstance(preview, AutomaticGamalyticTarget)
        else "commercial_comparisons",
        completed_at=saved.completed_at,
        discovery_unavailable=False
        if isinstance(preview, AutomaticGamalyticTarget)
        else preview.discovery_unavailable,
        subjects=tuple(rows),
    )
    check()
    return result
