"""Closed public projections for authenticated PostgreSQL report history."""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from game_market_intel.api.bff_report_cursor import decode_cursor, encode_cursor
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ReportId,
)
from game_market_intel.research_reports.published_results import (
    OPERATION_REPORT_FAMILY,
    AutomaticReportFamily,
    EligibleAutomaticReportOperation,
    PublishedAutomaticReportJson,
    RefinementKind,
)
from game_market_intel.research_reports.report_history_validation import (
    ARTIFACT_MAX_BYTES,
    require_report_id,
    require_utc,
)
from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryLineageV1,
    AutomaticReportHistoryLineageV2,
    AutomaticReportHistoryParentSnapshot,
    Sha256,
)
from game_market_intel.storage.report_history_page import (
    OwnedReportCapacity,
    OwnedReportPage,
)
from game_market_intel.storage.report_history_records import (
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportSummary,
)

MAX_LIST_RESPONSE_BYTES = 65_536
MAX_DETAIL_RESPONSE_BYTES = 16_777_216
MAX_SMALL_RESPONSE_BYTES = 16_384
_PUBLIC_JSON: TypeAdapter[PublishedAutomaticReportJson] = TypeAdapter(
    PublishedAutomaticReportJson
)


class _ClosedModel(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )

    def __repr__(self) -> str:
        return type(self).__name__ + "()"

    def __str__(self) -> str:
        return repr(self)


class BffReportSummary(_ClosedModel):
    report_id: ReportId
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    root_report_id: ReportId
    parent_report_id: ReportId | None
    generation_number: Annotated[int, Field(ge=0, le=1_000_000)]
    research_object_id: Annotated[str, Field(pattern=r"^game-[0-9a-f]{12}$")]
    research_object_title: Annotated[str, Field(min_length=1, max_length=200)]

    @model_validator(mode="after")
    def validate_summary(self) -> Self:
        require_utc(self.saved_at)
        require_utc(self.generated_at)
        for value in (self.report_id, self.root_report_id, self.parent_report_id):
            if value is not None:
                require_report_id(value)
        if OPERATION_REPORT_FAMILY[self.operation] != self.report_family:
            raise ValueError("Report summary is invalid.")
        if self.parent_report_id is None:
            if self.generation_number != 0 or self.root_report_id != self.report_id:
                raise ValueError("Report summary is invalid.")
        elif self.generation_number < 1 or self.report_id in (
            self.root_report_id,
            self.parent_report_id,
        ):
            raise ValueError("Report summary is invalid.")
        return self


class BffReportRetention(_ClosedModel):
    policy: Literal[
        "per_user_five_explicit_delete", "designated_test_account_explicit_delete"
    ] = "per_user_five_explicit_delete"
    retention_limit: Literal[5] | None = 5
    secure_erase_guaranteed: Literal[False] = False

    @model_validator(mode="after")
    def validate_limit(self) -> Self:
        if (self.policy == "designated_test_account_explicit_delete") != (
            self.retention_limit is None
        ):
            raise ValueError("Report capacity is invalid.")
        return self


class BffReportCapacityData(_ClosedModel):
    active_count: Annotated[int, Field(ge=0, le=9_007_199_254_740_991)]
    retention: BffReportRetention


class BffReportListData(BffReportCapacityData):
    reports: Annotated[tuple[BffReportSummary, ...], Field(max_length=5)]
    next_cursor: Annotated[str, Field(min_length=1, max_length=80)] | None = None

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        if len({item.report_id for item in self.reports}) != len(self.reports):
            raise ValueError("Report list is invalid.")
        # Stable sorts preserve exact datetime precision without float timestamps.
        ordered = sorted(self.reports, key=lambda item: item.report_id)
        ordered.sort(key=lambda item: item.saved_at, reverse=True)
        if tuple(ordered) != self.reports or self.active_count < len(self.reports):
            raise ValueError("Report list is invalid.")
        if self.next_cursor is not None:
            cursor = decode_cursor(self.next_cursor)
            if (
                len(self.reports) != 5
                or self.active_count <= 5
                or cursor.saved_at != self.reports[-1].saved_at
                or cursor.report_id != self.reports[-1].report_id
            ):
                raise ValueError("Report list is invalid.")
        return self


