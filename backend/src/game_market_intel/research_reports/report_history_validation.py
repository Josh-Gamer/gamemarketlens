"""Pure canonical validation for PostgreSQL report history; no storage IO."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import TypeAdapter

from game_market_intel.research_reports.joint_report import (
    JointReportExport,
    JointRunMetadata,
)
from game_market_intel.research_reports.published_results import (
    OPERATION_REPORT_FAMILY,
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    AutomaticReportSafeOperationMetadata,
    PersistedAutomaticReportCandidate,
    PublishedAutomaticReportJson,
    canonical_public_json_bytes,
    normalize_legacy_published_automatic_report,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER,
)
from game_market_intel.research_reports.selected_igdb_itad_export import (
    SelectedIgdbItadPriceSnapshotExport,
)
from game_market_intel.research_reports.selected_igdb_opencritic_export import (
    SelectedIgdbOpenCriticExport,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    SelectedIgdbWikidataResearchReportJsonExport,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryLineageV1,
    AutomaticReportHistoryLineageV2,
    AutomaticReportHistoryParentSnapshot,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportSummary,
    PreparedAutomaticReportPublication,
)

ARTIFACT_MAX_BYTES = 1_048_576
PROJECTION_MAX_BYTES = 262_144
PROJECTION_COLUMNS = (
    "research_object_metadata",
    "parent_snapshot",
    "regeneration_descriptor",
    "source_summary",
    "section_status_summary",
    "provider_summary",
    "safe_operation_metadata",
    "retention_metadata",
)
# Historical records retain their original policy and canonical artifact bytes.
HISTORICAL_RETENTION = (
    b'{"policy":"per_user_latest_five","retention_limit":5,'
    b'"secure_erase_guaranteed":false}'
)
RETENTION_METADATA = (
    b'{"policy":"per_user_five_explicit_delete","retention_limit":5,'
    b'"secure_erase_guaranteed":false}'
)
TEST_ACCOUNT_RETENTION = (
    b'{"policy":"designated_test_account_explicit_delete","retention_limit":null,'
    b'"secure_erase_guaranteed":false}'
)
_PUBLIC_JSON: TypeAdapter[PublishedAutomaticReportJson] = TypeAdapter(
    PublishedAutomaticReportJson
)
_OPERATION_METADATA: TypeAdapter[AutomaticReportSafeOperationMetadata] = TypeAdapter(
    AutomaticReportSafeOperationMetadata
)


def immutable_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8", "strict")


def require_utc(value: datetime) -> None:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() != UTC.utcoffset(value)
    ):
        raise PersistenceValidationError()


def require_report_id(report_id: str) -> None:
    if (
        not isinstance(report_id, str)
        or re.fullmatch(r"report-[0-9a-f]{12}", report_id) is None
    ):
        raise PersistenceValidationError()


def _projection(candidate: PersistedAutomaticReportCandidate) -> dict[str, Any]:
    return {
        "report_id": candidate.report_id,
        "operation": candidate.operation,
        "report_family": candidate.report_family,
        "public_schema_version": candidate.report.schema_version,
        "report_contract_version": candidate.report.report_contract_version,
        "outer_schema_version": (
            candidate.outer_report.schema_version
            if candidate.outer_report is not None
            else None
        ),
        "research_object_id": candidate.research_object.research_object_id,
        "research_object_title": candidate.research_object.title,
        "research_object_metadata": candidate.research_object.model_dump(mode="json"),
        "source_summary": [item.model_dump(mode="json") for item in candidate.sources],
        "section_status_summary": candidate.section_statuses.model_dump(mode="json"),
        "provider_summary": candidate.provider.model_dump(mode="json"),
        "safe_operation_metadata": candidate.operation_metadata.model_dump(mode="json"),
    }


def _jsonb_bytes(value: object) -> int:
    # PostgreSQL JSONB text uses spaces after commas/colons, literal UTF-8,
    # and cannot represent U+0000 in text projections.
    encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode(
        "utf-8", "strict"
    )
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str) and "\x00" in item:
            raise PersistenceValidationError()
        if isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return len(encoded)


def validate_projection_bounds(row: Mapping[str, Any]) -> None:
    total = 0
    for column in PROJECTION_COLUMNS:
        value = row.get(column)
        if value is None:
            continue
        if column == "source_summary":
            if not isinstance(value, list) or not 1 <= len(value) <= 12:
                raise PersistenceValidationError()
        elif not isinstance(value, dict):
            raise PersistenceValidationError()
        size = _jsonb_bytes(value)
        if size > PROJECTION_MAX_BYTES:
            raise PersistenceValidationError()
        total += size
    if total > PROJECTION_MAX_BYTES:
        raise PersistenceValidationError()


def _prepared(
    candidate: PersistedAutomaticReportCandidate,
) -> PreparedAutomaticReportPublication:
    if candidate.regeneration_descriptor is None:
        raise PersistenceValidationError()
    if (
        candidate.lineage_request.refinement_note is not None
        and "\x00" in candidate.lineage_request.refinement_note
    ):
        raise PersistenceValidationError()
    markdown = candidate.report_markdown_bytes
    public_json = candidate.report_json_bytes
    for content in (markdown, public_json):
        if (
            not isinstance(content, bytes)
            or not 1 <= len(content) <= ARTIFACT_MAX_BYTES
        ):
            raise PersistenceValidationError()
        content.decode("utf-8", "strict")
    projection = _projection(candidate)
    descriptor = candidate.regeneration_descriptor.model_dump(mode="json")
    validate_projection_bounds(
        {
            **projection,
            "regeneration_descriptor": descriptor,
            "retention_metadata": json.loads(RETENTION_METADATA),
        }
    )
    require_utc(candidate.report.generated_at)
    return PreparedAutomaticReportPublication(
        report_id=candidate.report_id,
        operation=candidate.operation,
        report_family=candidate.report_family,
        generated_at=candidate.report.generated_at,
        refinement_kind=candidate.lineage_request.refinement_kind,
        parent_report_id=candidate.lineage_request.parent_report_id,
        refinement_note=candidate.lineage_request.refinement_note,
        scope_sha256=candidate.scope_sha256,
        projection_json=immutable_json(projection),
        regeneration_descriptor_json=immutable_json(descriptor),
        report_markdown_bytes=markdown,
        report_json_bytes=public_json,
        markdown_byte_count=len(markdown),
        json_byte_count=len(public_json),
        markdown_sha256=hashlib.sha256(markdown).hexdigest(),
        json_sha256=hashlib.sha256(public_json).hexdigest(),
    )


def prepare_automatic_report_publication(
    request: AutomaticReportHistorySaveRequest,
) -> PreparedAutomaticReportPublication:
    """Copy and revalidate all nested input before any UoW is created."""
    try:
        if not isinstance(request, AutomaticReportHistorySaveRequest):
            raise ValueError
        copied = copy.deepcopy(request)
        validated = AutomaticReportHistorySaveRequest.model_validate_json(
            copied.model_dump_json(warnings="error"),
            strict=True,
        )
        return _prepared(normalize_published_automatic_report(validated))
    except (ValueError, TypeError, AttributeError, KeyError):
        raise PersistenceValidationError() from None


def _stored_candidate(
    row: Mapping[str, Any],
    markdown: bytes,
    public_json: bytes,
) -> PersistedAutomaticReportCandidate:
    markdown_text = markdown.decode("utf-8", "strict")
    public_json.decode("utf-8", "strict")
    published = _PUBLIC_JSON.validate_json(public_json, strict=True)
    if canonical_public_json_bytes(published) != public_json:
        raise ValueError
    report = (
        published.report
        if isinstance(
            published,
            (
                JointReportExport,
                SelectedIgdbWikidataResearchReportJsonExport,
                SelectedIgdbItadPriceSnapshotExport,
                SelectedIgdbOpenCriticExport,
            ),
        )
        else published
    )
    provider = report.provider_metadata
    run_model = (
        JointRunMetadata
        if isinstance(published, JointReportExport)
        else AutomaticReportRunMetadata
    )
    run = run_model.model_validate(
        {
            "schema_version": report.schema_version,
            "report_contract_version": report.report_contract_version,
            "report_id": report.report_id,
            "generated_at": report.generated_at,
            "provider": provider.provider,
            "provider_mode": provider.mode,
            "extractor_model": provider.extractor_model,
            "extractor_prompt_version": provider.extractor_prompt_version,
            "synthesizer_model": provider.synthesizer_model,
            "synthesizer_prompt_version": provider.synthesizer_prompt_version,
            "provider_call_count": provider.provider_call_count,
        }
    )
    operation_metadata = _OPERATION_METADATA.validate_json(
        immutable_json(row["safe_operation_metadata"]),
        strict=True,
    )
    lineage = AutomaticReportHistoryLineageRequest.model_validate(
        {
            "refinement_kind": row["refinement_kind"],
            "parent_report_id": row["parent_report_id"],
            "refinement_note": row["refinement_note"],
        },
        strict=True,
    )
    if row["metadata_version"] == 1:
        if not isinstance(run, AutomaticReportRunMetadata):
            raise ValueError("Joint metadata cannot use legacy lineage.")
        return normalize_legacy_published_automatic_report(
            operation=row["operation"],
            rendered_markdown=markdown_text,
            json_export=published,
            run_metadata=run,
            operation_metadata=operation_metadata,
            lineage=lineage,
        )
    descriptor = AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER.validate_json(
        immutable_json(row["regeneration_descriptor"]),
        strict=True,
    )
    return normalize_published_automatic_report(
        AutomaticReportHistorySaveRequest(
            operation=row["operation"],
            rendered_markdown=markdown_text,
            json_export=published,
            run_metadata=run,
            operation_metadata=operation_metadata,
            regeneration_descriptor=descriptor,
            lineage=lineage,
        )
    )


def validate_prepared_publication(prepared: PreparedAutomaticReportPublication) -> None:
    """Reject forged or inconsistent internal prepared values without IO."""
    try:
        if type(prepared) is not PreparedAutomaticReportPublication:
            raise ValueError
        projection = json.loads(prepared.projection_json)
        row = {
            **projection,
            "metadata_version": 2,
            "regeneration_descriptor": json.loads(
                prepared.regeneration_descriptor_json
            ),
            "refinement_kind": prepared.refinement_kind,
            "parent_report_id": prepared.parent_report_id,
            "refinement_note": prepared.refinement_note,
        }
        candidate = _stored_candidate(
            row,
            prepared.report_markdown_bytes,
            prepared.report_json_bytes,
        )
        if _prepared(candidate) != prepared:
            raise ValueError
    except (ValueError, TypeError, AttributeError, KeyError):
        raise PersistenceValidationError() from None


def _validate_identity(row: Mapping[str, Any], owner: UUID) -> None:
    if row["owner_user_id"] != owner or not isinstance(owner, UUID):
        raise ValueError
    for name in ("report_id", "root_report_id"):
        require_report_id(row[name])
    if row["parent_report_id"] is not None:
        require_report_id(row["parent_report_id"])
    if (
        row["operation"] not in OPERATION_REPORT_FAMILY
        or OPERATION_REPORT_FAMILY[row["operation"]] != row["report_family"]
        or (row["metadata_version"], row["lineage_version"]) not in ((1, 1), (2, 2))
        or type(row["metadata_version"]) is not int
        or type(row["lineage_version"]) is not int
        or type(row["generation_number"]) is not int
        or not 0 <= row["generation_number"] <= 1_000_000
        or re.fullmatch(r"[0-9a-f]{64}", row["scope_sha256"]) is None
        or re.fullmatch(r"game-[0-9a-f]{12}", row["research_object_id"]) is None
    ):
        raise ValueError
    expected_contract = (
        ("automatic_joint_game_report_v1", "joint_game_report_v1")
        if row["report_family"] == "joint_game_evidence"
        else ("automatic_research_report_v1", "general_game_report_v1")
    )
    if (row["public_schema_version"], row["report_contract_version"]) != (
        expected_contract
    ):
        raise ValueError
    if row["report_family"] == "joint_game_evidence" and (
        row["metadata_version"],
        row["lineage_version"],
    ) != (2, 2):
        raise ValueError
    outer = {
        "joint_game_evidence": "selected_joint_game_evidence_v1",
        "igdb_wikidata_game_profile": "selected_igdb_wikidata_research_report_v1",
        "igdb_itad_price_snapshot": "selected_igdb_itad_price_snapshot_v1",
        "igdb_opencritic_critic_evidence": (
            "selected_igdb_opencritic_critic_evidence_v1"
        ),
    }.get(row["report_family"])
    if row["outer_schema_version"] != outer:
        raise ValueError
    require_utc(row["saved_at"])
    require_utc(row["generated_at"])
    if row["refinement_kind"] == "initial":
        if (
            row["root_report_id"] != row["report_id"]
            or row["parent_report_id"] is not None
            or row["generation_number"] != 0
            or row["parent_snapshot"] is not None
        ):
            raise ValueError
    elif row["refinement_kind"] == "rerun_same_scope":
        if (
            row["parent_report_id"] is None
            or row["report_id"] in (row["parent_report_id"], row["root_report_id"])
            or row["generation_number"] < 1
        ):
            raise ValueError
    else:
        raise ValueError


def validate_retired_report(
    row: Mapping[str, Any],
    artifacts: Sequence[Mapping[str, Any]],
    owner: UUID,
) -> None:
    try:
        _validate_identity(row, owner)
        if (
            row["lifecycle_state"] not in ("user_deleted", "retention_evicted")
            or row["retirement_reason"] != row["lifecycle_state"]
            or row["research_object_title"] is not None
            or row["refinement_note"] is not None
            or any(row[column] is not None for column in PROJECTION_COLUMNS)
            or artifacts
        ):
            raise ValueError
        require_utc(row["retired_at"])
        if row["retired_at"] < row["saved_at"]:
            raise ValueError
    except (
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        PersistenceValidationError,
    ):
        raise AutomaticReportIntegrityError() from None


def validate_active_report(
    row: Mapping[str, Any],
    artifacts: Sequence[Mapping[str, Any]],
    owner: UUID,
) -> OwnedAutomaticReportDetail:
    """Validate one complete single-statement snapshot and retain stored BYTEA."""
    try:
        _validate_identity(row, owner)
        if (
            row["lifecycle_state"] != "active"
            or row["retired_at"] is not None
            or row["retirement_reason"] is not None
            or len(artifacts) != 2
            or {item["artifact_kind"] for item in artifacts} != {"markdown", "json"}
        ):
            raise ValueError
        content: dict[str, bytes] = {}
        hashes: dict[str, str] = {}
        for item in artifacts:
            kind = item["artifact_kind"]
            value = item["content"]
            media = (
                "application/json" if kind == "json" else "text/markdown; charset=utf-8"
            )
            if (
                item["owner_user_id"] != owner
                or item["report_id"] != row["report_id"]
                or type(value) is not bytes
                or not 1 <= len(value) <= ARTIFACT_MAX_BYTES
                or type(item["byte_count"]) is not int
                or item["byte_count"] != len(value)
                or item["media_type"] != media
                or item["sha256"] != hashlib.sha256(value).hexdigest()
                or item["created_at"] != row["saved_at"]
            ):
                raise ValueError
            require_utc(item["created_at"])
            content[kind] = value
            hashes[kind] = item["sha256"]
        candidate = _stored_candidate(row, content["markdown"], content["json"])
        projection = _projection(candidate)
        if (
            any(row[key] != value for key, value in projection.items())
            or candidate.report.generated_at != row["generated_at"]
            or candidate.scope_sha256 != row["scope_sha256"]
            or candidate.report_markdown_bytes != content["markdown"]
            or candidate.report_json_bytes != content["json"]
            or row["retention_metadata"]
            not in (
                json.loads(RETENTION_METADATA),
                json.loads(HISTORICAL_RETENTION),
                json.loads(TEST_ACCOUNT_RETENTION),
            )
            or (
                row["metadata_version"] == 1
                and row["regeneration_descriptor"] is not None
            )
        ):
            raise ValueError
        validate_projection_bounds(row)
        lineage_model = (
            AutomaticReportHistoryLineageV1
            if row["lineage_version"] == 1
            else AutomaticReportHistoryLineageV2
        )
        lineage = lineage_model.model_validate_json(
            immutable_json(
                {
                    key: row[key]
                    for key in (
                        "lineage_version",
                        "parent_report_id",
                        "root_report_id",
                        "generation_number",
                        "refinement_kind",
                        "refinement_note",
                        "parent_snapshot",
                        "scope_sha256",
                    )
                }
            ),
            strict=True,
        )
        snapshot = lineage.parent_snapshot
        if snapshot is not None and (
            snapshot.operation != row["operation"]
            or snapshot.report_family != row["report_family"]
        ):
            raise ValueError
        return OwnedAutomaticReportDetail(
            report=OwnedAutomaticReportSummary(
                owner_user_id=owner,
                report_id=candidate.report_id,
                operation=candidate.operation,
                report_family=candidate.report_family,
                saved_at=row["saved_at"],
                generated_at=candidate.report.generated_at,
                root_report_id=row["root_report_id"],
                parent_report_id=row["parent_report_id"],
                generation_number=row["generation_number"],
                research_object_id=candidate.research_object.research_object_id,
                research_object_title=candidate.research_object.title,
            ),
            metadata_version=cast(Literal[1, 2], row["metadata_version"]),
            lineage_version=cast(Literal[1, 2], row["lineage_version"]),
            refinement_kind=candidate.lineage_request.refinement_kind,
            refinement_note=candidate.lineage_request.refinement_note,
            scope_sha256=candidate.scope_sha256,
            projection_json=immutable_json(projection),
            parent_snapshot_json=(
                None
                if snapshot is None
                else immutable_json(snapshot.model_dump(mode="json"))
            ),
            regeneration_descriptor_json=(
                None
                if candidate.regeneration_descriptor is None
                else immutable_json(
                    candidate.regeneration_descriptor.model_dump(mode="json")
                )
            ),
            report_markdown_bytes=content["markdown"],
            report_json_bytes=content["json"],
            markdown_sha256=hashes["markdown"],
            json_sha256=hashes["json"],
        )
    except (
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        PersistenceValidationError,
    ):
        raise AutomaticReportIntegrityError() from None


def publication_matches(
    prepared: PreparedAutomaticReportPublication,
    detail: OwnedAutomaticReportDetail,
) -> bool:
    """Compare request-controlled values; saved time/root/snapshot stay fixed."""
    return (
        detail.metadata_version == 2
        and detail.lineage_version == 2
        and detail.report.report_id == prepared.report_id
        and detail.report.operation == prepared.operation
        and detail.report.report_family == prepared.report_family
        and detail.report.generated_at == prepared.generated_at
        and detail.report.parent_report_id == prepared.parent_report_id
        and detail.refinement_kind == prepared.refinement_kind
        and detail.refinement_note == prepared.refinement_note
        and detail.scope_sha256 == prepared.scope_sha256
        and detail.projection_json == prepared.projection_json
        and detail.regeneration_descriptor_json == prepared.regeneration_descriptor_json
        and detail.report_markdown_bytes == prepared.report_markdown_bytes
        and detail.report_json_bytes == prepared.report_json_bytes
        and detail.markdown_sha256 == prepared.markdown_sha256
        and detail.json_sha256 == prepared.json_sha256
    )


def parent_snapshot_json(parent: OwnedAutomaticReportDetail) -> bytes:
    report = parent.report
    snapshot = AutomaticReportHistoryParentSnapshot(
        report_id=report.report_id,
        root_report_id=report.root_report_id,
        generation_number=report.generation_number,
        operation=report.operation,
        report_family=report.report_family,
        saved_at=report.saved_at,
        generated_at=report.generated_at,
        research_object_id=report.research_object_id,
        research_object_title=report.research_object_title,
        scope_sha256=parent.scope_sha256,
    )
    return immutable_json(snapshot.model_dump(mode="json"))
