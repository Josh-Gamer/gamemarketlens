"""Publication failure/custody boundaries, with native Windows junction coverage."""

from __future__ import annotations

import hashlib
import importlib
import io
import json
import os
import sys
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from test_account_export import SENTINEL, request_for, snapshot_for

from game_market_intel import account_export as domain
from game_market_intel import account_export_bundle as files
from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportError, build_bundle
from tools import account_export as cli
from tools.verification.postgresql_foundation import _report_fixture


class FailingReceiptStream(io.StringIO):
    def __init__(self, failure: str = "") -> None:
        super().__init__()
        self.failure = failure

    def write(self, value: str) -> int:
        if self.failure == "write":
            raise OSError(SENTINEL)
        return super().write(value)

    def flush(self) -> None:
        if self.failure == "flush":
            raise OSError(SENTINEL)
        super().flush()


@pytest.mark.parametrize(
    "phase",
    [
        "success",
        "write",
        "verify",
        "rename",
        "interrupt",
        "post_publish",
        "post_interrupt",
        "stdout_write",
        "stdout_flush",
        "both_streams",
        "post_both_streams",
        "collision",
    ],
)
def test_cli_real_publication_outcomes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
) -> None:
    if phase == "collision" and os.name != "nt":
        pytest.skip("Actual no-clobber rename requires native Windows NTFS")
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    fixture = _report_fixture(
        request.owner,
        "report-0123456789ab",
        "research_report_igdb_game_profile_run",
    )
    snapshot.rows["automatic_reports"] = [fixture.row]
    snapshot.rows["automatic_report_artifacts"] = list(fixture.artifacts)
    reader = MagicMock()
    reader.read.return_value = snapshot
    monkeypatch.setattr(cli, "load_request", lambda _: request)
    reader_factory = MagicMock(return_value=reader)
    monkeypatch.setattr(cli, "PostgresqlAccountExportReader", reader_factory)
    connector = MagicMock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(cli, "remote_connection", connector)
    generated_id = UUID(int=42)
    generate_id = MagicMock(return_value=generated_id)
    monkeypatch.setattr(domain, "uuid4", generate_id)
    build = MagicMock(wraps=domain.build_bundle)
    monkeypatch.setattr(domain, "build_bundle", build)
    final = tmp_path / ("gmi-export-" + generated_id.hex + ".zip")
    unrelated = tmp_path / "unrelated.zip"
    unrelated.write_bytes(b"preserve unrelated")
    if phase == "collision":
        final.write_bytes(b"preserve existing destination")
    native_guard = files._directory_guard
    verified: list[tuple[int, str]] = []
    native_verify = files._verify_archive

    def verify(path: Path, members: dict[str, bytes]) -> tuple[int, str]:
        if phase == "verify":
            raise OSError(SENTINEL)  # Injected before real rename.
        result = native_verify(path, members)
        verified.append(result)
        return result

    monkeypatch.setattr(files, "_verify_archive", verify)
    rename = MagicMock(wraps=os.rename)
    if phase in {"rename", "interrupt"}:
        rename.side_effect = (
            KeyboardInterrupt(SENTINEL) if phase == "interrupt" else OSError(SENTINEL)
        )
    monkeypatch.setattr(os, "rename", rename)
    if phase == "write":
        monkeypatch.setattr(
            zipfile.ZipFile, "writestr", MagicMock(side_effect=OSError(SENTINEL))
        )

    @contextmanager
    def guarded(directory: Path) -> Iterator[None]:
        # Windows keeps the actual NTFS guard. POSIX covers only the injected
        # protocol with synthetic files, never native Windows acceptance.
        with native_guard(directory) if os.name == "nt" else nullcontext():
            yield
            if phase in {"post_publish", "post_interrupt", "post_both_streams"}:
                assert final.is_file()
                payload = final.read_bytes()
                assert verified == [(len(payload), hashlib.sha256(payload).hexdigest())]
                # Fault injection after the real rename, before publisher return.
                if phase == "post_interrupt":
                    raise KeyboardInterrupt(SENTINEL)
                raise RuntimeError(SENTINEL)

    monkeypatch.setattr(files, "_directory_guard", guarded)
    native_publish = files.publish_bundle
    propagated: list[domain.PublishedExportError] = []

    def publish(bundle: domain.ExportBundle, directory: Path) -> domain.ExportReceipt:
        try:
            return native_publish(bundle, directory)
        except domain.PublishedExportError as error:
            propagated.append(error)
            raise

    publisher = MagicMock(side_effect=publish)
    monkeypatch.setattr(files, "publish_bundle", publisher)
    run = MagicMock(wraps=domain.export_owner)
    monkeypatch.setattr(cli, "export_owner", run)
    stdout = FailingReceiptStream(
        "write"
        if phase in {"stdout_write", "both_streams", "post_both_streams"}
        else "flush"
        if phase == "stdout_flush"
        else ""
    )
    stderr = FailingReceiptStream(
        "write" if phase in {"both_streams", "post_both_streams"} else ""
    )
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)
    before_publish = phase in {"write", "verify", "rename", "interrupt", "collision"}
    expected_exit = 2 if before_publish else 0 if phase == "success" else 3
    assert cli.main(["--request", "synthetic"], password_input=lambda: SENTINEL) == (
        expected_exit
    )
    run.assert_called_once()
    reader_factory.assert_called_once()
    reader.read.assert_called_once()
    connector.assert_not_called()
    build.assert_called_once()
    publisher.assert_called_once()
    generate_id.assert_called_once()
    assert rename.call_count == (0 if phase in {"write", "verify"} else 1)
    assert unrelated.read_bytes() == b"preserve unrelated"
    assert not list(tmp_path.glob("*.tmp"))
    visible = stdout.getvalue() + stderr.getvalue()
    if before_publish:
        assert not propagated
        failure = json.loads(stderr.getvalue())
        assert failure == {
            "outcome": "failed",
            "category": "interrupted" if phase == "interrupt" else "output_unavailable",
            "cleanup_pending": False,
        }
        if phase == "collision":
            assert final.read_bytes() == b"preserve existing destination"
        else:
            assert not final.exists()
    else:
        payload = final.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        bundle = publisher.call_args.args[0]
        assert isinstance(bundle, domain.ExportBundle)
        with zipfile.ZipFile(final) as archive:
            assert set(archive.namelist()) == bundle.members.keys()
            for name, content in bundle.members.items():
                assert archive.read(name) == content
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["export_id"] == str(generated_id)
            assert manifest["logical_record_count"] == bundle.record_count
            for artifact in fixture.artifacts:
                suffix = "md" if artifact["artifact_kind"] == "markdown" else "json"
                name = f"artifacts/{fixture.row['report_id']}/report.{suffix}"
                assert archive.read(name) == artifact["content"]
        assert verified == [(len(payload), digest)]
        if phase.startswith("post_"):
            assert len(propagated) == 1
            error = propagated[0]
            assert error.category == "published_receipt_incomplete"
            assert error.receipt == domain.ExportReceipt(
                generated_id, bundle.record_count, len(payload), digest
            )
            visible += (
                str(error) + repr(error) + str(error.receipt) + repr(error.receipt)
            )
        else:
            assert not propagated
        if phase not in {"both_streams", "post_both_streams"}:
            output = stdout if phase == "success" else stderr
            assert json.loads(output.getvalue()) == {
                "outcome": "exported"
                if phase == "success"
                else "published_receipt_incomplete",
                "export_id": str(generated_id),
                "record_count": bundle.record_count,
                "zip_bytes": len(payload),
                "zip_sha256": digest,
                "cleanup_pending": False,
            }
        assert set(tmp_path.iterdir()) == {unrelated, final}
    for private in (
        SENTINEL,
        str(request.owner),
        str(request.request_id),
        request.target.host,
        str(tmp_path),
        request.authorization_basis,
        "RuntimeError",
        "KeyboardInterrupt",
    ):
        assert private not in visible