class BffReportArtifact(_ClosedModel):
    byte_count: Annotated[int, Field(ge=1, le=ARTIFACT_MAX_BYTES)]
    sha256: Sha256
    download_path: str


class BffReportArtifacts(_ClosedModel):
    model_config = ConfigDict(serialize_by_alias=True)
    markdown: BffReportArtifact
    json_artifact: BffReportArtifact = Field(alias="json")


class BffReportDetailData(_ClosedModel):
    summary: BffReportSummary
    metadata_version: Literal[1, 2]
    lineage_version: Literal[1, 2]
    refinement_kind: RefinementKind
    refinement_note: Annotated[str, Field(min_length=1, max_length=500)] | None
    parent_snapshot: AutomaticReportHistoryParentSnapshot | None
    markdown: str
    json_export: PublishedAutomaticReportJson
    artifacts: BffReportArtifacts

    @model_validator(mode="after")
    def validate_paths_and_versions(self) -> Self:
        if self.metadata_version != self.lineage_version:
            raise ValueError("Report detail is invalid.")
        for kind in ("markdown", "json"):
            artifact = (
                self.artifacts.markdown
                if kind == "markdown"
                else self.artifacts.json_artifact
            )
            if artifact.download_path != artifact_path(self.summary.report_id, kind):
                raise ValueError("Report artifact is invalid.")
        return self


class BffReportDeletedData(_ClosedModel):
    outcome: Literal["completed"] = "completed"
    operation: Literal["delete"] = "delete"
    report_id: ReportId


type BffReportErrorCode = Literal[
    "invalid_request",
    "forbidden",
    "authentication_required",
    "service_unavailable",
    "report_not_found",
    "market_version_unavailable",
    "image_not_saved",
    "image_expired",
    "image_denied",
    "image_changed",
    "image_cancelled",
    "image_invalid",
    "image_read_unavailable",
    "report_delete_uncertain",
    "report_delete_response_unavailable",
    "research_owner_risk_pending",
    "research_queue_full",
    "research_queue_duplicate",
    "research_queue_expired",
    "research_risk_capacity",
    "research_owner_risk_cooldown",
    "research_owner_risk_rate_limit",
    "research_risk_cooldown",
    "research_risk_budget",
    "pdf_busy",
    "pdf_limit",
    "pdf_unsupported",
    "pdf_unavailable",
    "not_found",
    "method_not_allowed",
]


class BffReportError(_ClosedModel):
    code: BffReportErrorCode


type BffReportData = (
    BffReportListData
    | BffReportCapacityData
    | BffReportDetailData
    | BffReportDeletedData
)


