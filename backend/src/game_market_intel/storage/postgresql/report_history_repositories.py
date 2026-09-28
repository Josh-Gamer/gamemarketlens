"""Owner-bound canonical report publication over the caller's single Session."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import Table, and_, delete, insert, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.research_reports.joint_report import JointOperationMetadata
from game_market_intel.research_reports.report_history_validation import (
    PROJECTION_COLUMNS,
    RETENTION_METADATA,
    parent_snapshot_json,
    publication_matches,
    require_report_id,
    require_utc,
    validate_active_report,
    validate_projection_bounds,
    validate_retired_report,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.joint_sources import (
    authorize_joint_publication,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
    AutomaticReportIntegrityError,
    AutomaticReportOwnerUnavailableError,
    OwnedAutomaticReportDeletionResult,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportPublicationResult,
    OwnedAutomaticReportSummary,
    PreparedAutomaticReportPublication,
)

_REPORTS = AutomaticReportRow.metadata.tables["gmi.automatic_reports"]
_ARTIFACTS = AutomaticReportArtifactRow.metadata.tables[
    "gmi.automatic_report_artifacts"
]
_LOCK_OWNER = text("SELECT gmi.lock_automatic_report_owner(:owner_user_id)")
type _Bundle = tuple[dict[str, Any], tuple[dict[str, Any], ...]]


class PostgresqlAutomaticReportRepository:
    """Stage bounded mutations; the caller alone owns commit/rollback/close."""

    __slots__ = ("_session", "_owner_user_id", "_assert_active")

    def __init__(
        self,
        session: Session,
        *,
        owner_user_id: UUID,
        assert_active: Callable[[], None],
    ) -> None:
        if not isinstance(owner_user_id, UUID):
            raise PersistenceValidationError()
        self._session = session
        self._owner_user_id = owner_user_id
        self._assert_active = assert_active

    def __repr__(self) -> str:
        return "PostgresqlAutomaticReportRepository()"

    def _lock_owner(self) -> None:
        require_transaction_authorization(self._session, self._owner_user_id)
        available = self._session.execute(
            _LOCK_OWNER,
            {"owner_user_id": self._owner_user_id},
        ).scalar_one()
        if available is not True:
            raise AutomaticReportOwnerUnavailableError()

    def _snapshots(
        self,
        *,
        report_id: str | None = None,
        active_only: bool = False,
    ) -> tuple[_Bundle, ...]:
        require_transaction_authorization(self._session, self._owner_user_id)
        # LIMIT applies before the LEFT JOIN; missing artifacts remain visible.
        # Metadata and BYTEA use this authorized transaction's snapshot.
        reports = select(_REPORTS).where(
            _REPORTS.c.owner_user_id == self._owner_user_id,
        )
        if report_id is not None:
            reports = reports.where(_REPORTS.c.report_id == report_id)
        if active_only:
            reports = reports.where(_REPORTS.c.lifecycle_state == "active")
        selected = (
            reports.order_by(
                _REPORTS.c.saved_at.desc(),
                _REPORTS.c.report_id.asc(),
            )
            .limit(1 if report_id is not None else 6)
            .subquery()
        )
        statement = (
            select(
                *selected.c,
                *(column.label("artifact__" + column.name) for column in _ARTIFACTS.c),
            )
            .select_from(
                selected.outerjoin(
                    _ARTIFACTS,
                    and_(
                        _ARTIFACTS.c.owner_user_id == self._owner_user_id,
                        _ARTIFACTS.c.owner_user_id == selected.c.owner_user_id,
                        _ARTIFACTS.c.report_id == selected.c.report_id,
                    ),
                )
            )
            .where(selected.c.owner_user_id == self._owner_user_id)
            .order_by(
                selected.c.saved_at.desc(),
                selected.c.report_id.asc(),
                _ARTIFACTS.c.artifact_kind.asc(),
            )
        )
        grouped: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {}
        for result in self._session.execute(statement).mappings():
            key = result["report_id"]
            row = {column.name: result[column.name] for column in _REPORTS.c}
            if key not in grouped:
                grouped[key] = (row, [])
            elif grouped[key][0] != row:
                raise AutomaticReportIntegrityError()
            if result["artifact__artifact_kind"] is not None:
                grouped[key][1].append(
                    {
                        column.name: result["artifact__" + column.name]
                        for column in _ARTIFACTS.c
                    }
                )
        return tuple((row, tuple(artifacts)) for row, artifacts in grouped.values())

    def _detail(self, bundle: _Bundle) -> OwnedAutomaticReportDetail:
        return validate_active_report(*bundle, self._owner_user_id)

    def _active_details(self) -> tuple[OwnedAutomaticReportDetail, ...]:
        bundles = self._snapshots(active_only=True)
        if len(bundles) > 5:
            raise AutomaticReportIntegrityError()
        return tuple(self._detail(bundle) for bundle in bundles)

    def list_active(self) -> tuple[OwnedAutomaticReportSummary, ...]:
        self._assert_active()
        try:
            return tuple(detail.report for detail in self._active_details())
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def read_active(self, report_id: str) -> OwnedAutomaticReportDetail:
        self._assert_active()
        require_report_id(report_id)
        try:
            bundles = self._snapshots(report_id=report_id, active_only=True)
            if not bundles:
                raise PersistenceNotFoundError()
            return self._detail(bundles[0])
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def read_reconciliation_state(
        self,
        report_id: str,
    ) -> OwnedAutomaticReportDetail | None:
        self._assert_active()
        require_report_id(report_id)
        try:
            bundles = self._snapshots(report_id=report_id)
            if not bundles:
                return None
            row, artifacts = bundles[0]
            if row["lifecycle_state"] == "active":
                return self._detail(bundles[0])
            validate_retired_report(row, artifacts, self._owner_user_id)
            return None
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _new_row(
        self,
        prepared: PreparedAutomaticReportPublication,
        saved_at: datetime,
    ) -> dict[str, Any]:
        row = {
            **json.loads(prepared.projection_json),
            "owner_user_id": self._owner_user_id,
            "saved_at": saved_at,
            "generated_at": prepared.generated_at,
            "metadata_version": 2,
            "lineage_version": 2,
            "root_report_id": prepared.report_id,
            "parent_report_id": prepared.parent_report_id,
            "generation_number": 0,
            "refinement_kind": prepared.refinement_kind,
            "refinement_note": prepared.refinement_note,
            "parent_snapshot": None,
            "scope_sha256": prepared.scope_sha256,
            "regeneration_descriptor": json.loads(
                prepared.regeneration_descriptor_json
            ),
            "retention_metadata": json.loads(RETENTION_METADATA),
            "lifecycle_state": "active",
            "retired_at": None,
            "retirement_reason": None,
        }
        if prepared.refinement_kind == "rerun_same_scope":
            if prepared.parent_report_id is None:
                raise PersistenceValidationError()
            parents = self._snapshots(
                report_id=prepared.parent_report_id, active_only=True
            )
            if not parents:
                raise PersistenceConflictError()
            parent = self._detail(parents[0])
            if (
                parent.metadata_version != 2
                or parent.report.operation != prepared.operation
                or parent.report.report_family != prepared.report_family
                or parent.scope_sha256 != prepared.scope_sha256
                or parent.regeneration_descriptor_json
                != prepared.regeneration_descriptor_json
                or parent.report.generation_number >= 1_000_000
            ):
                raise PersistenceConflictError()
            roots = self._snapshots(report_id=parent.report.root_report_id)
            if not roots:
                raise AutomaticReportIntegrityError()
            root, artifacts = roots[0]
            if root["lifecycle_state"] == "active":
                self._detail(roots[0])
            else:
                validate_retired_report(root, artifacts, self._owner_user_id)
            if (
                root["root_report_id"] != root["report_id"]
                or root["generation_number"] != 0
                or root["operation"] != prepared.operation
                or root["report_family"] != prepared.report_family
                or root["scope_sha256"] != prepared.scope_sha256
            ):
                raise AutomaticReportIntegrityError()
            row.update(
                root_report_id=parent.report.root_report_id,
                generation_number=parent.report.generation_number + 1,
                parent_snapshot=json.loads(parent_snapshot_json(parent)),
            )
        elif (
            prepared.refinement_kind != "initial"
            or prepared.parent_report_id is not None
        ):
            raise PersistenceValidationError()
        validate_projection_bounds(row)
        return row

    def _insert(self, table: Table, values: dict[str, Any]) -> None:
        result = self._session.execute(
            insert(table)
            .values(
                **values,
            )
            .returning(table.c.owner_user_id, table.c.report_id)
        ).all()
        if [tuple(row) for row in result] != [
            (self._owner_user_id, values["report_id"])
        ]:
            raise AutomaticReportIntegrityError()

    def _retire(
        self,
        detail: OwnedAutomaticReportDetail,
        retired_at: datetime,
        reason: Literal["user_deleted", "retention_evicted"],
    ) -> None:
        if retired_at < detail.report.saved_at:
            raise PersistenceConflictError()
        report_id = detail.report.report_id
        deleted = (
            self._session.execute(
                delete(_ARTIFACTS)
                .where(
                    _ARTIFACTS.c.owner_user_id == self._owner_user_id,
                    _ARTIFACTS.c.report_id == report_id,
                )
                .returning(_ARTIFACTS.c.artifact_kind)
            )
            .scalars()
            .all()
        )
        if len(deleted) != 2 or set(deleted) != {"markdown", "json"}:
            raise AutomaticReportIntegrityError()
        retired = (
            self._session.execute(
                update(_REPORTS)
                .where(
                    _REPORTS.c.owner_user_id == self._owner_user_id,
                    _REPORTS.c.report_id == report_id,
                    _REPORTS.c.lifecycle_state == "active",
                )
                .values(
                    **{column: None for column in PROJECTION_COLUMNS},
                    research_object_title=None,
                    refinement_note=None,
                    lifecycle_state=reason,
                    retired_at=retired_at,
                    retirement_reason=reason,
                )
                .returning(_REPORTS.c.report_id)
            )
            .scalars()
            .all()
        )
        if retired != [report_id]:
            raise AutomaticReportIntegrityError()
        # Optional additive catalog: deleting a report also removes its private
        # visual bytes in this transaction. Older databases keep their behavior.
        if (
            self._session.scalar(
                text(
                    "SELECT to_regprocedure("
                    "'gmi.delete_saved_report_visual_cache(text)')"
                )
            )
            is not None
        ):
            self._session.execute(
                text("SELECT gmi.delete_saved_report_visual_cache(:report)"),
                {"report": report_id},
            )
        bundles = self._snapshots(report_id=report_id)
        if len(bundles) != 1:
            raise AutomaticReportIntegrityError()
        validate_retired_report(*bundles[0], self._owner_user_id)

    def stage_publication(
        self,
        prepared: PreparedAutomaticReportPublication,
        saved_at: datetime,
    ) -> OwnedAutomaticReportPublicationResult:
        self._assert_active()
        require_utc(saved_at)
        if type(prepared) is not PreparedAutomaticReportPublication:
            raise PersistenceValidationError()
        require_report_id(prepared.report_id)
        try:
            self._lock_owner()
            targets = self._snapshots(report_id=prepared.report_id)
            if targets:
                row, artifacts = targets[0]
                if row["lifecycle_state"] != "active":
                    validate_retired_report(row, artifacts, self._owner_user_id)
                    raise PersistenceConflictError()
                detail = self._detail(targets[0])
                if not publication_matches(prepared, detail):
                    raise PersistenceConflictError()
                self._active_details()
                return OwnedAutomaticReportPublicationResult(
                    "replayed", detail.report, None
                )
            active = self._active_details()
            if len(active) >= 5:
                raise AutomaticReportCapacityFullError()
            row = self._new_row(prepared, saved_at)
            if prepared.report_family == "joint_game_evidence":
                authorize_joint_publication(
                    self._session,
                    self._owner_user_id,
                    JointOperationMetadata.model_validate_json(
                        json.dumps(row["safe_operation_metadata"]),
                        strict=True,
                    ),
                    self._assert_active,
                )
            self._insert(_REPORTS, row)
            for kind, media, content, byte_count, digest in (
                (
                    "markdown",
                    "text/markdown; charset=utf-8",
                    prepared.report_markdown_bytes,
                    prepared.markdown_byte_count,
                    prepared.markdown_sha256,
                ),
                (
                    "json",
                    "application/json",
                    prepared.report_json_bytes,
                    prepared.json_byte_count,
                    prepared.json_sha256,
                ),
            ):
                self._insert(
                    _ARTIFACTS,
                    {
                        "owner_user_id": self._owner_user_id,
                        "report_id": prepared.report_id,
                        "artifact_kind": kind,
                        "media_type": media,
                        "content": content,
                        "byte_count": byte_count,
                        "sha256": digest,
                        "created_at": saved_at,
                    },
                )
            ordered = self._snapshots(active_only=True)
            if len(ordered) != len(active) + 1:
                raise AutomaticReportIntegrityError()
            details = tuple(self._detail(bundle) for bundle in ordered)
            if len(details) > 5:
                raise AutomaticReportIntegrityError()
            saved = next(
                detail
                for detail in details
                if detail.report.report_id == prepared.report_id
            )
            if not publication_matches(prepared, saved):
                raise AutomaticReportIntegrityError()
            return OwnedAutomaticReportPublicationResult("created", saved.report, None)
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def stage_user_delete(
        self,
        report_id: str,
        retired_at: datetime,
    ) -> OwnedAutomaticReportDeletionResult:
        self._assert_active()
        require_report_id(report_id)
        require_utc(retired_at)
        try:
            self._lock_owner()
            bundles = self._snapshots(report_id=report_id)
            if not bundles:
                return OwnedAutomaticReportDeletionResult("no_op", report_id)
            row, artifacts = bundles[0]
            if row["lifecycle_state"] != "active":
                validate_retired_report(row, artifacts, self._owner_user_id)
                return OwnedAutomaticReportDeletionResult("no_op", report_id)
            detail = self._detail(bundles[0])
            self._active_details()
            self._retire(detail, retired_at, "user_deleted")
            return OwnedAutomaticReportDeletionResult("deleted", report_id)
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
