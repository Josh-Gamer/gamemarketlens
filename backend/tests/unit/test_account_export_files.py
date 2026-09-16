"""Publication failure/custody boundaries, with native Windows junction coverage."""

from __future__ import annotations

import importlib
import os
import zipfile
from contextlib import nullcontext
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel import account_export as domain
from game_market_intel import account_export_bundle as files
from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import ExportError, build_bundle
from tests.unit.test_account_export import request_for, snapshot_for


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