def test_final_manifest_counts_toward_exact_byte_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = request_for(tmp_path)
    snapshot = snapshot_for(request)
    monkeypatch.setattr(domain, "uuid4", lambda: UUID(int=5))
    identity = {"padding": ""}
    monkeypatch.setattr(domain, "tool_identity", lambda: identity)
    bundle = build_bundle(request, snapshot)
    base = sum(map(len, bundle.members.values()))
    identity["padding"] = "x" * (fields.MAX_BYTES - base)
    exact = build_bundle(request, snapshot)
    assert sum(map(len, exact.members.values())) == fields.MAX_BYTES
    identity["padding"] += "汉"
    with pytest.raises(ExportError, match="limit_exceeded"):
        build_bundle(request, snapshot)


@pytest.mark.parametrize("phase", ["write", "verify", "publish", "interrupt"])
def test_no_failure_publishes_partial_package(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
) -> None:
    request = request_for(tmp_path)
    bundle = build_bundle(request, snapshot_for(request))
    # Linux verifies the failure protocol using a test-owned directory. The
    # unmodified NTFS guard is exercised on Windows, separately from this seam.
    if os.name != "nt":
        monkeypatch.setattr(files, "_directory_guard", lambda _: nullcontext())
    if phase == "write":
        monkeypatch.setattr(
            zipfile.ZipFile, "writestr", MagicMock(side_effect=OSError())
        )
    elif phase == "verify":
        monkeypatch.setattr(files, "_verify_archive", MagicMock(side_effect=OSError()))
    else:
        error: BaseException = (
            KeyboardInterrupt() if phase == "interrupt" else OSError()
        )
        monkeypatch.setattr(os, "rename", MagicMock(side_effect=error))
    with pytest.raises(ExportError):
        files.publish_bundle(bundle, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_cleanup_failure_reports_only_own_pending_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = request_for(tmp_path)
    bundle = build_bundle(request, snapshot_for(request))
    if os.name != "nt":
        monkeypatch.setattr(files, "_directory_guard", lambda _: nullcontext())
    unrelated = tmp_path / "unrelated.txt"
    unrelated.write_bytes(b"preserve")
    real_unlink = Path.unlink
    own = tmp_path / (".gmi-export-" + bundle.export_id.hex + ".tmp")

    def fail_owned(path: Path, *args: Any, **kwargs: Any) -> None:
        assert path == own
        raise OSError("synthetic cleanup failure")

    monkeypatch.setattr(os, "rename", MagicMock(side_effect=OSError()))
    monkeypatch.setattr(Path, "unlink", fail_owned)
    with pytest.raises(ExportError) as caught:
        files.publish_bundle(bundle, tmp_path)
    assert caught.value.cleanup_pending is True
    assert unrelated.read_bytes() == b"preserve"
    assert own.exists()
    real_unlink(own)


def test_preexisting_staging_is_not_owned_or_deleted(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    bundle = build_bundle(request, snapshot_for(request))
    own = tmp_path / (".gmi-export-" + bundle.export_id.hex + ".tmp")
    own.write_bytes(b"already existed")
    with pytest.raises(ExportError):
        files.publish_bundle(bundle, tmp_path)
    assert own.read_bytes() == b"already existed"


def test_real_windows_junction_and_parent_traversal_rejected(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    bundle = build_bundle(request, snapshot_for(request))
    target = tmp_path / "real"
    target.mkdir()
    if os.name != "nt":
        with pytest.raises(ExportError, match="output_unavailable"):
            files.publish_bundle(bundle, target)
        return
    junction = tmp_path / "redirect"
    winapi = importlib.import_module("_winapi")
    winapi.CreateJunction(str(target), str(junction))
    try:
        with pytest.raises(ExportError, match="output_unavailable"):
            files.publish_bundle(bundle, junction)
        with pytest.raises(ExportError, match="output_unavailable"):
            files.publish_bundle(bundle, target / ".." / "real")
        assert list(target.iterdir()) == []
    finally:
        junction.rmdir()