class BffReportEnvelope(_ClosedModel):
    data: BffReportData | None
    warnings: tuple[()] = ()
    errors: tuple[BffReportError, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def validate_closed_data(cls, value: object) -> object:
        if isinstance(value, dict):
            data = value.get("data")
            if data is not None and type(data) not in (
                BffReportListData,
                BffReportCapacityData,
                BffReportDetailData,
                BffReportDeletedData,
            ):
                raise ValueError("Report response data is invalid.")
        return value

    @model_validator(mode="after")
    def validate_envelope(self) -> Self:
        if (self.data is None and len(self.errors) != 1) or (
            self.data is not None and self.errors
        ):
            raise ValueError("Report response is invalid.")
        return self


def artifact_path(report_id: str, kind: str) -> str:
    require_report_id(report_id)
    if kind not in ("markdown", "json"):
        raise ValueError("Report artifact is invalid.")
    return f"/api/v1/reports/{report_id}/artifacts/{kind}"


def report_summary(value: OwnedAutomaticReportSummary, owner: UUID) -> BffReportSummary:
    if (
        type(value) is not OwnedAutomaticReportSummary
        or type(owner) is not UUID
        or type(value.owner_user_id) is not UUID
        or value.owner_user_id != owner
    ):
        raise ValueError("Report summary is unavailable.")
    return BffReportSummary(
        report_id=value.report_id,
        operation=value.operation,
        report_family=value.report_family,
        saved_at=value.saved_at,
        generated_at=value.generated_at,
        root_report_id=value.root_report_id,
        parent_report_id=value.parent_report_id,
        generation_number=value.generation_number,
        research_object_id=value.research_object_id,
        research_object_title=value.research_object_title,
    )


def report_list(value: object, owner: UUID) -> BffReportListData:
    if type(value) is not tuple or len(value) > 5:
        raise ValueError("Report list is unavailable.")
    return BffReportListData(
        reports=tuple(report_summary(item, owner) for item in value),
        active_count=len(value),
        retention=BffReportRetention(),
    )


def report_capacity(value: object, owner: UUID) -> BffReportCapacityData:
    if (
        type(value) is not OwnedReportCapacity
        or type(owner) is not UUID
        or value.policy.owner_user_id != owner
    ):
        raise ValueError("Report capacity is unavailable.")
    retention = (
        BffReportRetention(
            policy="designated_test_account_explicit_delete", retention_limit=None
        )
        if value.limit is None
        else BffReportRetention()
    )
    return BffReportCapacityData(active_count=value.active_count, retention=retention)


def report_page(value: object, owner: UUID) -> BffReportListData:
    if type(value) is not OwnedReportPage:
        raise ValueError("Report page is unavailable.")
    capacity = report_capacity(value.capacity, owner)
    return BffReportListData(
        reports=tuple(report_summary(item, owner) for item in value.reports),
        active_count=capacity.active_count,
        retention=capacity.retention,
        next_cursor=encode_cursor(value.next_cursor) if value.next_cursor else None,
    )


def report_detail(
    value: OwnedAutomaticReportDetail, owner: UUID, report_id: str
) -> BffReportDetailData:
    # The service has already validated the entire single-statement bundle.
    # This boundary binds its result and projects public bytes, without rerendering.
    if (
        type(value) is not OwnedAutomaticReportDetail
        or type(value.metadata_version) is not int
        or type(value.lineage_version) is not int
    ):
        raise ValueError("Report detail is unavailable.")
    summary = report_summary(value.report, owner)
    if summary.report_id != report_id:
        raise ValueError("Report detail is unavailable.")
    artifacts: dict[str, BffReportArtifact] = {}
    for kind, content, digest in (
        ("markdown", value.report_markdown_bytes, value.markdown_sha256),
        ("json", value.report_json_bytes, value.json_sha256),
    ):
        if (
            type(content) is not bytes
            or not 1 <= len(content) <= ARTIFACT_MAX_BYTES
            or hashlib.sha256(content).hexdigest() != digest
        ):
            raise ValueError("Report artifact is unavailable.")
        artifacts[kind] = BffReportArtifact(
            byte_count=len(content),
            sha256=digest,
            download_path=artifact_path(report_id, kind),
        )
    published = _PUBLIC_JSON.validate_json(value.report_json_bytes, strict=True)
    public_report = (
        published
        if isinstance(published, AutomaticResearchReportExport)
        else published.report
    )
    if (
        public_report.report_id != report_id
        or public_report.generated_at != summary.generated_at
    ):
        raise ValueError("Report detail is unavailable.")
    parent = (
        None
        if value.parent_snapshot_json is None
        else AutomaticReportHistoryParentSnapshot.model_validate_json(
            value.parent_snapshot_json, strict=True
        )
    )
    lineage_type = (
        AutomaticReportHistoryLineageV1
        if value.lineage_version == 1
        else AutomaticReportHistoryLineageV2
    )
    lineage_type(
        parent_report_id=summary.parent_report_id,
        root_report_id=summary.root_report_id,
        generation_number=summary.generation_number,
        refinement_kind=value.refinement_kind,
        refinement_note=value.refinement_note,
        parent_snapshot=parent,
        scope_sha256=value.scope_sha256,
    )
    return BffReportDetailData(
        summary=summary,
        metadata_version=value.metadata_version,
        lineage_version=value.lineage_version,
        refinement_kind=value.refinement_kind,
        refinement_note=value.refinement_note,
        parent_snapshot=parent,
        markdown=value.report_markdown_bytes.decode("utf-8", "strict"),
        json_export=published,
        artifacts=BffReportArtifacts(
            markdown=artifacts["markdown"], json=artifacts["json"]
        ),
    )
