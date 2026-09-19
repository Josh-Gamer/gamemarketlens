"""Bounded projection, custody, privacy and native publication failure boundaries."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import (
    ExportError,
    ExportReceipt,
    ExportRequest,
    ExportSnapshot,
    ExportTarget,
    PublishedExportError,
    ReadBudget,
    build_bundle,
    export_owner,
    json_bytes,
)
from game_market_intel.account_export_bundle import publish_bundle, validate_members
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
    remote_connection,
    validate_links,
)
from tools import account_export as cli
from tools.verification.postgresql_foundation import (
    _report_child,
    _report_fixture,
    _report_tombstone,
)

NOW = datetime(2030, 1, 1, tzinfo=UTC)
SENTINEL = "private-secret-sentinel-never-export"


def request_for(directory: Path, owner: UUID | None = None) -> ExportRequest:
    return ExportRequest(
        request_id=uuid4(),
        owner=owner or uuid4(),
        target=ExportTarget(
            host="synthetic.example.invalid",
            port=5432,
            database="synthetic",
            reader="synthetic_reader",
            ca_file=directory / "synthetic-ca.pem",
        ),
        output_directory=directory,
        authorization_basis="Synthetic independent identity confirmation",
        recipient="Synthetic recipient",
        delivery_method="Synthetic local custody",
        custodian="Synthetic author",
        retain_until=NOW + timedelta(days=1),
    )


def snapshot_for(request: ExportRequest) -> ExportSnapshot:
    rows: dict[str, list[dict[str, Any]]] = {name: [] for name in fields.TABLE_FIELDS}
    rows["users"] = [
        dict(zip(fields.USER, (request.owner, "user", "active", NOW, NOW, None)))
    ]
    return ExportSnapshot(NOW, NOW, rows)


def session_for(owner: UUID) -> dict[str, Any]:
    return dict(
        session_id=uuid4(),
        user_id=owner,
        created_at=NOW - timedelta(hours=2),
        last_seen_at=NOW - timedelta(hours=1),
        idle_expires_at=NOW + timedelta(minutes=5),
        absolute_expires_at=NOW + timedelta(hours=1),
        revoked_at=None,
        revocation_reason=None,
        rotation_counter=2,
        safe_client_metadata={
            "client_kind": "browser",
            "browser_family": "chrome",
            "operating_system_family": "windows",
            "arbitrary_secret": SENTINEL,
        },
        session_token_hash=SENTINEL,
    )


@pytest.mark.parametrize(
    "status", ["active", "disabled", "deletion_pending", "deleted"]
)
def test_retained_users_and_sessions_whitelist(tmp_path: Path, status: str) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    user = snapshot.rows["users"][0]
    user["status"] = status
    user["deleted_at"] = NOW if status == "deleted" else None
    sessions = [session_for(request.owner) for _ in range(3)]
    sessions[1]["idle_expires_at"] = NOW - timedelta(minutes=1)
    sessions[2]["revoked_at"] = NOW
    sessions[2]["revocation_reason"] = "user_logout"
    snapshot.rows["application_sessions"] = sessions
    snapshot.rows["external_identities"] = [
        dict(
            zip(
                fields.IDENTITY,
                (
                    uuid4(),
                    request.owner,
                    "https://issuer.example.invalid",
                    "synthetic-sub",
                    "synthetic@example.invalid",
                    True,
                    NOW,
                    NOW,
                ),
            )
        )
    ]
    bundle = build_bundle(request, snapshot)
    combined = b"".join(bundle.members.values())
    assert SENTINEL.encode() not in combined
    assert len(json.loads(bundle.members["sessions.json"])) == 3
    assert json.loads(bundle.members["account.json"])["user"]["status"] == status
    assert json.loads(bundle.members["cost.json"])["owner_record"] is None
    assert bundle.record_count == 5
    assert str(request.owner) not in repr(request)
    assert "synthetic-sub" not in repr(snapshot)
    assert "synthetic" not in repr(bundle)
    manifest = json.loads(bundle.members["manifest.json"])
    assert "unattributable_events" in manifest["excluded"]
    assert "manifest.json" not in {f["path"] for f in manifest["files"]}
    assert "target" not in manifest and str(tmp_path) not in json.dumps(manifest)
    for item in manifest["files"]:
        actual = bundle.members[item["path"]]
        assert item["bytes"] == len(actual)
        assert item["sha256"] == hashlib.sha256(actual).hexdigest()


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize(
    "policy", ["per_user_latest_five", "per_user_five_explicit_delete"]
)
def test_original_report_bytes_and_tombstone_lineage(
    tmp_path: Path, legacy: bool, policy: str
) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    fixture = _report_fixture(
        request.owner,
        "report-0123456789ab",
        "research_report_igdb_game_profile_run",
        legacy=legacy,
    )
    fixture.row["retention_metadata"]["policy"] = policy
    original = copy.deepcopy(fixture)
    snapshot.rows["automatic_reports"] = [fixture.row]
    snapshot.rows["automatic_report_artifacts"] = list(fixture.artifacts)
    if not legacy:
        child = _report_tombstone(_report_child(fixture, "report-abcdef012345"))
        snapshot.rows["automatic_reports"].append(child)
    bundle = build_bundle(request, snapshot)
    for item in fixture.artifacts:
        suffix = "md" if item["artifact_kind"] == "markdown" else "json"
        assert (
            bundle.members[f"artifacts/report-0123456789ab/report.{suffix}"]
            == item["content"]
        )
    assert not any("report-abcdef012345" in name for name in bundle.members)
    assert fixture == original
    assert (
        json.loads(bundle.members["reports.json"])[0]["retention_metadata"]["policy"]
        == policy
    )


@pytest.mark.parametrize(
    "corruption", ["missing", "bytes", "extra", "retired", "lineage", "owner"]
)
def test_corrupt_reports_fail(tmp_path: Path, corruption: str) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    fixture = _report_fixture(
        request.owner,
        "report-0123456789ab",
        "research_report_igdb_game_profile_run",
    )
    snapshot.rows["automatic_reports"] = [copy.deepcopy(fixture.row)]
    snapshot.rows["automatic_report_artifacts"] = copy.deepcopy(list(fixture.artifacts))
    artifacts = snapshot.rows["automatic_report_artifacts"]
    row = snapshot.rows["automatic_reports"][0]
    if corruption == "missing":
        artifacts.pop()
    elif corruption == "bytes":
        artifacts[0]["content"] = b"corrupted"
    elif corruption == "extra":
        artifacts.append(copy.deepcopy(artifacts[0]))
    elif corruption == "retired":
        snapshot.rows["automatic_reports"][0] = _report_tombstone(row)
    elif corruption == "owner":
        artifacts[0]["owner_user_id"] = uuid4()
    else:
        row["root_report_id"] = "report-ffffffffffff"
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)


@pytest.mark.parametrize(
    "field",
    [
        "subject_user_id",
        "external_identity_id",
        "application_session_id",
        "activation_user_id",
        "sign_in_session_id",
        "authorization_attempt_id",
    ],
)
def test_every_nonempty_link_is_validated(field: str) -> None:
    owner = uuid4()
    row: dict[str, Any] = {
        "subject_user_id": owner,
        "external_identity_id": None,
        "application_session_id": None,
        "authorization_attempt_id": None,
        "attempt_exists": None,
    }
    for key in (
        "activation_user_id",
        "sign_in_user_id",
        "activation_external_identity_id",
        "activation_session_id",
        "sign_in_external_identity_id",
        "sign_in_session_id",
    ):
        row["attempt__" + key] = None
        row["resolved__" + key] = None
    validate_links(row, owner, audit=True)
    key = "attempt__" + field if field.startswith(("activation", "sign_in")) else field
    row[key] = uuid4()
    row["resolved__" + field] = uuid4()
    with pytest.raises(ExportError, match="integrity"):
        validate_links(row, owner, audit=True)


def test_limits_count_actual_records_and_utf8(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    snapshot.rows["application_sessions"] = [
        session_for(request.owner) for _ in range(9999)
    ]
    assert build_bundle(request, snapshot).record_count == 10_000
    snapshot.rows["application_sessions"].append(session_for(request.owner))
    with pytest.raises(ExportError, match="limit_exceeded"):
        build_bundle(request, snapshot)
    budget = ReadBudget(monotonic(), records=9999)
    budget.include({"text": "汉"})
    assert budget.bytes_read == len(json_bytes({"text": "汉"}))
    with pytest.raises(ExportError, match="limit_exceeded"):
        budget.include({})
    members = {
        name: b""
        for name in (
            "manifest.json",
            "account.json",
            "sessions.json",
            "reports.json",
            "cost.json",
            "authentication_attempts.json",
            "security_audit_events.json",
        )
    }
    members["manifest.json"] = "汉".encode() * (fields.MAX_BYTES // 3)
    members["account.json"] = b"x" * (fields.MAX_BYTES % 3)
    validate_members(members)
    members["account.json"] += b"x"
    with pytest.raises(ExportError, match="limit_exceeded"):
        validate_members(members)


@pytest.mark.parametrize(
    "bad", [NOW, NOW.replace(tzinfo=None), NOW - timedelta(seconds=1)]
)
def test_invalid_custody_stops_before_reader(tmp_path: Path, bad: datetime) -> None:
    request = request_for(tmp_path).model_copy(update={"retain_until": bad})
    reader = MagicMock()
    with pytest.raises(ExportError, match="invalid_request"):
        export_owner(request, reader, clock=lambda: NOW)
    reader.read.assert_not_called()


def test_missing_owner_and_other_owner_do_not_succeed(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    snapshot.rows["users"] = []
    with pytest.raises(ExportError, match="owner_not_found"):
        build_bundle(request, snapshot)
    snapshot.rows["users"] = snapshot_for(request).rows["users"]
    snapshot.rows["application_sessions"] = [session_for(uuid4())]
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, snapshot)


@pytest.mark.parametrize("phase", ["begin", "admit", "read", "rollback", "close"])
def test_reader_always_rolls_back_and_closes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    connection = MagicMock()
    connection.autocommit = True
    reader = PostgresqlAccountExportReader(lambda: connection)
    monkeypatch.setattr(reader, "_admit", lambda *args: NOW)
    monkeypatch.setattr(reader, "_read_table", lambda *args: [{}])
    if phase == "admit":
        monkeypatch.setattr(
            reader, "_admit", MagicMock(side_effect=RuntimeError(SENTINEL))
        )
    elif phase == "read":
        monkeypatch.setattr(
            reader, "_read_table", MagicMock(side_effect=RuntimeError(SENTINEL))
        )
    else:
        method = "execute" if phase == "begin" else phase
        getattr(connection, method).side_effect = RuntimeError(SENTINEL)
    with pytest.raises(ExportError) as caught:
        reader.read(request_for(tmp_path), ReadBudget(monotonic()))
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
    assert SENTINEL not in str(caught.value) + repr(caught.value)
    connection.commit.assert_not_called()


def test_cli_help_errors_and_credentials_are_secret_safe(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    connector = MagicMock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(cli, "remote_connection", connector)
    assert cli.main(["--help"]) == 0
    assert cli.main(["--unknown", SENTINEL]) == 2
    assert SENTINEL not in str(capsys.readouterr())
    connector.assert_not_called()
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    with pytest.raises(ExportError, match="invalid_request"):
        cli.read_password()


def test_no_libpq_environment_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PGSERVICE", SENTINEL)
    with pytest.raises(ExportError, match="invalid_request") as caught:
        remote_connection(request_for(tmp_path).target, SENTINEL)
    assert SENTINEL not in str(caught.value)


def test_native_windows_publication_and_no_clobber(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    bundle = build_bundle(request, snapshot_for(request))
    if os.name != "nt":
        with pytest.raises(ExportError, match="output_unavailable"):
            publish_bundle(bundle, tmp_path)
        return
    receipt = publish_bundle(bundle, tmp_path)
    path = tmp_path / ("gmi-export-" + bundle.export_id.hex + ".zip")
    original = path.read_bytes()
    assert receipt.zip_sha256 == hashlib.sha256(original).hexdigest()
    assert receipt.zip_bytes == len(original)
    with pytest.raises(ExportError, match="output_unavailable"):
        publish_bundle(bundle, tmp_path)
    assert path.read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize(
    "member",
    [
        "../private",
        "/absolute",
        "C:/private",
        "artifacts/../../x",
        "artifacts/report-title/report.md",
    ],
)
def test_archive_member_injection_rejected(tmp_path: Path, member: str) -> None:
    request = request_for(tmp_path)
    bundle = build_bundle(request, snapshot_for(request))
    bundle.members[member] = b"x"
    with pytest.raises(ExportError, match="integrity"):
        validate_members(bundle.members)


def test_service_preserves_structured_publication_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import FrozenInstanceError

    from game_market_intel import account_export_bundle as files

    request = request_for(tmp_path)
    reader = MagicMock()
    reader.read.return_value = snapshot_for(request)
    receipt = ExportReceipt(uuid4(), 1, 123, "a" * 64)
    error = PublishedExportError(receipt)
    publisher = MagicMock(side_effect=error)
    monkeypatch.setattr(files, "publish_bundle", publisher)
    with pytest.raises(PublishedExportError) as caught:
        export_owner(request, reader, clock=lambda: NOW)
    assert caught.value is error
    assert caught.value.receipt is receipt
    with pytest.raises(FrozenInstanceError):
        setattr(receipt, "zip_bytes", 0)
    reader.read.assert_called_once()
    publisher.assert_called_once()


def test_category_text_is_not_confirmed_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "load_request", lambda _: request_for(tmp_path))
    run = MagicMock(
        side_effect=ExportError("published_receipt_incomplete", cleanup_pending=True)
    )
    monkeypatch.setattr(cli, "export_owner", run)
    assert cli.main(["--request", "synthetic"], password_input=lambda: SENTINEL) == 2
    run.assert_called_once()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err) == {
        "outcome": "failed",
        "category": "published_receipt_incomplete",
        "cleanup_pending": True,
    }


@pytest.mark.parametrize("error_type", [OSError, KeyboardInterrupt, SystemExit])
def test_receipt_failure_never_reexports(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error_type: type[BaseException],
) -> None:
    request = request_for(tmp_path)
    monkeypatch.setattr(cli, "load_request", lambda _: request)
    receipt = ExportReceipt(uuid4(), 1, 123, "a" * 64)
    run = MagicMock(return_value=receipt)
    monkeypatch.setattr(cli, "export_owner", run)

    class BrokenOutput(io.StringIO):
        def write(self, value: str) -> int:
            raise error_type(SENTINEL)

    monkeypatch.setattr(sys, "stdout", BrokenOutput())
    assert cli.main(["--request", "synthetic"], password_input=lambda: SENTINEL) == 3
    run.assert_called_once()
    captured = capsys.readouterr().err
    assert "published_receipt_incomplete" in captured
    assert SENTINEL not in captured


@pytest.mark.parametrize("revision", ["future0016", "r4ad0015"])
def test_new_export_profile_rejects_missing_audit_category(
    tmp_path: Path, revision: str
) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    incomplete = ExportSnapshot(NOW, NOW, snapshot.rows, revision)
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, incomplete)


def test_new_export_profile_includes_only_target_disablement(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    snapshot.rows["users"][0]["status"] = "disabled"
    audit = dict(
        operation_id=uuid4(),
        owner_user_id=request.owner,
        actor_sha256="a" * 64,
        action="disable_preserve_data",
        reason="author_verified_request",
        outcome="disabled",
        occurred_at=NOW,
        disabled_at=NOW,
        status_changed=True,
        revoked_count=1,
        eligibility_changed=True,
    )
    snapshot.rows["account_disablement_operations"] = [audit]
    current = ExportSnapshot(NOW, NOW, snapshot.rows, "r4ad0015")
    bundle = build_bundle(request, current)
    member = json.loads(bundle.members["account_disablement_operations.json"])
    assert member[0]["owner_user_id"] == str(request.owner)
    manifest = json.loads(bundle.members["manifest.json"])
    assert manifest["source_schema_revision"] == "r4ad0015"
    assert manifest["record_counts"]["account_disablement_operations"] == 1
    audit["owner_user_id"] = uuid4()
    with pytest.raises(ExportError, match="integrity"):
        build_bundle(request, current)
