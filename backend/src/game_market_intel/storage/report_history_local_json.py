"""Explicit-root immutable local storage for successful automatic reports."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import TypeVar, cast

from pydantic import BaseModel, TypeAdapter, ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.models import AutomaticResearchReportExport
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    AutomaticReportSectionStatusSummary,
    PersistedAutomaticReportCandidate,
    PublishedAutomaticReportJson,
    canonical_public_json_bytes,
    normalize_legacy_published_automatic_report,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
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
from game_market_intel.storage.errors import (
    AutomaticReportHistoryCleanupError,
    AutomaticReportHistoryConflictError,
    AutomaticReportHistoryNotFoundError,
    AutomaticReportHistoryRegenerationUnavailableError,
    AutomaticReportHistoryValidationError,
    AutomaticReportHistoryVersionError,
    AutomaticReportHistoryWriteError,
)
from game_market_intel.storage.report_history_models import (
    CURRENT_REPORT_HISTORY_INDEX_VERSION,
    CURRENT_REPORT_HISTORY_MANIFEST_VERSION,
    CURRENT_REPORT_HISTORY_TRANSACTION_VERSION,
    REPORT_HISTORY_RETENTION_LIMIT,
    AutomaticReportHistoryArtifactDescriptor,
    AutomaticReportHistoryIndex,
    AutomaticReportHistoryIndexEntry,
    AutomaticReportHistoryLineageV2,
    AutomaticReportHistoryManifest,
    AutomaticReportHistoryParentSnapshot,
    AutomaticReportHistoryResultMetadataRecord,
    AutomaticReportHistoryResultMetadataV1,
    AutomaticReportHistoryResultMetadataV2,
    AutomaticReportHistoryRetentionMetadata,
    AutomaticReportHistoryTransactionManifest,
)

MANIFEST_MAX_BYTES = 64 * 1024
RESULT_METADATA_MAX_BYTES = 256 * 1024
REPORT_MARKDOWN_MAX_BYTES = 1024 * 1024
REPORT_JSON_MAX_BYTES = 1024 * 1024
INDEX_MAX_BYTES = 256 * 1024
TRANSACTION_MAX_BYTES = 64 * 1024

_REPORT_ID = re.compile(r"^report-[0-9a-f]{12}$")
_TRANSACTION_ID = re.compile(r"^txn-[0-9a-f]{32}$")
_WINDOWS_EXTENDED_PATH_PREFIX = "\\\\?\\"
_WINDOWS_EXTENDED_UNC_PREFIX = "\\\\?\\UNC\\"
_WINDOWS_UNSUPPORTED_PATH_PREFIXES = ("\\\\.\\", "\\??\\", "\\Device\\")
_PUBLIC_JSON_ADAPTER: TypeAdapter[PublishedAutomaticReportJson] = TypeAdapter(
    PublishedAutomaticReportJson
)

_LOCK_REGISTRY_GUARD = threading.Lock()
_LOCK_REGISTRY: dict[str, threading.RLock] = {}


def _root_lock(path: Path) -> threading.RLock:
    key = os.path.normcase(str(path.resolve(strict=False)))
    with _LOCK_REGISTRY_GUARD:
        return _LOCK_REGISTRY.setdefault(key, threading.RLock())


def _windows_path_for_containment(path: PureWindowsPath) -> PureWindowsPath:
    text = str(path)
    folded = text.casefold()
    if folded.startswith(_WINDOWS_EXTENDED_UNC_PREFIX.casefold()):
        return PureWindowsPath("\\\\" + text[len(_WINDOWS_EXTENDED_UNC_PREFIX) :])
    if folded.startswith(_WINDOWS_EXTENDED_PATH_PREFIX.casefold()):
        ordinary = text[len(_WINDOWS_EXTENDED_PATH_PREFIX) :]
        if (
            len(ordinary) >= 3
            and ordinary[0].isascii()
            and ordinary[0].isalpha()
            and ordinary[1] == ":"
            and ordinary[2] in {"\\", "/"}
        ):
            return PureWindowsPath(ordinary)
        raise ValueError("Unsupported Windows path namespace.")
    if any(
        folded.startswith(prefix.casefold())
        for prefix in _WINDOWS_UNSUPPORTED_PATH_PREFIXES
    ):
        raise ValueError("Unsupported Windows path namespace.")
    return path


@dataclass(frozen=True)
class StoredAutomaticReportBundle:
    manifest: AutomaticReportHistoryManifest
    metadata: AutomaticReportHistoryResultMetadataRecord
    report_markdown_bytes: bytes
    report_json_bytes: bytes


@dataclass(frozen=True)
class StoredAutomaticReportSummary:
    entry: AutomaticReportHistoryIndexEntry
    metadata: AutomaticReportHistoryResultMetadataRecord


@dataclass(frozen=True)
class StoredAutomaticReportDetail:
    entry: AutomaticReportHistoryIndexEntry
    bundle: StoredAutomaticReportBundle
    cleanup_pending: bool


@dataclass(frozen=True)
class AutomaticReportHistoryStorageList:
    records: tuple[StoredAutomaticReportSummary, ...]
    cleanup_pending: bool


@dataclass(frozen=True)
class AutomaticReportHistoryStorageSaveResult:
    created: bool
    idempotent_replay: bool
    committed: bool
    cleanup_pending: bool
    record: StoredAutomaticReportSummary
    evicted_report_id: str | None


@dataclass(frozen=True)
class AutomaticReportHistoryStorageDeleteResult:
    committed: bool
    cleanup_pending: bool
    deleted_report_id: str


@dataclass(frozen=True)
class AutomaticReportHistoryStorageReconciliationResult:
    recovered_precommit_count: int
    completed_postcommit_count: int
    cleanup_pending: bool


@dataclass(frozen=True)
class _LoadedState:
    index: AutomaticReportHistoryIndex
    index_bytes: bytes | None
    bundles: dict[str, StoredAutomaticReportBundle]
    cleanup_pending: bool
    pending_transaction: AutomaticReportHistoryTransactionManifest | None


ModelT = TypeVar("ModelT", bound=BaseModel)


class AutomaticReportHistoryStorage:
    """Own immutable report bundles below one explicit backend filesystem root."""

    def __init__(
        self,
        storage_root: Path,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(storage_root, Path):
            raise TypeError("Automatic-report history requires an explicit Path root.")
        self._root = storage_root.resolve(strict=False)
        self._history_root = self._root / "automatic-reports"
        self._reports_root = self._history_root / "reports"
        self._transactions_root = self._history_root / ".transactions"
        self._deletions_root = self._history_root / ".deletions"
        self._index_path = self._history_root / "index.json"
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = _root_lock(self._history_root)

    def save(
        self, candidate: PersistedAutomaticReportCandidate
    ) -> AutomaticReportHistoryStorageSaveResult:
        if candidate.report_family in {
            "igdb_itad_price_snapshot",
            "igdb_opencritic_critic_evidence",
        }:
            raise AutomaticReportHistoryValidationError(
                "This report family requires protected PostgreSQL publication."
            )
        with self._lock:
            self._reconcile_locked()
            state = self._load_state(allow_postcommit_residue=False)
            existing = state.bundles.get(candidate.report_id)
            if existing is not None:
                if self._is_exact_replay(candidate, existing):
                    entry = self._entry_for(state.index, candidate.report_id)
                    return AutomaticReportHistoryStorageSaveResult(
                        created=False,
                        idempotent_replay=True,
                        committed=True,
                        cleanup_pending=False,
                        record=StoredAutomaticReportSummary(entry, existing.metadata),
                        evicted_report_id=None,
                    )
                raise AutomaticReportHistoryConflictError(
                    "An active report ID already has different persisted content."
                )

            saved_at = self._validated_now()
            lineage = self._build_lineage(candidate, state)
            metadata = self._result_metadata(candidate, saved_at, lineage)
            bundle_bytes, manifest = self._bundle_bytes(candidate, metadata)
            entry = self._index_entry(manifest, bundle_bytes["manifest.json"])
            report_id_ordered = sorted(
                (*state.index.active_records, entry),
                key=lambda item: item.report_id,
            )
            ordered = sorted(
                report_id_ordered,
                key=lambda item: item.saved_at,
                reverse=True,
            )
            retained = tuple(ordered[:REPORT_HISTORY_RETENTION_LIMIT])
            candidate_index = AutomaticReportHistoryIndex(active_records=retained)
            evicted = next(
                (
                    item
                    for item in state.index.active_records
                    if item.report_id not in {record.report_id for record in retained}
                ),
                None,
            )
            if entry.report_id not in {record.report_id for record in retained}:
                raise AutomaticReportHistoryValidationError(
                    "The new report could not enter the canonical latest-five index."
                )
            transaction = self._save_transaction(
                state,
                candidate_index,
                entry,
                evicted,
                manifest,
            )
            committed = False
            try:
                self._write_transaction(transaction, candidate_index)
                self._write_staging_bundle(transaction, bundle_bytes)
                self._validate_staging_bundle(transaction, entry)
                self._publish_new_bundle(transaction)
                self._commit_index(transaction, candidate_index)
                committed = True
            except AutomaticReportHistoryValidationError:
                if not committed:
                    self._rollback_precommit(transaction)
                raise
            except OSError as exc:
                if not committed:
                    try:
                        self._rollback_precommit(transaction)
                    except AutomaticReportHistoryValidationError:
                        raise
                    raise AutomaticReportHistoryWriteError(
                        "The automatic-report history save was not committed."
                    ) from exc
                return AutomaticReportHistoryStorageSaveResult(
                    created=True,
                    idempotent_replay=False,
                    committed=True,
                    cleanup_pending=True,
                    record=StoredAutomaticReportSummary(entry, metadata),
                    evicted_report_id=(evicted.report_id if evicted else None),
                )

            try:
                self._complete_postcommit(transaction)
                cleanup_pending = False
            except (OSError, AutomaticReportHistoryCleanupError):
                cleanup_pending = True
            return AutomaticReportHistoryStorageSaveResult(
                created=True,
                idempotent_replay=False,
                committed=True,
                cleanup_pending=cleanup_pending,
                record=StoredAutomaticReportSummary(entry, metadata),
                evicted_report_id=evicted.report_id if evicted else None,
            )

    def list(self) -> AutomaticReportHistoryStorageList:
        with self._lock:
            state = self._load_state(allow_postcommit_residue=True)
            return AutomaticReportHistoryStorageList(
                records=tuple(
                    StoredAutomaticReportSummary(
                        entry,
                        state.bundles[entry.report_id].metadata,
                    )
                    for entry in state.index.active_records
                ),
                cleanup_pending=state.cleanup_pending,
            )

    def read(self, report_id: str) -> StoredAutomaticReportDetail:
        self._validate_report_id(report_id)
        with self._lock:
            state = self._load_state(allow_postcommit_residue=True)
            bundle = state.bundles.get(report_id)
            if bundle is None:
                raise AutomaticReportHistoryNotFoundError(
                    "The requested automatic report is not active."
                )
            return StoredAutomaticReportDetail(
                entry=self._entry_for(state.index, report_id),
                bundle=bundle,
                cleanup_pending=state.cleanup_pending,
            )

    def read_regeneration_descriptor(
        self, report_id: str
    ) -> AutomaticReportRegenerationDescriptor:
        detail = self.read(report_id)
        metadata = detail.bundle.metadata
        if not isinstance(metadata, AutomaticReportHistoryResultMetadataV2):
            raise AutomaticReportHistoryRegenerationUnavailableError(
                "Same-scope regeneration is unavailable for this history record."
            )
        return metadata.regeneration_descriptor

    def delete(self, report_id: str) -> AutomaticReportHistoryStorageDeleteResult:
        self._validate_report_id(report_id)
        with self._lock:
            self._reconcile_locked()
            state = self._load_state(allow_postcommit_residue=False)
            target = next(
                (
                    entry
                    for entry in state.index.active_records
                    if entry.report_id == report_id
                ),
                None,
            )
            if target is None:
                raise AutomaticReportHistoryNotFoundError(
                    "The requested automatic report is not active."
                )
            candidate_index = AutomaticReportHistoryIndex(
                active_records=tuple(
                    entry
                    for entry in state.index.active_records
                    if entry.report_id != report_id
                )
            )
            transaction = self._delete_transaction(state, candidate_index, target)
            committed = False
            try:
                self._write_transaction(transaction, candidate_index)
                self._commit_index(transaction, candidate_index)
                committed = True
            except AutomaticReportHistoryValidationError:
                if not committed:
                    self._rollback_precommit(transaction)
                raise
            except OSError as exc:
                if not committed:
                    self._rollback_precommit(transaction)
                    raise AutomaticReportHistoryWriteError(
                        "The automatic-report history delete was not committed."
                    ) from exc
                return AutomaticReportHistoryStorageDeleteResult(
                    committed=True,
                    cleanup_pending=True,
                    deleted_report_id=report_id,
                )
            try:
                self._complete_postcommit(transaction)
                cleanup_pending = False
            except (OSError, AutomaticReportHistoryCleanupError):
                cleanup_pending = True
            return AutomaticReportHistoryStorageDeleteResult(
                committed=True,
                cleanup_pending=cleanup_pending,
                deleted_report_id=report_id,
            )

    def reconcile(self) -> AutomaticReportHistoryStorageReconciliationResult:
        with self._lock:
            return self._reconcile_locked()

    def _reconcile_locked(
        self,
    ) -> AutomaticReportHistoryStorageReconciliationResult:
        self._assert_safe_tree()
        transactions = self._transaction_manifests()
        if not transactions:
            self._load_state(allow_postcommit_residue=False)
            return AutomaticReportHistoryStorageReconciliationResult(0, 0, False)
        if len(transactions) != 1:
            raise AutomaticReportHistoryValidationError(
                "Multiple unresolved history transactions are contradictory."
            )
        transaction = transactions[0]
        current_bytes = self._read_index_bytes_optional()
        current_hash = _sha256(current_bytes) if current_bytes is not None else None
        candidate_bytes = self._read_internal_bytes(
            self._from_relative(transaction.candidate_index_relative_path),
            INDEX_MAX_BYTES,
            "candidate history index",
        )
        if _sha256(candidate_bytes) != transaction.candidate_index_sha256:
            raise AutomaticReportHistoryValidationError(
                "A history transaction candidate index hash is invalid."
            )
        self._parse_internal_model(
            candidate_bytes,
            AutomaticReportHistoryIndex,
            "index_version",
            CURRENT_REPORT_HISTORY_INDEX_VERSION,
            "candidate history index",
        )
        if current_hash == transaction.pre_index_sha256:
            self._rollback_precommit(transaction)
            self._load_state(allow_postcommit_residue=False)
            return AutomaticReportHistoryStorageReconciliationResult(1, 0, False)
        if current_hash == transaction.candidate_index_sha256:
            try:
                self._complete_postcommit(transaction)
            except (OSError, AutomaticReportHistoryValidationError) as exc:
                raise AutomaticReportHistoryCleanupError(
                    "Committed automatic-report cleanup is still pending."
                ) from exc
            self._load_state(allow_postcommit_residue=False)
            return AutomaticReportHistoryStorageReconciliationResult(0, 1, False)
        raise AutomaticReportHistoryValidationError(
            "A history transaction cannot be reconciled with the active index."
        )

    def _load_state(self, *, allow_postcommit_residue: bool) -> _LoadedState:
        self._assert_safe_tree()
        index_bytes = self._read_index_bytes_optional()
        transactions = self._transaction_manifests()
        if index_bytes is None:
            if transactions:
                raise AutomaticReportHistoryValidationError(
                    "History has transaction artifacts but no active index."
                )
            if not self._is_valid_empty_store():
                raise AutomaticReportHistoryValidationError(
                    "History artifacts exist without an active index."
                )
            return _LoadedState(
                index=AutomaticReportHistoryIndex(),
                index_bytes=None,
                bundles={},
                cleanup_pending=False,
                pending_transaction=None,
            )
        index = self._parse_internal_model(
            index_bytes,
            AutomaticReportHistoryIndex,
            "index_version",
            CURRENT_REPORT_HISTORY_INDEX_VERSION,
            "history index",
        )
        pending = None
        cleanup_pending = False
        if transactions:
            if len(transactions) != 1:
                raise AutomaticReportHistoryValidationError(
                    "Multiple unresolved history transactions are contradictory."
                )
            pending = transactions[0]
            self._validate_transaction_candidate(pending)
            current_hash = _sha256(index_bytes)
            if current_hash != pending.candidate_index_sha256:
                raise AutomaticReportHistoryValidationError(
                    "Only a recognized committed cleanup may accompany reads."
                )
            if not allow_postcommit_residue:
                raise AutomaticReportHistoryCleanupError(
                    "Committed automatic-report cleanup must finish before mutation."
                )
            cleanup_pending = True

        bundles: dict[str, StoredAutomaticReportBundle] = {}
        for entry in index.active_records:
            bundles[entry.report_id] = self._read_bundle(entry)
        self._validate_tree_authority(index, pending)
        return _LoadedState(
            index=index,
            index_bytes=index_bytes,
            bundles=bundles,
            cleanup_pending=cleanup_pending,
            pending_transaction=pending,
        )

    def _read_bundle(
        self,
        entry: AutomaticReportHistoryIndexEntry,
        bundle_dir: Path | None = None,
    ) -> StoredAutomaticReportBundle:
        bundle_dir = bundle_dir or self._report_dir(entry.report_id)
        if not bundle_dir.is_dir():
            raise AutomaticReportHistoryValidationError(
                "An active history bundle is missing."
            )
        names = {child.name for child in bundle_dir.iterdir()}
        if names != {
            "manifest.json",
            "result-metadata.json",
            "report.md",
            "report.json",
        }:
            raise AutomaticReportHistoryValidationError(
                "An automatic-report bundle has missing or unknown files."
            )
        manifest_bytes = self._bounded_read(
            bundle_dir / "manifest.json", MANIFEST_MAX_BYTES, "history manifest"
        )
        if (
            len(manifest_bytes) != entry.manifest_byte_count
            or _sha256(manifest_bytes) != entry.manifest_sha256
        ):
            raise AutomaticReportHistoryValidationError(
                "The active history manifest does not match its index entry."
            )
        manifest = self._parse_internal_model(
            manifest_bytes,
            AutomaticReportHistoryManifest,
            "manifest_version",
            CURRENT_REPORT_HISTORY_MANIFEST_VERSION,
            "history manifest",
        )
        self._validate_entry_manifest(entry, manifest)
        artifact_bytes: dict[str, bytes] = {}
        limits = {
            "result-metadata.json": RESULT_METADATA_MAX_BYTES,
            "report.md": REPORT_MARKDOWN_MAX_BYTES,
            "report.json": REPORT_JSON_MAX_BYTES,
        }
        for descriptor in manifest.artifacts:
            payload = self._bounded_read(
                bundle_dir / descriptor.filename,
                limits[descriptor.filename],
                "history artifact",
            )
            if (
                len(payload) != descriptor.byte_count
                or _sha256(payload) != descriptor.sha256
            ):
                raise AutomaticReportHistoryValidationError(
                    "A history artifact does not match its manifest descriptor."
                )
            artifact_bytes[descriptor.filename] = payload
        if _bundle_content_sha256(manifest.artifacts) != manifest.bundle_content_sha256:
            raise AutomaticReportHistoryValidationError(
                "The history bundle content digest is invalid."
            )
        metadata = self._parse_result_metadata(artifact_bytes["result-metadata.json"])
        self._validate_manifest_metadata(manifest, metadata)
        markdown = self._strict_text(
            artifact_bytes["report.md"], "stored report Markdown"
        )
        if "\r" in markdown or not markdown.endswith("\n"):
            raise AutomaticReportHistoryValidationError(
                "Stored report Markdown is not canonical LF text."
            )
        report_json = artifact_bytes["report.json"]
        self._strict_json_object(report_json, "stored report JSON")
        try:
            published = _PUBLIC_JSON_ADAPTER.validate_json(report_json, strict=True)
        except ValidationError:
            raise AutomaticReportHistoryValidationError(
                "Stored report JSON failed its public schema."
            ) from None
        if isinstance(
            published,
            (
                JointReportExport,
                SelectedIgdbItadPriceSnapshotExport,
                SelectedIgdbOpenCriticExport,
            ),
        ):
            raise AutomaticReportHistoryValidationError(
                "This report family is not local filesystem history."
            )
        if canonical_public_json_bytes(published) != report_json:
            raise AutomaticReportHistoryValidationError(
                "Stored report JSON is not canonical."
            )
        report = (
            published.report
            if isinstance(published, SelectedIgdbWikidataResearchReportJsonExport)
            else published
        )
        run_metadata = AutomaticReportRunMetadata(
            schema_version=report.schema_version,
            report_contract_version=report.report_contract_version,
            report_id=report.report_id,
            generated_at=report.generated_at,
            provider=report.provider_metadata.provider,
            provider_mode=report.provider_metadata.mode,
            extractor_model=report.provider_metadata.extractor_model,
            extractor_prompt_version=report.provider_metadata.extractor_prompt_version,
            synthesizer_model=report.provider_metadata.synthesizer_model,
            synthesizer_prompt_version=(
                report.provider_metadata.synthesizer_prompt_version
            ),
            provider_call_count=report.provider_metadata.provider_call_count,
        )
        lineage_request = AutomaticReportHistoryLineageRequest(
            refinement_kind=metadata.lineage.refinement_kind,
            parent_report_id=metadata.lineage.parent_report_id,
            refinement_note=metadata.lineage.refinement_note,
        )
        try:
            if isinstance(metadata, AutomaticReportHistoryResultMetadataV2):
                normalized = normalize_published_automatic_report(
                    AutomaticReportHistorySaveRequest(
                        operation=metadata.operation,
                        rendered_markdown=markdown,
                        json_export=published,
                        run_metadata=run_metadata,
                        operation_metadata=metadata.operation_metadata,
                        regeneration_descriptor=metadata.regeneration_descriptor,
                        lineage=lineage_request,
                    )
                )
            else:
                normalized = normalize_legacy_published_automatic_report(
                    operation=metadata.operation,
                    rendered_markdown=markdown,
                    json_export=published,
                    run_metadata=run_metadata,
                    operation_metadata=metadata.operation_metadata,
                    lineage=lineage_request,
                )
        except (ValidationError, ValueError):
            raise AutomaticReportHistoryValidationError(
                "Stored report relationships failed defensive validation."
            ) from None
        if (
            normalized.report_id != metadata.report_id
            or normalized.report_family != metadata.report_family
            or normalized.research_object != metadata.research_object
            or normalized.sources != metadata.sources
            or normalized.section_statuses != metadata.section_statuses
            or normalized.provider != metadata.provider
            or normalized.scope_sha256 != metadata.lineage.scope_sha256
            or normalized.report_markdown_bytes != artifact_bytes["report.md"]
            or normalized.report_json_bytes != artifact_bytes["report.json"]
        ):
            raise AutomaticReportHistoryValidationError(
                "Stored report metadata does not match its public artifacts."
            )
        return StoredAutomaticReportBundle(
            manifest=manifest,
            metadata=metadata,
            report_markdown_bytes=artifact_bytes["report.md"],
            report_json_bytes=artifact_bytes["report.json"],
        )

    def _build_lineage(
        self,
        candidate: PersistedAutomaticReportCandidate,
        state: _LoadedState,
    ) -> AutomaticReportHistoryLineageV2:
        descriptor = candidate.regeneration_descriptor
        if descriptor is None:
            raise AutomaticReportHistoryValidationError(
                "A new automatic-report save requires a regeneration descriptor."
            )
        request = candidate.lineage_request
        if request.refinement_kind == "initial":
            return AutomaticReportHistoryLineageV2(
                parent_report_id=None,
                root_report_id=candidate.report_id,
                generation_number=0,
                refinement_kind="initial",
                refinement_note=request.refinement_note,
                parent_snapshot=None,
                scope_sha256=candidate.scope_sha256,
            )
        assert request.parent_report_id is not None
        if request.parent_report_id == candidate.report_id:
            raise AutomaticReportHistoryValidationError(
                "An automatic report cannot be its own parent."
            )
        parent_bundle = state.bundles.get(request.parent_report_id)
        if parent_bundle is None:
            raise AutomaticReportHistoryValidationError(
                "A rerun parent must be active and fully valid."
            )
        parent = parent_bundle.metadata
        if isinstance(parent, AutomaticReportHistoryResultMetadataV1):
            raise AutomaticReportHistoryRegenerationUnavailableError(
                "Same-scope regeneration is unavailable for this history record."
            )
        if (
            candidate.operation != parent.operation
            or candidate.report_family != parent.report_family
            or descriptor != parent.regeneration_descriptor
            or candidate.scope_sha256 != parent.lineage.scope_sha256
        ):
            raise AutomaticReportHistoryValidationError(
                "A same-scope rerun changed its bounded research scope."
            )
        snapshot = AutomaticReportHistoryParentSnapshot(
            report_id=parent.report_id,
            root_report_id=parent.lineage.root_report_id,
            generation_number=parent.lineage.generation_number,
            operation=parent.operation,
            report_family=parent.report_family,
            saved_at=parent.saved_at,
            generated_at=parent.generated_at,
            research_object_id=parent.research_object.research_object_id,
            research_object_title=parent.research_object.title,
            scope_sha256=parent.lineage.scope_sha256,
        )
        return AutomaticReportHistoryLineageV2(
            parent_report_id=parent.report_id,
            root_report_id=parent.lineage.root_report_id,
            generation_number=parent.lineage.generation_number + 1,
            refinement_kind="rerun_same_scope",
            refinement_note=request.refinement_note,
            parent_snapshot=snapshot,
            scope_sha256=candidate.scope_sha256,
        )

    def _result_metadata(
        self,
        candidate: PersistedAutomaticReportCandidate,
        saved_at: datetime,
        lineage: AutomaticReportHistoryLineageV2,
    ) -> AutomaticReportHistoryResultMetadataV2:
        descriptor = candidate.regeneration_descriptor
        if descriptor is None:
            raise AutomaticReportHistoryValidationError(
                "A new automatic-report save requires a regeneration descriptor."
            )
        outer = candidate.outer_report
        if (
            isinstance(
                outer,
                (
                    JointReportExport,
                    SelectedIgdbItadPriceSnapshotExport,
                    SelectedIgdbOpenCriticExport,
                ),
            )
            or not isinstance(candidate.report, AutomaticResearchReportExport)
            or not isinstance(
                candidate.section_statuses,
                AutomaticReportSectionStatusSummary,
            )
        ):
            raise AutomaticReportHistoryValidationError(
                "This metadata requires protected PostgreSQL publication."
            )
        return AutomaticReportHistoryResultMetadataV2(
            report_id=candidate.report_id,
            operation=candidate.operation,
            report_family=candidate.report_family,
            saved_at=saved_at,
            generated_at=candidate.report.generated_at,
            public_schema_version=candidate.report.schema_version,
            report_contract_version=candidate.report.report_contract_version,
            outer_schema_version=outer.schema_version if outer is not None else None,
            research_object=candidate.research_object,
            sources=candidate.sources,
            section_statuses=candidate.section_statuses,
            provider=candidate.provider,
            operation_metadata=candidate.operation_metadata,
            regeneration_descriptor=descriptor,
            lineage=lineage,
            retention=AutomaticReportHistoryRetentionMetadata(),
        )

    def _bundle_bytes(
        self,
        candidate: PersistedAutomaticReportCandidate,
        metadata: AutomaticReportHistoryResultMetadataV2,
    ) -> tuple[dict[str, bytes], AutomaticReportHistoryManifest]:
        metadata_bytes = _internal_json_bytes(metadata)
        if len(metadata_bytes) > RESULT_METADATA_MAX_BYTES:
            raise AutomaticReportHistoryValidationError(
                "Automatic-report result metadata exceeds its storage bound."
            )
        artifacts = (
            AutomaticReportHistoryArtifactDescriptor(
                filename="result-metadata.json",
                media_type="application/json",
                sha256=_sha256(metadata_bytes),
                byte_count=len(metadata_bytes),
            ),
            AutomaticReportHistoryArtifactDescriptor(
                filename="report.md",
                media_type="text/markdown; charset=utf-8",
                sha256=_sha256(candidate.report_markdown_bytes),
                byte_count=len(candidate.report_markdown_bytes),
            ),
            AutomaticReportHistoryArtifactDescriptor(
                filename="report.json",
                media_type="application/json",
                sha256=_sha256(candidate.report_json_bytes),
                byte_count=len(candidate.report_json_bytes),
            ),
        )
        manifest = AutomaticReportHistoryManifest(
            report_id=candidate.report_id,
            operation=candidate.operation,
            report_family=candidate.report_family,
            saved_at=metadata.saved_at,
            generated_at=metadata.generated_at,
            root_report_id=metadata.lineage.root_report_id,
            parent_report_id=metadata.lineage.parent_report_id,
            generation_number=metadata.lineage.generation_number,
            artifacts=artifacts,
            bundle_content_sha256=_bundle_content_sha256(artifacts),
        )
        manifest_bytes = _internal_json_bytes(manifest)
        if len(manifest_bytes) > MANIFEST_MAX_BYTES:
            raise AutomaticReportHistoryValidationError(
                "Automatic-report manifest exceeds its storage bound."
            )
        return {
            "manifest.json": manifest_bytes,
            "result-metadata.json": metadata_bytes,
            "report.md": candidate.report_markdown_bytes,
            "report.json": candidate.report_json_bytes,
        }, manifest

    def _index_entry(
        self, manifest: AutomaticReportHistoryManifest, manifest_bytes: bytes
    ) -> AutomaticReportHistoryIndexEntry:
        return AutomaticReportHistoryIndexEntry(
            report_id=manifest.report_id,
            operation=manifest.operation,
            report_family=manifest.report_family,
            saved_at=manifest.saved_at,
            generated_at=manifest.generated_at,
            manifest_sha256=_sha256(manifest_bytes),
            manifest_byte_count=len(manifest_bytes),
            root_report_id=manifest.root_report_id,
            parent_report_id=manifest.parent_report_id,
            generation_number=manifest.generation_number,
        )

    def _save_transaction(
        self,
        state: _LoadedState,
        candidate_index: AutomaticReportHistoryIndex,
        entry: AutomaticReportHistoryIndexEntry,
        evicted: AutomaticReportHistoryIndexEntry | None,
        manifest: AutomaticReportHistoryManifest,
    ) -> AutomaticReportHistoryTransactionManifest:
        transaction_id = f"txn-{uuid.uuid4().hex}"
        return AutomaticReportHistoryTransactionManifest(
            transaction_id=transaction_id,
            kind="save",
            pre_index_sha256=(
                _sha256(state.index_bytes) if state.index_bytes is not None else None
            ),
            candidate_index_sha256=_sha256(_internal_json_bytes(candidate_index)),
            target_report_id=entry.report_id,
            new_bundle_manifest_sha256=entry.manifest_sha256,
            evicted_or_deleted_report_id=evicted.report_id if evicted else None,
            evicted_or_deleted_manifest_sha256=(
                evicted.manifest_sha256 if evicted else None
            ),
            candidate_index_relative_path=(
                f".transactions/{transaction_id}/candidate-index.json"
            ),
            index_temp_relative_path=f"index.{transaction_id}.tmp",
            staging_bundle_relative_path=(f".transactions/{transaction_id}/bundle"),
            new_bundle_relative_path=f"reports/{entry.report_id}",
            cleanup_relative_path=(f"reports/{evicted.report_id}" if evicted else None),
            tombstone_relative_path=(
                f".deletions/{transaction_id}-{evicted.report_id}" if evicted else None
            ),
        )

    def _delete_transaction(
        self,
        state: _LoadedState,
        candidate_index: AutomaticReportHistoryIndex,
        target: AutomaticReportHistoryIndexEntry,
    ) -> AutomaticReportHistoryTransactionManifest:
        transaction_id = f"txn-{uuid.uuid4().hex}"
        return AutomaticReportHistoryTransactionManifest(
            transaction_id=transaction_id,
            kind="delete",
            pre_index_sha256=_sha256(cast(bytes, state.index_bytes)),
            candidate_index_sha256=_sha256(_internal_json_bytes(candidate_index)),
            target_report_id=target.report_id,
            new_bundle_manifest_sha256=None,
            evicted_or_deleted_report_id=target.report_id,
            evicted_or_deleted_manifest_sha256=target.manifest_sha256,
            candidate_index_relative_path=(
                f".transactions/{transaction_id}/candidate-index.json"
            ),
            index_temp_relative_path=f"index.{transaction_id}.tmp",
            staging_bundle_relative_path=None,
            new_bundle_relative_path=None,
            cleanup_relative_path=f"reports/{target.report_id}",
            tombstone_relative_path=(f".deletions/{transaction_id}-{target.report_id}"),
        )

    def _write_transaction(
        self,
        transaction: AutomaticReportHistoryTransactionManifest,
        candidate_index: AutomaticReportHistoryIndex,
    ) -> None:
        transaction_dir = self._transaction_dir(transaction.transaction_id)
        self._mkdir_exact(self._history_root)
        self._mkdir_exact(self._transactions_root)
        self._mkdir_exact(transaction_dir)
        self._write_new_file(
            transaction_dir / "candidate-index.json",
            _internal_json_bytes(candidate_index),
        )
        # Publish the immutable recovery authority last. Once transaction.json
        # exists, every path and candidate hash it names is already readable.
        self._write_new_file(
            transaction_dir / "transaction.json", _internal_json_bytes(transaction)
        )

    def _write_staging_bundle(
        self,
        transaction: AutomaticReportHistoryTransactionManifest,
        bundle_bytes: dict[str, bytes],
    ) -> None:
        assert transaction.staging_bundle_relative_path is not None
        staging = self._from_relative(transaction.staging_bundle_relative_path)
        self._mkdir_exact(staging)
        for filename in (
            "result-metadata.json",
            "report.md",
            "report.json",
            "manifest.json",
        ):
            self._write_new_file(staging / filename, bundle_bytes[filename])

    def _validate_staging_bundle(
        self,
        transaction: AutomaticReportHistoryTransactionManifest,
        entry: AutomaticReportHistoryIndexEntry,
    ) -> None:
        assert transaction.staging_bundle_relative_path is not None
        bundle_dir = self._from_relative(transaction.staging_bundle_relative_path)
        # Complete relationship validation is identical to a final bundle read.
        self._read_bundle(entry, bundle_dir)

    def _publish_new_bundle(
        self, transaction: AutomaticReportHistoryTransactionManifest
    ) -> None:
        assert transaction.staging_bundle_relative_path is not None
        assert transaction.new_bundle_relative_path is not None
        staging = self._from_relative(transaction.staging_bundle_relative_path)
        final = self._from_relative(transaction.new_bundle_relative_path)
        self._mkdir_exact(self._reports_root)
        if final.exists():
            raise AutomaticReportHistoryValidationError(
                "An inactive bundle already occupies the new report ID."
            )
        self._rename_directory(staging, final)

    def _commit_index(
        self,
        transaction: AutomaticReportHistoryTransactionManifest,
        candidate_index: AutomaticReportHistoryIndex,
    ) -> None:
        candidate_bytes = _internal_json_bytes(candidate_index)
        temp = self._from_relative(transaction.index_temp_relative_path)
        self._write_new_file(temp, candidate_bytes)
        self._recheck_path(temp)
        self._recheck_path(self._index_path, allow_missing=True)
        os.replace(temp, self._index_path)

    def _complete_postcommit(
        self, transaction: AutomaticReportHistoryTransactionManifest
    ) -> None:
        if transaction.cleanup_relative_path is not None:
            assert transaction.tombstone_relative_path is not None
            assert transaction.evicted_or_deleted_manifest_sha256 is not None
            source = self._from_relative(transaction.cleanup_relative_path)
            tombstone = self._from_relative(transaction.tombstone_relative_path)
            self._mkdir_exact(self._deletions_root)
            if source.exists() and tombstone.exists():
                raise AutomaticReportHistoryCleanupError(
                    "Committed cleanup has contradictory bundle locations."
                )
            if source.exists():
                self._validate_bundle_manifest_identity(
                    source,
                    cast(str, transaction.evicted_or_deleted_report_id),
                    transaction.evicted_or_deleted_manifest_sha256,
                )
                self._rename_directory(source, tombstone)
            if tombstone.exists():
                self._validate_bundle_manifest_identity(
                    tombstone,
                    cast(str, transaction.evicted_or_deleted_report_id),
                    transaction.evicted_or_deleted_manifest_sha256,
                )
                self._remove_tree(tombstone)
        index_temp = self._from_relative(transaction.index_temp_relative_path)
        if index_temp.exists():
            index_temp.unlink()
        transaction_dir = self._transaction_dir(transaction.transaction_id)
        self._validate_transaction_directory_for_cleanup(transaction_dir)
        self._remove_tree(transaction_dir)
        self._remove_empty_internal_directories()

    def _rollback_precommit(
        self, transaction: AutomaticReportHistoryTransactionManifest
    ) -> None:
        current = self._read_index_bytes_optional()
        current_hash = _sha256(current) if current is not None else None
        if current_hash != transaction.pre_index_sha256:
            raise AutomaticReportHistoryValidationError(
                "Pre-commit rollback cannot prove the original active index."
            )
        if transaction.new_bundle_relative_path is not None:
            final = self._from_relative(transaction.new_bundle_relative_path)
            if final.exists():
                assert transaction.new_bundle_manifest_sha256 is not None
                self._validate_bundle_manifest_identity(
                    final,
                    transaction.target_report_id,
                    transaction.new_bundle_manifest_sha256,
                )
                self._remove_tree(final)
        index_temp = self._from_relative(transaction.index_temp_relative_path)
        if index_temp.exists():
            index_temp.unlink()
        transaction_dir = self._transaction_dir(transaction.transaction_id)
        if transaction_dir.exists():
            self._remove_tree(transaction_dir)
        self._remove_empty_internal_directories()

    def _is_exact_replay(
        self,
        candidate: PersistedAutomaticReportCandidate,
        existing: StoredAutomaticReportBundle,
    ) -> bool:
        metadata = existing.metadata
        if not isinstance(metadata, AutomaticReportHistoryResultMetadataV2):
            return False
        return (
            candidate.operation == metadata.operation
            and candidate.report_family == metadata.report_family
            and candidate.operation_metadata == metadata.operation_metadata
            and candidate.regeneration_descriptor == metadata.regeneration_descriptor
            and candidate.research_object == metadata.research_object
            and candidate.sources == metadata.sources
            and candidate.section_statuses == metadata.section_statuses
            and candidate.provider == metadata.provider
            and candidate.scope_sha256 == metadata.lineage.scope_sha256
            and candidate.report_markdown_bytes == existing.report_markdown_bytes
            and candidate.report_json_bytes == existing.report_json_bytes
            and candidate.lineage_request.refinement_kind
            == metadata.lineage.refinement_kind
            and candidate.lineage_request.parent_report_id
            == metadata.lineage.parent_report_id
            and candidate.lineage_request.refinement_note
            == metadata.lineage.refinement_note
        )

    def _transaction_manifests(
        self,
    ) -> tuple[AutomaticReportHistoryTransactionManifest, ...]:
        if not self._transactions_root.exists():
            return ()
        self._recheck_path(self._transactions_root)
        transactions: list[AutomaticReportHistoryTransactionManifest] = []
        for child in sorted(
            self._transactions_root.iterdir(), key=lambda item: item.name
        ):
            if not child.is_dir() or _TRANSACTION_ID.fullmatch(child.name) is None:
                raise AutomaticReportHistoryValidationError(
                    "The history transaction directory is invalid."
                )
            transaction_bytes = self._bounded_read(
                child / "transaction.json",
                TRANSACTION_MAX_BYTES,
                "history transaction",
            )
            transaction = self._parse_internal_model(
                transaction_bytes,
                AutomaticReportHistoryTransactionManifest,
                "transaction_version",
                CURRENT_REPORT_HISTORY_TRANSACTION_VERSION,
                "history transaction",
            )
            if transaction.transaction_id != child.name:
                raise AutomaticReportHistoryValidationError(
                    "A history transaction identity is inconsistent."
                )
            self._validate_transaction_paths(transaction)
            transactions.append(transaction)
        return tuple(transactions)

    def _validate_transaction_paths(
        self, transaction: AutomaticReportHistoryTransactionManifest
    ) -> None:
        transaction_id = transaction.transaction_id
        report_id = transaction.target_report_id
        expected = {
            "candidate_index_relative_path": (
                f".transactions/{transaction_id}/candidate-index.json"
            ),
            "index_temp_relative_path": f"index.{transaction_id}.tmp",
        }
        if transaction.kind == "save":
            expected |= {
                "staging_bundle_relative_path": (
                    f".transactions/{transaction_id}/bundle"
                ),
                "new_bundle_relative_path": f"reports/{report_id}",
            }
        for field_name, value in expected.items():
            if getattr(transaction, field_name) != value:
                raise AutomaticReportHistoryValidationError(
                    "A history transaction path is not canonical."
                )
        cleanup_id = transaction.evicted_or_deleted_report_id
        if cleanup_id is not None and (
            transaction.cleanup_relative_path != f"reports/{cleanup_id}"
            or transaction.tombstone_relative_path
            != f".deletions/{transaction_id}-{cleanup_id}"
        ):
            raise AutomaticReportHistoryValidationError(
                "A history cleanup path is not canonical."
            )

    def _validate_tree_authority(
        self,
        index: AutomaticReportHistoryIndex,
        pending: AutomaticReportHistoryTransactionManifest | None,
    ) -> None:
        top_level = {child.name for child in self._history_root.iterdir()}
        allowed_top_level = {
            "index.json",
            "reports",
            ".transactions",
            ".deletions",
        }
        if pending is not None:
            allowed_top_level.add(Path(pending.index_temp_relative_path).name)
        if not top_level.issubset(allowed_top_level):
            raise AutomaticReportHistoryValidationError(
                "Automatic-report history contains an unknown root artifact."
            )
        active = {entry.report_id for entry in index.active_records}
        explained = set(active)
        expected_tombstone: str | None = None
        if pending is not None and pending.evicted_or_deleted_report_id is not None:
            explained.add(pending.evicted_or_deleted_report_id)
            assert pending.tombstone_relative_path is not None
            expected_tombstone = Path(pending.tombstone_relative_path).name
        if self._reports_root.exists():
            actual = {child.name for child in self._reports_root.iterdir()}
            if not actual.issubset(explained) or not active.issubset(actual):
                raise AutomaticReportHistoryValidationError(
                    "An unexplained report bundle exists outside the active index."
                )
        elif active:
            raise AutomaticReportHistoryValidationError(
                "The active index references a missing reports directory."
            )
        if self._deletions_root.exists():
            deletion_names = {child.name for child in self._deletions_root.iterdir()}
            allowed = {expected_tombstone} if expected_tombstone else set()
            if not deletion_names.issubset(allowed):
                raise AutomaticReportHistoryValidationError(
                    "An unexplained deletion tombstone exists."
                )

    def _validate_transaction_candidate(
        self, transaction: AutomaticReportHistoryTransactionManifest
    ) -> None:
        candidate_bytes = self._read_internal_bytes(
            self._from_relative(transaction.candidate_index_relative_path),
            INDEX_MAX_BYTES,
            "candidate history index",
        )
        if _sha256(candidate_bytes) != transaction.candidate_index_sha256:
            raise AutomaticReportHistoryValidationError(
                "A history transaction candidate index hash is invalid."
            )
        self._parse_internal_model(
            candidate_bytes,
            AutomaticReportHistoryIndex,
            "index_version",
            CURRENT_REPORT_HISTORY_INDEX_VERSION,
            "candidate history index",
        )

    def _is_valid_empty_store(self) -> bool:
        if not self._history_root.exists():
            return True
        allowed = {"reports", ".transactions", ".deletions"}
        for child in self._history_root.iterdir():
            if child.name not in allowed or not child.is_dir():
                return False
            if any(child.iterdir()):
                return False
        return True

    def _assert_safe_tree(self) -> None:
        if not self._history_root.exists():
            return
        count = 0
        pending = [self._history_root]
        while pending:
            directory = pending.pop()
            self._reject_link_or_reparse(directory)
            try:
                children = tuple(directory.iterdir())
            except OSError as exc:
                raise AutomaticReportHistoryValidationError(
                    "Automatic-report history cannot be inspected safely."
                ) from exc
            for child in children:
                count += 1
                if count > 512:
                    raise AutomaticReportHistoryValidationError(
                        "Automatic-report history contains too many artifacts."
                    )
                self._reject_link_or_reparse(child)
                if child.is_dir():
                    pending.append(child)

    def _bounded_read(self, path: Path, limit: int, label: str) -> bytes:
        path = self._contained(path)
        self._recheck_path(path)
        try:
            before = os.lstat(path)
            self._reject_stat_link_or_reparse(before)
            if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
                raise AutomaticReportHistoryValidationError(
                    f"The {label} exceeds its byte bound or is not a file."
                )
            with path.open("rb") as handle:
                opened = os.fstat(handle.fileno())
                if _stat_identity(before) != _stat_identity(opened):
                    raise AutomaticReportHistoryValidationError(
                        f"The {label} changed before it could be read safely."
                    )
                payload = handle.read(limit + 1)
            after = os.lstat(path)
            if (
                len(payload) > limit
                or len(payload) != opened.st_size
                or _stat_identity(opened) != _stat_identity(after)
            ):
                raise AutomaticReportHistoryValidationError(
                    f"The {label} changed or exceeded its byte bound."
                )
            return payload
        except AutomaticReportHistoryValidationError:
            raise
        except (FileNotFoundError, OSError) as exc:
            raise AutomaticReportHistoryValidationError(
                f"The {label} could not be read safely."
            ) from exc

    def _read_internal_bytes(self, path: Path, limit: int, label: str) -> bytes:
        payload = self._bounded_read(path, limit, label)
        self._strict_text(payload, label)
        if not payload.endswith(b"\n"):
            raise AutomaticReportHistoryValidationError(
                f"The {label} is not canonical JSON text."
            )
        return payload

    def _parse_result_metadata(
        self, payload: bytes
    ) -> AutomaticReportHistoryResultMetadataRecord:
        label = "result metadata"
        raw = self._strict_json_object(payload, label)
        metadata_version = raw.get("metadata_version")
        if metadata_version not in {1, 2}:
            if type(metadata_version) is int:
                raise AutomaticReportHistoryVersionError(
                    "The result metadata uses an unsupported version."
                )
            raise AutomaticReportHistoryValidationError(
                "The result metadata has no valid version."
            )
        lineage = raw.get("lineage")
        if not isinstance(lineage, dict):
            raise AutomaticReportHistoryValidationError(
                "The result metadata has no valid lineage."
            )
        lineage_version = lineage.get("lineage_version")
        if lineage_version not in {1, 2}:
            if type(lineage_version) is int:
                raise AutomaticReportHistoryVersionError(
                    "The result metadata lineage uses an unsupported version."
                )
            raise AutomaticReportHistoryValidationError(
                "The result metadata lineage has no valid version."
            )
        model: type[
            AutomaticReportHistoryResultMetadataV1
            | AutomaticReportHistoryResultMetadataV2
        ] = (
            AutomaticReportHistoryResultMetadataV1
            if metadata_version == 1
            else AutomaticReportHistoryResultMetadataV2
        )
        try:
            validated = model.model_validate_json(payload, strict=True)
        except ValidationError:
            raise AutomaticReportHistoryValidationError(
                "The result metadata failed strict validation."
            ) from None
        if _internal_json_bytes(validated) != payload:
            raise AutomaticReportHistoryValidationError(
                "The result metadata is not canonical."
            )
        return validated

    def _parse_internal_model(
        self,
        payload: bytes,
        model: type[ModelT],
        version_field: str,
        version: int,
        label: str,
    ) -> ModelT:
        raw = self._strict_json_object(payload, label)
        actual_version = raw.get(version_field)
        if actual_version != version:
            if isinstance(actual_version, int):
                raise AutomaticReportHistoryVersionError(
                    f"The {label} uses an unsupported version."
                )
            raise AutomaticReportHistoryValidationError(
                f"The {label} has no valid version."
            )
        try:
            validated = model.model_validate_json(payload, strict=True)
        except ValidationError:
            raise AutomaticReportHistoryValidationError(
                f"The {label} failed strict validation."
            ) from None
        if _internal_json_bytes(validated) != payload:
            raise AutomaticReportHistoryValidationError(
                f"The {label} is not canonical."
            )
        return validated

    def _strict_json_object(self, payload: bytes, label: str) -> dict[str, object]:
        text = self._strict_text(payload, label)
        if not text.endswith("\n"):
            raise AutomaticReportHistoryValidationError(f"The {label} has no final LF.")

        def pairs(values: list[tuple[str, object]]) -> dict[str, object]:
            result: dict[str, object] = {}
            for key, value in values:
                if key in result:
                    raise ValueError("duplicate key")
                result[key] = value
            return result

        try:
            value = json.loads(
                text,
                object_pairs_hook=pairs,
                parse_constant=lambda _value: (_ for _ in ()).throw(
                    ValueError("non-finite value")
                ),
            )
        except (json.JSONDecodeError, ValueError, TypeError):
            raise AutomaticReportHistoryValidationError(
                f"The {label} is malformed."
            ) from None
        if not isinstance(value, dict):
            raise AutomaticReportHistoryValidationError(
                f"The {label} must be one JSON object."
            )
        return cast(dict[str, object], value)

    def _strict_text(self, payload: bytes, label: str) -> str:
        if payload.startswith(b"\xef\xbb\xbf"):
            raise AutomaticReportHistoryValidationError(
                f"The {label} must not contain a UTF-8 BOM."
            )
        try:
            return payload.decode("utf-8", "strict")
        except UnicodeDecodeError:
            raise AutomaticReportHistoryValidationError(
                f"The {label} is not strict UTF-8."
            ) from None

    def _read_index_bytes_optional(self) -> bytes | None:
        if not self._index_path.exists():
            return None
        return self._read_internal_bytes(
            self._index_path, INDEX_MAX_BYTES, "history index"
        )

    def _validate_entry_manifest(
        self,
        entry: AutomaticReportHistoryIndexEntry,
        manifest: AutomaticReportHistoryManifest,
    ) -> None:
        if (
            entry.report_id != manifest.report_id
            or entry.operation != manifest.operation
            or entry.report_family != manifest.report_family
            or entry.saved_at != manifest.saved_at
            or entry.generated_at != manifest.generated_at
            or entry.root_report_id != manifest.root_report_id
            or entry.parent_report_id != manifest.parent_report_id
            or entry.generation_number != manifest.generation_number
        ):
            raise AutomaticReportHistoryValidationError(
                "A history index entry does not match its manifest."
            )

    def _validate_manifest_metadata(
        self,
        manifest: AutomaticReportHistoryManifest,
        metadata: AutomaticReportHistoryResultMetadataRecord,
    ) -> None:
        if (
            manifest.report_id != metadata.report_id
            or manifest.operation != metadata.operation
            or manifest.report_family != metadata.report_family
            or manifest.saved_at != metadata.saved_at
            or manifest.generated_at != metadata.generated_at
            or manifest.root_report_id != metadata.lineage.root_report_id
            or manifest.parent_report_id != metadata.lineage.parent_report_id
            or manifest.generation_number != metadata.lineage.generation_number
        ):
            raise AutomaticReportHistoryValidationError(
                "A history manifest does not match result metadata."
            )

    def _validate_bundle_manifest_identity(
        self, bundle_dir: Path, report_id: str, expected_sha256: str
    ) -> None:
        self._recheck_path(bundle_dir)
        manifest_bytes = self._bounded_read(
            bundle_dir / "manifest.json", MANIFEST_MAX_BYTES, "cleanup manifest"
        )
        if _sha256(manifest_bytes) != expected_sha256:
            raise AutomaticReportHistoryValidationError(
                "Cleanup cannot prove the exact bundle manifest."
            )
        manifest = self._parse_internal_model(
            manifest_bytes,
            AutomaticReportHistoryManifest,
            "manifest_version",
            CURRENT_REPORT_HISTORY_MANIFEST_VERSION,
            "cleanup manifest",
        )
        if manifest.report_id != report_id:
            raise AutomaticReportHistoryValidationError(
                "Cleanup cannot prove the exact report identity."
            )

    def _validate_transaction_directory_for_cleanup(self, directory: Path) -> None:
        allowed = {"transaction.json", "candidate-index.json"}
        if {child.name for child in directory.iterdir()} != allowed:
            raise AutomaticReportHistoryCleanupError(
                "A committed transaction has unexplained cleanup artifacts."
            )

    def _entry_for(
        self, index: AutomaticReportHistoryIndex, report_id: str
    ) -> AutomaticReportHistoryIndexEntry:
        return next(
            entry for entry in index.active_records if entry.report_id == report_id
        )

    def _validated_now(self) -> datetime:
        value = self._clock()
        if value.tzinfo is None or value.utcoffset() is None:
            raise AutomaticReportHistoryValidationError(
                "The history clock must return a timezone-aware UTC instant."
            )
        if value.utcoffset() != UTC.utcoffset(value):
            raise AutomaticReportHistoryValidationError(
                "The history clock must return a UTC instant."
            )
        return value

    def _validate_report_id(self, report_id: str) -> None:
        if _REPORT_ID.fullmatch(report_id) is None:
            raise AutomaticReportHistoryValidationError(
                "The automatic report ID is invalid."
            )

    def _report_dir(self, report_id: str) -> Path:
        self._validate_report_id(report_id)
        return self._contained(self._reports_root / report_id)

    def _transaction_dir(self, transaction_id: str) -> Path:
        if _TRANSACTION_ID.fullmatch(transaction_id) is None:
            raise AutomaticReportHistoryValidationError(
                "The history transaction ID is invalid."
            )
        return self._contained(self._transactions_root / transaction_id)

    def _from_relative(self, relative: str) -> Path:
        if (
            not relative
            or "\\" in relative
            or ":" in relative
            or relative.startswith("/")
            or any(part in {"", ".", ".."} for part in relative.split("/"))
        ):
            raise AutomaticReportHistoryValidationError(
                "A history transaction contains an unsafe relative path."
            )
        return self._contained(self._history_root.joinpath(*relative.split("/")))

    def _contained(self, path: Path) -> Path:
        candidate = path.resolve(strict=False)
        root = self._history_root.resolve(strict=False)
        try:
            if os.name == "nt":
                _windows_path_for_containment(PureWindowsPath(candidate)).relative_to(
                    _windows_path_for_containment(PureWindowsPath(root))
                )
            else:
                candidate.relative_to(root)
        except ValueError as exc:
            raise AutomaticReportHistoryValidationError(
                "Automatic-report history path containment failed."
            ) from exc
        return candidate

    def _recheck_path(self, path: Path, *, allow_missing: bool = False) -> None:
        path = self._contained(path)
        relative = path.relative_to(self._history_root.resolve(strict=False))
        current = self._history_root.resolve(strict=False)
        if self._history_root.exists():
            self._reject_link_or_reparse(self._history_root)
        for part in relative.parts:
            current = current / part
            if current.exists() or current.is_symlink():
                self._reject_link_or_reparse(current)
            elif current == path and allow_missing:
                return

    def _reject_link_or_reparse(self, path: Path) -> None:
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            return
        self._reject_stat_link_or_reparse(info)

    def _reject_stat_link_or_reparse(self, info: os.stat_result) -> None:
        attributes = getattr(info, "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        if stat.S_ISLNK(info.st_mode) or bool(attributes & reparse_flag):
            raise AutomaticReportHistoryValidationError(
                "Automatic-report history cannot traverse links or reparse points."
            )

    def _mkdir_exact(self, path: Path) -> None:
        path = self._contained(path)
        self._recheck_path(path, allow_missing=True)
        path.mkdir(parents=True, exist_ok=True)
        self._recheck_path(path)

    def _write_new_file(self, path: Path, payload: bytes) -> None:
        path = self._contained(path)
        self._recheck_path(path, allow_missing=True)
        self._mkdir_exact(path.parent)
        with path.open("xb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        self._recheck_path(path)

    def _rename_directory(self, source: Path, target: Path) -> None:
        source = self._contained(source)
        target = self._contained(target)
        self._recheck_path(source)
        self._recheck_path(target, allow_missing=True)
        if target.exists():
            raise AutomaticReportHistoryValidationError(
                "A history directory rename target already exists."
            )
        source.rename(target)
        self._recheck_path(target)

    def _remove_tree(self, path: Path) -> None:
        path = self._contained(path)
        self._recheck_path(path)
        self._assert_subtree_safe(path)
        shutil.rmtree(path)

    def _assert_subtree_safe(self, root: Path) -> None:
        pending = [root]
        while pending:
            current = pending.pop()
            self._reject_link_or_reparse(current)
            for child in current.iterdir():
                self._reject_link_or_reparse(child)
                if child.is_dir():
                    pending.append(child)

    def _remove_empty_internal_directories(self) -> None:
        for directory in (
            self._transactions_root,
            self._deletions_root,
            self._reports_root,
        ):
            try:
                directory.rmdir()
            except OSError:
                pass
        try:
            if not self._index_path.exists():
                self._history_root.rmdir()
        except OSError:
            pass


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _internal_json_bytes(model: BaseModel) -> bytes:
    text = (
        json.dumps(
            model.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )
    return text.encode("utf-8", "strict")


def _bundle_content_sha256(
    artifacts: tuple[AutomaticReportHistoryArtifactDescriptor, ...],
) -> str:
    canonical = "".join(
        f"{item.filename}\0{item.media_type}\0{item.sha256}\0{item.byte_count}\n"
        for item in artifacts
    ).encode("utf-8", "strict")
    return _sha256(canonical)


def _stat_identity(value: os.stat_result) -> tuple[int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_size,
        value.st_mtime_ns,
    )
