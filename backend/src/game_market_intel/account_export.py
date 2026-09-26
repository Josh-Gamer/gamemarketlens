"""Author-assisted, bounded owner projection; no provider or Web integration."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from game_market_intel import account_export_projection as fields
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_export_integrity import (
    validate_joint_export,
)
from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
    validate_retired_report,
)

Category = Literal[
    "invalid_request",
    "denied",
    "unavailable",
    "integrity",
    "limit_exceeded",
    "owner_not_found",
    "output_unavailable",
    "interrupted",
    "published_receipt_incomplete",
]


class ExportError(RuntimeError):
    def __init__(self, category: Category, *, cleanup_pending: bool = False) -> None:
        self.category = category
        self.cleanup_pending = cleanup_pending
        super().__init__(category)


class PrivateModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    def __repr__(self) -> str:
        return type(self).__name__ + "()"

    def __str__(self) -> str:
        return self.__repr__()


class ExportTarget(PrivateModel):
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    database: str = Field(min_length=1, max_length=63)
    reader: str = Field(min_length=1, max_length=63)
    ca_file: Path


class ExportRequest(PrivateModel):
    request_id: UUID
    owner: UUID
    target: ExportTarget
    output_directory: Path
    authorization_basis: str = Field(min_length=1, max_length=1000)
    recipient: str = Field(min_length=1, max_length=500)
    delivery_method: str = Field(min_length=1, max_length=500)
    custodian: str = Field(min_length=1, max_length=500)
    retain_until: datetime

    def validate_at(self, now: datetime) -> None:
        if (
            now.tzinfo is None
            or now.utcoffset() != UTC.utcoffset(now)
            or self.retain_until.tzinfo is None
            or self.retain_until.utcoffset() != UTC.utcoffset(self.retain_until)
            or self.retain_until <= now
            or not self.output_directory.is_absolute()
        ):
            raise ExportError("invalid_request")
        for value in (
            self.authorization_basis,
            self.recipient,
            self.delivery_method,
            self.custodian,
        ):
            if not value.strip() or any(ord(c) < 32 for c in value):
                raise ExportError("invalid_request")


def json_bytes(value: object) -> bytes:
    def encode(item: object) -> str:
        if isinstance(item, UUID):
            return str(item)
        if isinstance(item, datetime):
            if item.tzinfo is None or item.utcoffset() is None:
                raise ExportError("integrity")
            return item.astimezone(UTC).isoformat().replace("+00:00", "Z")
        raise ExportError("integrity")

    return json.dumps(
        value,
        default=encode,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8", "strict")


@dataclass(repr=False)
class ReadBudget:
    started: float
    records: int = 0
    bytes_read: int = 0

    def milliseconds_left(self) -> int:
        left = 60 - (monotonic() - self.started)
        if left <= 0:
            raise ExportError("unavailable")
        return max(1, min(5000, int(left * 1000)))

    def include(self, row: Mapping[str, Any]) -> None:
        self.milliseconds_left()
        self.records += 1
        if self.records > fields.MAX_RECORDS:
            raise ExportError("limit_exceeded")
        content = row.get("content")
        if isinstance(content, bytes):
            size = len(content)
        else:
            size = len(json_bytes(row))
        self.bytes_read += size
        if self.bytes_read > fields.MAX_BYTES:
            raise ExportError("limit_exceeded")


@dataclass(frozen=True, repr=False)
class ExportSnapshot:
    observed_at: datetime
    read_completed_at: datetime
    rows: dict[str, list[dict[str, Any]]]
    revision: str = fields.REVISION


class ExportReader(Protocol):
    def read(self, request: ExportRequest, budget: ReadBudget) -> ExportSnapshot: ...


@dataclass(frozen=True, repr=False)
class ExportBundle:
    export_id: UUID
    members: dict[str, bytes]
    record_count: int


@dataclass(frozen=True)
class ExportReceipt:
    export_id: UUID
    record_count: int
    zip_bytes: int
    zip_sha256: str
    cleanup_pending: bool = False
    outcome: str = "exported"


class PublishedExportError(ExportError):
    """A confirmed publication, carrying only its verified immutable receipt."""

    def __init__(self, receipt: ExportReceipt) -> None:
        self.receipt = receipt
        super().__init__(
            "published_receipt_incomplete", cleanup_pending=receipt.cleanup_pending
        )


def _project(row: Mapping[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: row[key] for key in keys}


def _reports(
    rows: dict[str, list[dict[str, Any]]],
    owner: UUID,
) -> dict[str, bytes]:
    members: dict[str, bytes] = {}
    reports = {r["report_id"]: r for r in rows["automatic_reports"]}
    if len(reports) != len(rows["automatic_reports"]):
        raise ExportError("integrity")
    grouped: dict[str, list[dict[str, Any]]] = {key: [] for key in reports}
    for artifact in rows["automatic_report_artifacts"]:
        if artifact["report_id"] not in grouped:
            raise ExportError("integrity")
        grouped[artifact["report_id"]].append(artifact)
    active = 0
    for key, row in reports.items():
        if row["lifecycle_state"] == "active":
            validate_active_report(row, grouped[key], owner)
            active += 1
            for artifact in grouped[key]:
                suffix = "md" if artifact["artifact_kind"] == "markdown" else "json"
                members[f"artifacts/{key}/report.{suffix}"] = artifact["content"]
        else:
            validate_retired_report(row, grouped[key], owner)
        root = reports.get(row["root_report_id"])
        if root is None or root["parent_report_id"] is not None:
            raise ExportError("integrity")
        parent_id = row["parent_report_id"]
        if parent_id is not None:
            parent = reports.get(parent_id)
            if (
                parent is None
                or any(
                    row[name] != parent[name]
                    for name in (
                        "owner_user_id",
                        "root_report_id",
                        "operation",
                        "report_family",
                        "scope_sha256",
                        "research_object_id",
                    )
                )
                or row["generation_number"] != parent["generation_number"] + 1
            ):
                raise ExportError("integrity")
            snapshot = row["parent_snapshot"]
            if snapshot is not None:
                for name in (
                    "report_id",
                    "root_report_id",
                    "generation_number",
                    "operation",
                    "report_family",
                    "research_object_id",
                    "scope_sha256",
                ):
                    if snapshot[name] != parent[name]:
                        raise ExportError("integrity")
                for name in ("saved_at", "generated_at"):
                    if datetime.fromisoformat(snapshot[name]) != parent[name]:
                        raise ExportError("integrity")
                if parent["lifecycle_state"] == "active" and (
                    snapshot["research_object_title"] != parent["research_object_title"]
                ):
                    raise ExportError("integrity")
    if active > 5:
        raise ExportError("integrity")
    return members


def tool_identity() -> dict[str, object]:
    # Fingerprints observed source bytes. This is not a claimed Git/build SHA.
    root = Path(__file__).parent
    names = (
        "account_export.py",
        "account_export_projection.py",
        "account_export_bundle.py",
        "storage/postgresql/account_export.py",
        "research_reports/report_history_validation.py",
        "research_reports/cost_policy.py",
    )
    return {
        "format_implementation": 1,
        "source_sha256": {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in names
        },
        "entrypoint_sha256": hashlib.sha256(
            (root.parents[1] / "tools/account_export.py").read_bytes()
        ).hexdigest(),
        "git_sha": None,
    }


def build_bundle(request: ExportRequest, snapshot: ExportSnapshot) -> ExportBundle:
    try:
        request.validate_at(snapshot.read_completed_at)
        if snapshot.read_completed_at < snapshot.observed_at:
            raise ExportError("integrity")
        rows = snapshot.rows
        profile = fields.TABLE_PROFILES.get(snapshot.revision)
        if profile is None or rows.keys() != profile.keys():
            raise ExportError("integrity")
        counts = {name: len(value) for name, value in rows.items()}
        total = sum(counts.values())
        if total > fields.MAX_RECORDS:
            raise ExportError("limit_exceeded")
        if len(rows["users"]) != 1:
            raise ExportError("owner_not_found")
        if rows["users"][0]["user_id"] != request.owner:
            raise ExportError("integrity")
        for name, key in (
            ("external_identities", "user_id"),
            ("application_sessions", "user_id"),
            ("automatic_reports", "owner_user_id"),
            ("automatic_report_artifacts", "owner_user_id"),
            ("research_cost_owners", "owner_user_id"),
            ("research_cost_operations", "owner_user_id"),
        ):
            if any(row[key] != request.owner for row in rows[name]):
                raise ExportError("integrity")
        if (
            len(rows["external_identities"]) > 1
            or len(rows["research_cost_owners"]) > 1
        ):
            raise ExportError("integrity")
        for table in (
            "account_disablement_operations",
            *fields.PASSWORD_TABLE_FIELDS,
            *fields.JOINT_TABLE_FIELDS,
            *fields.USABILITY_TABLE_FIELDS,
            *fields.REVALIDATION_TABLE_FIELDS,
            "password_first_bindings",
        ):
            if any(
                row["owner_user_id"] != request.owner for row in rows.get(table, [])
            ):
                raise ExportError("integrity")
        session_ids = {row["session_id"] for row in rows["application_sessions"]}
        identity_ids = {
            row["external_identity_id"] for row in rows["external_identities"]
        }
        if any(
            row["external_identity_id"] not in identity_ids
            for table in ("password_revalidation_requests", "password_first_bindings")
            for row in rows.get(table, [])
        ):
            raise ExportError("integrity")
        operation_ids = {
            row["operation_id"] for row in rows["research_cost_operations"]
        }
        if any(
            row["session_id"] not in session_ids
            for table in ("password_session_evidence", "password_cost_bindings")
            for row in rows.get(table, [])
        ) or any(
            row["operation_id"] not in operation_ids
            for row in rows.get("password_cost_bindings", [])
        ):
            raise ExportError("integrity")
        if rows["research_cost_operations"] and not rows["research_cost_owners"]:
            raise ExportError("integrity")
        validate_joint_export(rows, session_ids, operation_ids)
        intents = rows.get("session_revocation_intents", [])
        if len(intents) > 1 or any(
            row["session_id"] not in session_ids
            or (
                row["target_session_id"] is not None
                and row["target_session_id"] not in session_ids
            )
            for row in intents
        ):
            raise ExportError("integrity")
        members = _reports(rows, request.owner)
        projections = {
            name: [_project(row, keys) for row in rows[name]]
            for name, keys in profile.items()
            if name != "automatic_report_artifacts"
        }
        artifact_keys = tuple(key for key in fields.ARTIFACT if key != "content")
        for report in projections["automatic_reports"]:
            report["artifacts"] = [
                _project(artifact, artifact_keys)
                for artifact in rows["automatic_report_artifacts"]
                if artifact["report_id"] == report["report_id"]
            ]
        for session in projections.get("application_sessions", []):
            metadata = session["safe_client_metadata"]
            allowed = {
                "client_kind": {"browser"},
                "browser_family": {"chrome", "edge", "firefox", "safari", "other"},
                "operating_system_family": {
                    "windows",
                    "macos",
                    "linux",
                    "ios",
                    "android",
                    "other",
                },
            }
            safe: dict[str, str | None] = {}
            for key, values in allowed.items():
                value = metadata.get(key)
                if value is not None and (
                    type(value) is not str or value not in values
                ):
                    raise ExportError("integrity")
                safe[key] = value
            session["safe_client_metadata"] = safe
        for operation in projections["research_cost_operations"]:
            policy = operation["policy"]
            safe_policy = {key: policy[key] for key in fields.POLICY if key in policy}
            validated_policy = ResearchCostPolicy.model_validate(safe_policy)
            operation["policy"] = validated_policy.model_dump(mode="json")
        documents = {
            "account.json": {
                "user": projections["users"][0],
                "external_identities": projections["external_identities"],
            },
            "sessions.json": projections["application_sessions"],
            "reports.json": projections["automatic_reports"],
            "cost.json": {
                "unit": "usd_nano",
                "currency": "USD",
                "owner_record": (
                    projections["research_cost_owners"][0]
                    if projections["research_cost_owners"]
                    else None
                ),
                "configured": bool(projections["research_cost_owners"]),
                "operations": projections["research_cost_operations"],
                "dispatched_means": "Outcome/cost may remain unknown; no compensation.",
            },
            "authentication_attempts.json": projections["oidc_authorization_attempts"],
            "security_audit_events.json": projections["security_audit_events"],
        }
        if "account_disablement_operations" in projections:
            documents["account_disablement_operations.json"] = projections[
                "account_disablement_operations"
            ]
        size = sum(map(len, members.values()))
        for table in (
            *fields.PASSWORD_TABLE_FIELDS,
            *fields.JOINT_TABLE_FIELDS,
            *fields.USABILITY_TABLE_FIELDS,
            *fields.REVALIDATION_TABLE_FIELDS,
            "password_first_bindings",
        ):
            if table in projections:
                documents[table + ".json"] = projections[table]
        for name, value in documents.items():
            content = json_bytes(value)
            size += len(content)
            if size > fields.MAX_BYTES:
                raise ExportError("limit_exceeded")
            members[name] = content
        export_id = uuid4()
        manifest = {
            "format": fields.FORMAT,
            "export_id": export_id,
            "request_id": request.request_id,
            "owner": request.owner,
            "source_schema_revision": snapshot.revision,
            "tool": tool_identity(),
            "snapshot_observed_at": snapshot.observed_at,
            "read_completed_at": snapshot.read_completed_at,
            "time_basis": "UTC observation times, not an LSN or precise PITR point.",
            "scope": {name: list(keys) for name, keys in profile.items()},
            "nested_allowlists": {
                "safe_client_metadata": fields.CLIENT,
                "policy": fields.POLICY,
            },
            "record_counts": counts,
            "logical_record_count": total,
            "limits": {
                "owners": 1,
                "logical_records": fields.MAX_RECORDS,
                "uncompressed_member_bytes_including_manifest": fields.MAX_BYTES,
            },
            "integrity": "complete_for_declared_retained_owner_scope",
            "files": [
                {
                    "path": name,
                    "bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
                for name, content in sorted(members.items())
            ],
            "excluded": fields.EXCLUSIONS,
            "custody": {
                "authorization_basis": request.authorization_basis,
                "recipient": request.recipient,
                "delivery_method": request.delivery_method,
                "custodian": request.custodian,
                "retain_until": request.retain_until,
            },
            "limitations": [
                "Owner UUID/request identifies a target; it is not authentication.",
                "Not a database backup; no import, replay or restore.",
                "Not a complete Auth0/account export or deletion/secure-erasure proof.",
                "Plaintext ZIP; custody deadline does not cause automatic deletion.",
                "Existing source/copy custody deadlines are not extended.",
            ],
        }
        members["manifest.json"] = json_bytes(manifest)
        if sum(map(len, members.values())) > fields.MAX_BYTES:
            raise ExportError("limit_exceeded")
        return ExportBundle(export_id, members, total)
    except ExportError:
        raise
    except Exception:
        raise ExportError("integrity") from None


def export_owner(
    request: ExportRequest,
    reader: ExportReader,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> ExportReceipt:
    from game_market_intel.account_export_bundle import publish_bundle

    request.validate_at(clock())
    budget = ReadBudget(monotonic())
    try:
        snapshot = reader.read(request, budget)
        # read() returns only after successful rollback AND close.
        bundle = build_bundle(request, snapshot)
        return publish_bundle(bundle, request.output_directory)
    except ExportError:
        raise
    except KeyboardInterrupt:
        raise ExportError("interrupted") from None
    except Exception:
        raise ExportError("unavailable") from None
