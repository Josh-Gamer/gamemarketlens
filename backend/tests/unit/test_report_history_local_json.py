"""Filesystem, transaction, retention, and concurrency history tests."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from report_history_test_support import (
    ELIGIBLE_OPERATIONS,
    make_request,
    write_exact_v1_bundle,
)

from game_market_intel.research_reports.published_results import (
    PersistedAutomaticReportCandidate,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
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
from game_market_intel.storage.report_history_local_json import (
    INDEX_MAX_BYTES,
    MANIFEST_MAX_BYTES,
    REPORT_JSON_MAX_BYTES,
    REPORT_MARKDOWN_MAX_BYTES,
    RESULT_METADATA_MAX_BYTES,
    AutomaticReportHistoryStorage,
)


class AdvancingClock:
    def __init__(self) -> None:
        self._next = datetime(2026, 8, 15, tzinfo=UTC)
        self._lock = threading.Lock()

    def __call__(self) -> datetime:
        with self._lock:
            value = self._next
            self._next += timedelta(seconds=1)
            return value


class SimulatedCrash(BaseException):
    """Test-only process-stop signal that bypasses in-call rollback handling."""


def _id(value: int) -> str:
    return f"report-{value:012x}"


def _candidate(
    value: int,
    *,
    operation: str = "research_report_igdb_game_profile_run",
    parent_report_id: str | None = None,
    refinement_kind: str = "initial",
) -> PersistedAutomaticReportCandidate:
    return normalize_published_automatic_report(
        make_request(
            _id(value),
            operation=operation,  # type: ignore[arg-type]
            parent_report_id=parent_report_id,
            refinement_kind=refinement_kind,  # type: ignore[arg-type]
        )
    )


def _store(tmp_path: Path) -> AutomaticReportHistoryStorage:
    return AutomaticReportHistoryStorage(
        tmp_path / "explicit-root", clock=AdvancingClock()
    )


def _history_root(tmp_path: Path) -> Path:
    return tmp_path / "explicit-root" / "automatic-reports"


def _internal_bytes(value: dict[str, Any]) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _rewrite_artifact_with_valid_authorities(
    history_root: Path,
    report_id: str,
    filename: str,
    payload: bytes,
) -> None:
    bundle = history_root / "reports" / report_id
    (bundle / filename).write_bytes(payload)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for descriptor in manifest["artifacts"]:
        if descriptor["filename"] == filename:
            descriptor["sha256"] = _sha(payload)
            descriptor["byte_count"] = len(payload)
    canonical_tuple = "".join(
        f"{item['filename']}\0{item['media_type']}\0{item['sha256']}\0"
        f"{item['byte_count']}\n"
        for item in manifest["artifacts"]
    ).encode("utf-8")
    manifest["bundle_content_sha256"] = _sha(canonical_tuple)
    manifest_bytes = _internal_bytes(manifest)
    manifest_path.write_bytes(manifest_bytes)
    index_path = history_root / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    entry = next(
        item for item in index["active_records"] if item["report_id"] == report_id
    )
    entry["manifest_sha256"] = _sha(manifest_bytes)
    entry["manifest_byte_count"] = len(manifest_bytes)
    index_path.write_bytes(_internal_bytes(index))


def test_valid_empty_store_list_is_read_only_and_first_save_creates_layout(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    history = _history_root(tmp_path)

    assert store.list().records == ()
    assert not history.exists()
    for name in ("reports", ".transactions", ".deletions"):
        (history / name).mkdir(parents=True, exist_ok=True)
    assert store.list().records == ()
    assert not (history / "index.json").exists()

    saved = store.save(_candidate(1))

    assert saved.created is True
    assert saved.committed is True
    assert saved.cleanup_pending is False
    assert (history / "index.json").is_file()
    assert {path.name for path in (history / "reports" / _id(1)).iterdir()} == {
        "manifest.json",
        "result-metadata.json",
        "report.md",
        "report.json",
    }


@pytest.mark.parametrize(
    "value",
    (
        datetime(2026, 8, 15),
        datetime(2026, 8, 15, tzinfo=timezone(timedelta(hours=8))),
    ),
)
def test_save_clock_must_return_an_aware_utc_instant(
    tmp_path: Path, value: datetime
) -> None:
    store = AutomaticReportHistoryStorage(
        tmp_path / "explicit-root", clock=lambda: value
    )

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.save(_candidate(1))
    assert not _history_root(tmp_path).exists()


@pytest.mark.parametrize(
    "artifact", ("reports", ".transactions", ".deletions", "unknown.txt")
)
def test_missing_index_with_any_history_artifact_fails_closed(
    tmp_path: Path, artifact: str
) -> None:
    history = _history_root(tmp_path)
    target = history / artifact
    if "." in artifact and not artifact.startswith("."):
        target.parent.mkdir(parents=True)
        target.write_text("artifact\n", encoding="utf-8")
    else:
        (target / "unexpected").mkdir(parents=True)

    with pytest.raises(AutomaticReportHistoryValidationError):
        _store(tmp_path).list()


def test_save_read_list_exact_bytes_and_storage_owned_metadata(tmp_path: Path) -> None:
    store = _store(tmp_path)
    candidate = _candidate(2)

    saved = store.save(candidate)
    detail = store.read(_id(2))
    listed = store.list()

    assert tuple(item.entry.report_id for item in listed.records) == (_id(2),)
    assert saved.record.metadata == detail.bundle.metadata
    assert detail.bundle.report_markdown_bytes == candidate.report_markdown_bytes
    assert detail.bundle.report_json_bytes == candidate.report_json_bytes
    assert detail.bundle.manifest.report_id == _id(2)
    assert detail.bundle.metadata.retention.retention_limit == 5
    assert detail.bundle.metadata.outer_schema_version is None
    assert detail.cleanup_pending is False


def test_list_uses_report_id_ascending_for_equal_saved_times(tmp_path: Path) -> None:
    instant = datetime(2026, 8, 15, tzinfo=UTC)
    store = AutomaticReportHistoryStorage(
        tmp_path / "explicit-root", clock=lambda: instant
    )
    store.save(_candidate(2))
    store.save(_candidate(1))

    assert tuple(item.entry.report_id for item in store.list().records) == (
        _id(1),
        _id(2),
    )


def test_exact_replay_is_noop_without_new_saved_at_or_index_write(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    candidate = _candidate(3)
    first = store.save(candidate)
    index_path = _history_root(tmp_path) / "index.json"
    before = index_path.read_bytes()

    replay = store.save(candidate)

    assert replay.created is False
    assert replay.idempotent_replay is True
    assert replay.record.metadata.saved_at == first.record.metadata.saved_at
    assert index_path.read_bytes() == before
    assert not (_history_root(tmp_path) / ".transactions").exists()


def test_same_active_id_with_different_operation_is_conflict(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.save(_candidate(4))

    with pytest.raises(AutomaticReportHistoryConflictError):
        store.save(_candidate(4, operation="research_report_wikidata_game_profile_run"))


def test_global_latest_five_eviction_and_reinsert_after_eviction(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    candidates = tuple(
        _candidate(value, operation=ELIGIBLE_OPERATIONS[(value - 1) % 7])
        for value in range(1, 7)
    )

    for candidate in candidates[:5]:
        store.save(candidate)
    assert len(store.list().records) == 5
    sixth = store.save(candidates[5])

    assert sixth.evicted_report_id == _id(1)
    assert tuple(item.entry.report_id for item in store.list().records) == tuple(
        _id(value) for value in range(6, 1, -1)
    )
    with pytest.raises(AutomaticReportHistoryNotFoundError):
        store.read(_id(1))

    replayed_evicted = store.save(candidates[0])
    assert replayed_evicted.created is True
    assert replayed_evicted.idempotent_replay is False
    assert replayed_evicted.evicted_report_id == _id(2)
    assert len(store.list().records) == 5


def test_exact_replay_does_not_trigger_sixth_report_eviction(tmp_path: Path) -> None:
    store = _store(tmp_path)
    candidates = tuple(_candidate(value) for value in range(1, 6))
    for candidate in candidates:
        store.save(candidate)
    before = tuple(item.entry.report_id for item in store.list().records)

    replay = store.save(candidates[0])

    assert replay.idempotent_replay is True
    assert tuple(item.entry.report_id for item in store.list().records) == before


def test_delete_is_index_commit_and_same_id_can_be_saved_again(tmp_path: Path) -> None:
    store = _store(tmp_path)
    candidate = _candidate(7)
    first = store.save(candidate)

    deleted = store.delete(_id(7))

    assert deleted.committed is True
    assert deleted.cleanup_pending is False
    with pytest.raises(AutomaticReportHistoryNotFoundError):
        store.read(_id(7))
    with pytest.raises(AutomaticReportHistoryNotFoundError):
        store.delete(_id(7))
    second = store.save(candidate)
    assert second.created is True
    assert second.record.metadata.saved_at > first.record.metadata.saved_at


def test_valid_same_scope_lineage_survives_parent_delete(tmp_path: Path) -> None:
    store = _store(tmp_path)
    parent = store.save(_candidate(10))
    child_candidate = _candidate(
        11,
        parent_report_id=_id(10),
        refinement_kind="rerun_same_scope",
    )

    child = store.save(child_candidate)
    lineage = child.record.metadata.lineage

    assert lineage.parent_report_id == _id(10)
    assert lineage.root_report_id == _id(10)
    assert lineage.generation_number == 1
    assert lineage.scope_sha256 == parent.record.metadata.lineage.scope_sha256
    assert lineage.parent_snapshot is not None
    assert lineage.parent_snapshot.report_id == _id(10)
    store.delete(_id(10))
    assert store.read(_id(11)).bundle.metadata.lineage == lineage


@pytest.mark.parametrize(
    ("parent", "operation"),
    (
        ("report-00000000000c", "research_report_igdb_game_profile_run"),
        ("report-ffffffffffff", "research_report_igdb_game_profile_run"),
        ("report-00000000000a", "research_report_wikidata_game_profile_run"),
    ),
)
def test_invalid_self_missing_or_different_scope_parent_fails_closed(
    tmp_path: Path, parent: str, operation: str
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(10))

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.save(
            _candidate(
                12,
                operation=operation,
                parent_report_id=parent,
                refinement_kind="rerun_same_scope",
            )
        )


def test_child_can_evict_parent_and_remain_independently_readable(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(20))
    for value in range(21, 25):
        store.save(_candidate(value))

    child = store.save(
        _candidate(
            25,
            parent_report_id=_id(20),
            refinement_kind="rerun_same_scope",
        )
    )

    assert child.evicted_report_id == _id(20)
    with pytest.raises(AutomaticReportHistoryNotFoundError):
        store.read(_id(20))
    detail = store.read(_id(25))
    assert detail.bundle.metadata.lineage.parent_snapshot is not None
    assert detail.bundle.metadata.lineage.parent_snapshot.report_id == _id(20)


@pytest.mark.parametrize(
    "report_id",
    (
        "report-example",
        "../report-111111111111",
        "/report-111111111111",
        "C:\\report-111111111111",
        "\\\\server\\report-111111111111",
        "\\\\?\\C:\\report-111111111111",
    ),
)
def test_unsafe_report_identifiers_fail_before_filesystem_access(
    tmp_path: Path, report_id: str
) -> None:
    store = _store(tmp_path)

    with pytest.raises(AutomaticReportHistoryValidationError) as raised:
        store.read(report_id)
    assert str(tmp_path) not in str(raised.value)


@pytest.mark.parametrize(
    "mutation",
    (
        "malformed_index",
        "unsupported_index_version",
        "manifest_hash",
        "manifest_byte_count",
        "metadata_hash",
        "markdown_hash",
        "json_hash",
        "extra_bundle_file",
        "missing_bundle_file",
        "missing_bundle",
    ),
)
def test_structural_corruption_fails_closed(tmp_path: Path, mutation: str) -> None:
    store = _store(tmp_path)
    store.save(_candidate(30))
    history = _history_root(tmp_path)
    index_path = history / "index.json"
    bundle = history / "reports" / _id(30)
    if mutation == "malformed_index":
        index_path.write_bytes(b"{\n")
    elif mutation == "unsupported_index_version":
        index = json.loads(index_path.read_text(encoding="utf-8"))
        index["index_version"] = 2
        index_path.write_bytes(_internal_bytes(index))
    elif mutation in {"manifest_hash", "manifest_byte_count"}:
        index = json.loads(index_path.read_text(encoding="utf-8"))
        key = (
            "manifest_sha256" if mutation == "manifest_hash" else "manifest_byte_count"
        )
        index["active_records"][0][key] = "f" * 64 if key.endswith("sha256") else 1
        index_path.write_bytes(_internal_bytes(index))
    elif mutation == "metadata_hash":
        (bundle / "result-metadata.json").write_bytes(b"{}\n")
    elif mutation == "markdown_hash":
        (bundle / "report.md").write_bytes(b"changed\n")
    elif mutation == "json_hash":
        (bundle / "report.json").write_bytes(b"{}\n")
    elif mutation == "extra_bundle_file":
        (bundle / "unknown.txt").write_text("unknown\n", encoding="utf-8")
    elif mutation == "missing_bundle_file":
        (bundle / "report.md").unlink()
    else:
        shutil.rmtree(bundle)

    expected = (
        AutomaticReportHistoryVersionError
        if mutation == "unsupported_index_version"
        else AutomaticReportHistoryValidationError
    )
    with pytest.raises(expected):
        store.list()


@pytest.mark.parametrize("mutation", ("duplicate", "wrong_order", "more_than_five"))
def test_index_cardinality_identity_and_order_invariants_fail_closed(
    tmp_path: Path, mutation: str
) -> None:
    store = _store(tmp_path)
    count = 5 if mutation == "more_than_five" else 2
    for value in range(1, count + 1):
        store.save(_candidate(value))
    index_path = _history_root(tmp_path) / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    records = index["active_records"]
    if mutation == "duplicate":
        records[1] = records[0]
    elif mutation == "wrong_order":
        records.reverse()
    else:
        extra = dict(records[-1])
        extra["report_id"] = "report-ffffffffffff"
        extra["root_report_id"] = "report-ffffffffffff"
        records.append(extra)
    index_path.write_bytes(_internal_bytes(index))

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.list()


@pytest.mark.parametrize("artifact", ("manifest", "metadata", "transaction"))
def test_each_storage_owned_unsupported_version_fails_closed(
    tmp_path: Path, artifact: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(35))
    history = _history_root(tmp_path)
    bundle = history / "reports" / _id(35)
    if artifact == "manifest":
        manifest_path = bundle / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["manifest_version"] = 2
        manifest_bytes = _internal_bytes(manifest)
        manifest_path.write_bytes(manifest_bytes)
        index_path = history / "index.json"
        index = json.loads(index_path.read_text(encoding="utf-8"))
        index["active_records"][0]["manifest_sha256"] = _sha(manifest_bytes)
        index["active_records"][0]["manifest_byte_count"] = len(manifest_bytes)
        index_path.write_bytes(_internal_bytes(index))
    elif artifact == "metadata":
        metadata_path = bundle / "result-metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["metadata_version"] = 3
        _rewrite_artifact_with_valid_authorities(
            history, _id(35), "result-metadata.json", _internal_bytes(metadata)
        )
    else:
        original = store._complete_postcommit

        def fail_cleanup(*_args: object) -> None:
            raise OSError("injected")

        monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
        assert store.delete(_id(35)).cleanup_pending is True
        monkeypatch.setattr(store, "_complete_postcommit", original)
        transaction_dir = next((history / ".transactions").iterdir())
        transaction_path = transaction_dir / "transaction.json"
        transaction = json.loads(transaction_path.read_text(encoding="utf-8"))
        transaction["transaction_version"] = 2
        transaction_path.write_bytes(_internal_bytes(transaction))

    with pytest.raises(AutomaticReportHistoryVersionError):
        store.list()


@pytest.mark.parametrize(
    ("filename", "payload"),
    (
        ("report.md", b"\xef\xbb\xbfmarkdown\n"),
        ("report.md", b"\xff\n"),
        ("report.md", b"missing-final-lf"),
        ("report.md", b"has\r\ncrlf\r\n"),
        ("report.md", b"canonical-but-not-json-markdown\n"),
        ("report.json", b"\xef\xbb\xbf{}\n"),
        ("report.json", b"\xff\n"),
        ("report.json", b"{}"),
        ("report.json", b"{}\n"),
    ),
)
def test_consistently_hashed_invalid_utf8_canonical_or_cross_file_content_fails(
    tmp_path: Path, filename: str, payload: bytes
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(31))
    history = _history_root(tmp_path)
    _rewrite_artifact_with_valid_authorities(history, _id(31), filename, payload)

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.read(_id(31))


@pytest.mark.parametrize(
    ("limit", "size"),
    (
        (MANIFEST_MAX_BYTES, MANIFEST_MAX_BYTES - 1),
        (MANIFEST_MAX_BYTES, MANIFEST_MAX_BYTES),
        (RESULT_METADATA_MAX_BYTES, RESULT_METADATA_MAX_BYTES),
        (REPORT_MARKDOWN_MAX_BYTES, REPORT_MARKDOWN_MAX_BYTES),
        (REPORT_JSON_MAX_BYTES, REPORT_JSON_MAX_BYTES),
        (INDEX_MAX_BYTES, INDEX_MAX_BYTES),
    ),
)
def test_bounded_read_accepts_exact_and_below_limits(
    tmp_path: Path, limit: int, size: int
) -> None:
    store = _store(tmp_path)
    target = _history_root(tmp_path) / "bounded.bin"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"x" * size)

    assert store._bounded_read(target, limit, "test artifact") == b"x" * size


@pytest.mark.parametrize(
    "limit",
    (
        MANIFEST_MAX_BYTES,
        RESULT_METADATA_MAX_BYTES,
        REPORT_MARKDOWN_MAX_BYTES,
        REPORT_JSON_MAX_BYTES,
    ),
)
def test_bounded_read_rejects_one_byte_over_before_parse(
    tmp_path: Path, limit: int
) -> None:
    store = _store(tmp_path)
    target = _history_root(tmp_path) / "oversize.bin"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"x" * (limit + 1))

    with pytest.raises(AutomaticReportHistoryValidationError):
        store._bounded_read(target, limit, "test artifact")


def test_unknown_orphan_bundle_and_tombstone_fail_closed(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.save(_candidate(32))
    history = _history_root(tmp_path)
    orphan = history / "reports" / _id(33)
    shutil.copytree(history / "reports" / _id(32), orphan)

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.list()

    shutil.rmtree(orphan)
    tombstone = history / ".deletions" / f"txn-{'1' * 32}-{_id(32)}"
    shutil.copytree(history / "reports" / _id(32), tombstone)
    with pytest.raises(AutomaticReportHistoryValidationError):
        store.list()


def test_symlink_entry_under_history_root_fails_closed_when_created(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(34))
    history = _history_root(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = history / "linked"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        return

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.list()


def test_precommit_failure_rolls_back_only_transaction_owned_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(40))
    before = (_history_root(tmp_path) / "index.json").read_bytes()

    def fail_staging(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_write_staging_bundle", fail_staging)
    with pytest.raises(AutomaticReportHistoryWriteError, match="not committed"):
        store.save(_candidate(41))

    assert (_history_root(tmp_path) / "index.json").read_bytes() == before
    assert not (_history_root(tmp_path) / "reports" / _id(41)).exists()
    assert store.list().cleanup_pending is False


def test_failure_after_final_bundle_before_index_commit_removes_exact_new_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(42))
    before = (_history_root(tmp_path) / "index.json").read_bytes()

    def fail_commit(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_commit_index", fail_commit)
    with pytest.raises(AutomaticReportHistoryWriteError, match="not committed"):
        store.save(_candidate(43))

    assert (_history_root(tmp_path) / "index.json").read_bytes() == before
    assert not (_history_root(tmp_path) / "reports" / _id(43)).exists()


@pytest.mark.parametrize(
    "failure_point", ("partial_staging", "validated_staging", "final")
)
def test_restart_reconciles_recognized_precommit_transactions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_point: str,
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(44))
    original_rollback = store._rollback_precommit
    if failure_point == "partial_staging":
        original_staging = store._write_staging_bundle

        def fail_at_partial_staging(
            transaction: object, bundle_bytes: dict[str, bytes]
        ) -> None:
            original_staging(transaction, bundle_bytes)  # type: ignore[arg-type]
            staging = (
                next((_history_root(tmp_path) / ".transactions").iterdir()) / "bundle"
            )
            (staging / "manifest.json").unlink()
            raise OSError("injected")

        monkeypatch.setattr(store, "_write_staging_bundle", fail_at_partial_staging)
    elif failure_point == "validated_staging":

        def fail_publish(*_args: object) -> None:
            raise OSError("injected")

        monkeypatch.setattr(store, "_publish_new_bundle", fail_publish)
    else:

        def fail_commit(*_args: object) -> None:
            raise OSError("injected")

        monkeypatch.setattr(store, "_commit_index", fail_commit)

    def crash_instead_of_rollback(*_args: object) -> None:
        raise SimulatedCrash

    monkeypatch.setattr(store, "_rollback_precommit", crash_instead_of_rollback)
    with pytest.raises(SimulatedCrash):
        store.save(_candidate(45))
    monkeypatch.setattr(store, "_rollback_precommit", original_rollback)
    if failure_point == "partial_staging":
        monkeypatch.setattr(store, "_write_staging_bundle", original_staging)

    restarted = AutomaticReportHistoryStorage(
        tmp_path / "explicit-root", clock=AdvancingClock()
    )
    reconciled = restarted.reconcile()

    assert reconciled.recovered_precommit_count == 1
    assert tuple(item.entry.report_id for item in restarted.list().records) == (
        _id(44),
    )
    assert not (_history_root(tmp_path) / "reports" / _id(45)).exists()
    assert not (_history_root(tmp_path) / ".transactions").exists()


def test_precommit_reconciliation_refuses_changed_final_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(46))
    original_rollback = store._rollback_precommit

    def fail_commit(*_args: object) -> None:
        raise OSError("injected")

    def crash_instead_of_rollback(*_args: object) -> None:
        raise SimulatedCrash

    monkeypatch.setattr(store, "_commit_index", fail_commit)
    monkeypatch.setattr(store, "_rollback_precommit", crash_instead_of_rollback)
    with pytest.raises(SimulatedCrash):
        store.save(_candidate(47))
    monkeypatch.setattr(store, "_rollback_precommit", original_rollback)
    manifest = _history_root(tmp_path) / "reports" / _id(47) / "manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b" ")

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.reconcile()
    assert manifest.exists()
    assert (_history_root(tmp_path) / ".transactions").exists()


def test_postcommit_eviction_cleanup_failure_is_visible_and_reconcilable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    for value in range(50, 55):
        store.save(_candidate(value))
    original = store._complete_postcommit

    def fail_cleanup(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
    result = store.save(_candidate(55))

    assert result.committed is True
    assert result.cleanup_pending is True
    assert len(store.list().records) == 5
    assert store.list().cleanup_pending is True
    assert store.read(_id(55)).cleanup_pending is True
    monkeypatch.setattr(store, "_complete_postcommit", original)
    reconciled = store.reconcile()
    assert reconciled.completed_postcommit_count == 1
    assert reconciled.cleanup_pending is False


def test_restart_finishes_exact_tombstone_after_cleanup_interruption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    for value in range(56, 61):
        store.save(_candidate(value))
    original_remove = store._remove_tree

    def fail_tombstone_remove(path: Path) -> None:
        if path.parent.name == ".deletions":
            raise OSError("injected")
        original_remove(path)

    monkeypatch.setattr(store, "_remove_tree", fail_tombstone_remove)
    result = store.save(_candidate(61))
    assert result.cleanup_pending is True
    tombstones = tuple((_history_root(tmp_path) / ".deletions").iterdir())
    assert len(tombstones) == 1
    assert store.list().cleanup_pending is True

    restarted = AutomaticReportHistoryStorage(
        tmp_path / "explicit-root", clock=AdvancingClock()
    )
    assert restarted.reconcile().completed_postcommit_count == 1
    assert not (_history_root(tmp_path) / ".deletions").exists()
    assert len(restarted.list().records) == 5


def test_restart_retries_transaction_directory_cleanup_without_index_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    original_remove = store._remove_tree

    def fail_transaction_remove(path: Path) -> None:
        if path.parent.name == ".transactions":
            raise OSError("injected")
        original_remove(path)

    monkeypatch.setattr(store, "_remove_tree", fail_transaction_remove)
    result = store.save(_candidate(62))

    assert result.committed is True
    assert result.cleanup_pending is True
    assert store.list().cleanup_pending is True
    restarted = AutomaticReportHistoryStorage(
        tmp_path / "explicit-root", clock=AdvancingClock()
    )
    assert restarted.reconcile().completed_postcommit_count == 1
    assert restarted.read(_id(62)).cleanup_pending is False


def test_delete_cleanup_failure_retains_commit_and_child_independence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(60))
    original = store._complete_postcommit

    def fail_cleanup(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
    deleted = store.delete(_id(60))

    assert deleted.committed is True
    assert deleted.cleanup_pending is True
    assert store.list().records == ()
    assert store.list().cleanup_pending is True
    monkeypatch.setattr(store, "_complete_postcommit", original)
    assert store.reconcile().completed_postcommit_count == 1


def test_mutation_reconciles_pending_cleanup_before_starting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(61))
    original = store._complete_postcommit

    def fail_once(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_once)
    assert store.delete(_id(61)).cleanup_pending is True
    monkeypatch.setattr(store, "_complete_postcommit", original)

    saved = store.save(_candidate(62))
    assert saved.committed is True
    assert store.list().cleanup_pending is False


def test_reconciliation_failure_raises_cleanup_error_and_blocks_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(63))
    original = store._complete_postcommit

    def fail_cleanup(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
    assert store.delete(_id(63)).cleanup_pending is True
    with pytest.raises(AutomaticReportHistoryCleanupError):
        store.reconcile()
    with pytest.raises(AutomaticReportHistoryCleanupError):
        store.save(_candidate(64))
    monkeypatch.setattr(store, "_complete_postcommit", original)
    assert store.reconcile().completed_postcommit_count == 1


def test_candidate_index_hash_mismatch_and_contradictory_index_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(65))

    def fail_cleanup(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
    assert store.delete(_id(65)).cleanup_pending is True
    transaction_dir = next((_history_root(tmp_path) / ".transactions").iterdir())
    candidate = transaction_dir / "candidate-index.json"
    candidate.write_bytes(b"{}\n")
    with pytest.raises(AutomaticReportHistoryValidationError):
        store.list()


def test_unrelated_current_index_is_contradictory_to_pending_transaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    store.save(_candidate(66))
    original = store._complete_postcommit

    def fail_cleanup(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
    assert store.save(_candidate(67)).cleanup_pending is True
    monkeypatch.setattr(store, "_complete_postcommit", original)
    index_path = _history_root(tmp_path) / "index.json"
    index_path.write_bytes(
        _internal_bytes(
            {"index_version": 1, "retention_limit": 5, "active_records": []}
        )
    )

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.reconcile()


def test_unknown_transaction_directory_fails_closed(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.save(_candidate(68))
    transaction = _history_root(tmp_path) / ".transactions" / f"txn-{'1' * 32}"
    transaction.mkdir(parents=True)
    (transaction / "transaction.json").write_bytes(b"{}\n")

    with pytest.raises(AutomaticReportHistoryValidationError):
        store.list()


def test_same_root_instances_share_lock_and_simultaneous_exact_replay(
    tmp_path: Path,
) -> None:
    root = tmp_path / "explicit-root"
    clock = AdvancingClock()
    first = AutomaticReportHistoryStorage(root, clock=clock)
    second = AutomaticReportHistoryStorage(root, clock=clock)
    candidate = _candidate(70)
    barrier = threading.Barrier(2)

    def save(storage: AutomaticReportHistoryStorage) -> tuple[bool, bool]:
        barrier.wait()
        result = storage.save(candidate)
        return result.created, result.idempotent_replay

    assert first._lock is second._lock
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = tuple(executor.map(save, (first, second)))
    assert sorted(results) == [(False, True), (True, False)]
    assert len(first.list().records) == 1


def test_simultaneous_conflicting_same_id_is_first_wins_then_conflict(
    tmp_path: Path,
) -> None:
    root = tmp_path / "explicit-root"
    clock = AdvancingClock()
    stores = (
        AutomaticReportHistoryStorage(root, clock=clock),
        AutomaticReportHistoryStorage(root, clock=clock),
    )
    candidates = (
        _candidate(71),
        _candidate(71, operation="research_report_wikidata_game_profile_run"),
    )
    barrier = threading.Barrier(2)

    def save(index: int) -> str:
        barrier.wait()
        try:
            return stores[index].save(candidates[index]).record.entry.operation
        except AutomaticReportHistoryConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = tuple(executor.map(save, (0, 1)))
    assert results.count("conflict") == 1
    assert len(stores[0].list().records) == 1


def test_two_simultaneous_sixth_writes_serialize_to_five(tmp_path: Path) -> None:
    root = tmp_path / "explicit-root"
    clock = AdvancingClock()
    stores = (
        AutomaticReportHistoryStorage(root, clock=clock),
        AutomaticReportHistoryStorage(root, clock=clock),
    )
    for value in range(80, 85):
        stores[0].save(_candidate(value))
    barrier = threading.Barrier(2)

    def save(value: int) -> str:
        barrier.wait()
        return stores[value % 2].save(_candidate(value)).record.entry.report_id

    with ThreadPoolExecutor(max_workers=2) as executor:
        created = tuple(executor.map(save, (85, 86)))
    records = stores[0].list().records
    assert set(created) == {_id(85), _id(86)}
    assert len(records) == 5
    assert tuple(item.entry.saved_at for item in records) == tuple(
        sorted((item.entry.saved_at for item in records), reverse=True)
    )


def test_save_delete_race_serializes_across_instances(tmp_path: Path) -> None:
    root = tmp_path / "explicit-root"
    clock = AdvancingClock()
    first = AutomaticReportHistoryStorage(root, clock=clock)
    second = AutomaticReportHistoryStorage(root, clock=clock)
    first.save(_candidate(90))
    barrier = threading.Barrier(2)

    def save() -> str:
        barrier.wait()
        return first.save(_candidate(91)).record.entry.report_id

    def delete() -> str:
        barrier.wait()
        return second.delete(_id(90)).deleted_report_id

    with ThreadPoolExecutor(max_workers=2) as executor:
        saved = executor.submit(save)
        deleted = executor.submit(delete)
        assert {saved.result(), deleted.result()} == {_id(90), _id(91)}
    assert tuple(item.entry.report_id for item in first.list().records) == (_id(91),)


@pytest.mark.parametrize("reader", ("list", "read"))
def test_list_and_read_share_the_root_lock_with_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reader: str
) -> None:
    root = tmp_path / "explicit-root"
    clock = AdvancingClock()
    writer = AutomaticReportHistoryStorage(root, clock=clock)
    observer = AutomaticReportHistoryStorage(root, clock=clock)
    writer.save(_candidate(92))
    entered_commit = threading.Event()
    release_commit = threading.Event()
    reader_started = threading.Event()
    original_commit = writer._commit_index

    def blocked_commit(*args: object) -> None:
        entered_commit.set()
        if not release_commit.wait(timeout=2):
            raise AssertionError("test did not release the index commit")
        original_commit(*args)  # type: ignore[arg-type]

    def observe() -> int:
        reader_started.set()
        if reader == "list":
            return len(observer.list().records)
        return len(observer.read(_id(92)).bundle.report_json_bytes)

    monkeypatch.setattr(writer, "_commit_index", blocked_commit)
    with ThreadPoolExecutor(max_workers=2) as executor:
        save_future = executor.submit(writer.save, _candidate(93))
        assert entered_commit.wait(timeout=2)
        read_future = executor.submit(observe)
        assert reader_started.wait(timeout=2)
        assert not read_future.done()
        release_commit.set()
        assert save_future.result().committed is True
        assert read_future.result() > 0


def test_bundle_contains_no_private_storage_or_raw_material(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.save(_candidate(100))
    bundle = _history_root(tmp_path) / "reports" / _id(100)
    content = b"\n".join(path.read_bytes() for path in bundle.iterdir()).lower()

    forbidden = (
        b"raw_provider_response",
        b"raw_review",
        b"reviewer_identity",
        b"browser_html",
        b"browser_capsule",
        b"pairing_token",
        b"bridge_nonce",
        b'"cookie":',
        b'"session":',
        b'"account_identity":',
        b'"payment_state":',
        b"api_key",
        b"prompt_body",
        b"raw_request",
        b"raw_response",
        b"stack_trace",
        b"storage_root",
        os.fsencode(str(tmp_path)).lower(),
    )
    assert all(term not in content for term in forbidden)


@pytest.mark.parametrize("operation", ELIGIBLE_OPERATIONS)
def test_new_saves_use_exact_descriptor_owned_metadata_v2_scope(
    tmp_path: Path, operation: str
) -> None:
    store = _store(tmp_path)
    request = make_request(_id(200), operation=operation)  # type: ignore[arg-type]
    candidate = normalize_published_automatic_report(request)

    saved = store.save(candidate)
    metadata = saved.record.metadata

    assert metadata.metadata_version == 2
    assert metadata.lineage.lineage_version == 2
    assert metadata.regeneration_descriptor == request.regeneration_descriptor
    expected_payload = {
        "scope_version": 2,
        "regeneration_descriptor": request.regeneration_descriptor.model_dump(
            mode="json"
        ),
    }
    canonical = json.dumps(
        expected_payload,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8", "strict")
    assert metadata.lineage.scope_sha256 == _sha(canonical)
    assert metadata.lineage.scope_sha256 == regeneration_scope_sha256(
        request.regeneration_descriptor
    )


def test_combined_partial_modes_keep_the_exact_same_requested_descriptor(
    tmp_path: Path,
) -> None:
    descriptors = []
    for value, mode in enumerate(
        ("combined", "igdb_partial", "wikidata_partial"), start=210
    ):
        request = make_request(
            _id(value),
            operation="research_report_igdb_wikidata_game_profile_run",
            combined_publication_mode=mode,  # type: ignore[arg-type]
        )
        metadata = (
            _store(tmp_path / mode)
            .save(normalize_published_automatic_report(request))
            .record.metadata
        )
        assert metadata.metadata_version == 2
        descriptors.append(metadata.regeneration_descriptor)

    assert descriptors[0] == descriptors[1] == descriptors[2]


def test_browser_descriptors_exclude_ephemeral_handoff_material(tmp_path: Path) -> None:
    forbidden = {
        "pairing_id",
        "pairing_token",
        "bridge_nonce",
        "page_url",
        "page_html",
        "capture_protocol",
        "source_handoff",
        "browser_capsule",
    }
    for value, operation in enumerate(
        (
            "research_report_igdb_steam_store_browser_page_run",
            "research_report_igdb_steam_store_player_feedback_browser_page_run",
        ),
        start=220,
    ):
        metadata = (
            _store(tmp_path / str(value))
            .save(_candidate(value, operation=operation))
            .record.metadata
        )
        assert metadata.metadata_version == 2
        keys = set(metadata.regeneration_descriptor.model_dump(mode="json"))
        assert not (keys & forbidden)


def test_exact_v1_bundle_is_read_only_compatible_and_regeneration_unavailable(
    tmp_path: Path,
) -> None:
    root = tmp_path / "explicit-root"
    report_id = _id(230)
    request = make_request(report_id)
    write_exact_v1_bundle(root, request)
    history = root / "automatic-reports"
    before = {
        path.relative_to(history).as_posix(): path.read_bytes()
        for path in history.rglob("*")
        if path.is_file()
    }
    store = AutomaticReportHistoryStorage(root, clock=AdvancingClock())

    listed = store.list()
    detail = store.read(report_id)

    assert listed.records[0].metadata.metadata_version == 1
    assert detail.bundle.metadata.lineage.lineage_version == 1
    assert detail.bundle.report_markdown_bytes == request.rendered_markdown.encode()
    after = {
        path.relative_to(history).as_posix(): path.read_bytes()
        for path in history.rglob("*")
        if path.is_file()
    }
    assert after == before
    with pytest.raises(
        AutomaticReportHistoryRegenerationUnavailableError,
        match="Same-scope regeneration is unavailable for this history record.",
    ) as raised:
        store.read_regeneration_descriptor(report_id)
    assert report_id not in str(raised.value)
    assert str(tmp_path) not in str(raised.value)


def test_v1_parent_is_valid_but_typed_regeneration_unavailable(tmp_path: Path) -> None:
    root = tmp_path / "explicit-root"
    parent_id = _id(231)
    write_exact_v1_bundle(root, make_request(parent_id))
    store = AutomaticReportHistoryStorage(root, clock=AdvancingClock())

    with pytest.raises(AutomaticReportHistoryRegenerationUnavailableError):
        store.save(
            _candidate(
                232,
                parent_report_id=parent_id,
                refinement_kind="rerun_same_scope",
            )
        )


def test_v2_rerun_requires_descriptor_and_hash_equality(tmp_path: Path) -> None:
    store = _store(tmp_path)
    parent = store.save(_candidate(233))
    request = make_request(
        _id(234),
        parent_report_id=parent.record.entry.report_id,
        refinement_kind="rerun_same_scope",
    )
    changed_descriptor = request.regeneration_descriptor.model_copy(
        update={"selected_title": "Different bounded intent"}
    )
    changed = normalize_published_automatic_report(
        request.model_copy(update={"regeneration_descriptor": changed_descriptor})
    )

    with pytest.raises(AutomaticReportHistoryValidationError, match="same-scope"):
        store.save(changed)


def test_cross_version_same_report_id_is_conflict_not_upgrade(tmp_path: Path) -> None:
    root = tmp_path / "explicit-root"
    report_id = _id(235)
    request = make_request(report_id)
    write_exact_v1_bundle(root, request)
    store = AutomaticReportHistoryStorage(root, clock=AdvancingClock())
    before = (root / "automatic-reports" / "index.json").read_bytes()

    with pytest.raises(AutomaticReportHistoryConflictError):
        store.save(normalize_published_automatic_report(request))

    assert (root / "automatic-reports" / "index.json").read_bytes() == before
    assert store.read(report_id).bundle.metadata.metadata_version == 1


def test_mixed_v1_v2_latest_five_order_delete_and_eviction(tmp_path: Path) -> None:
    root = tmp_path / "explicit-root"
    v1_id = _id(236)
    write_exact_v1_bundle(
        root,
        make_request(v1_id),
        saved_at=datetime(2026, 8, 14, tzinfo=UTC),
    )
    store = AutomaticReportHistoryStorage(root, clock=AdvancingClock())
    v2_id = _id(237)
    store.save(_candidate(237))

    assert tuple(item.entry.report_id for item in store.list().records) == (
        v2_id,
        v1_id,
    )
    store.delete(v2_id)
    assert store.read(v1_id).bundle.metadata.metadata_version == 1
    for value in range(238, 243):
        store.save(_candidate(value))
    assert len(store.list().records) == 5
    with pytest.raises(AutomaticReportHistoryNotFoundError):
        store.read(v1_id)


def test_v1_delete_cleanup_pending_and_reconcile_remain_supported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "explicit-root"
    report_id = _id(243)
    write_exact_v1_bundle(root, make_request(report_id))
    store = AutomaticReportHistoryStorage(root, clock=AdvancingClock())
    original = store._complete_postcommit

    def fail_cleanup(*_args: object) -> None:
        raise OSError("injected")

    monkeypatch.setattr(store, "_complete_postcommit", fail_cleanup)
    assert store.delete(report_id).cleanup_pending is True
    assert store.list().cleanup_pending is True
    monkeypatch.setattr(store, "_complete_postcommit", original)
    assert store.reconcile().completed_postcommit_count == 1
    assert store.list().records == ()


def test_unknown_metadata_v2_lineage_version_is_typed_version_error(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    report_id = _id(244)
    store.save(_candidate(244))
    history = _history_root(tmp_path)
    metadata_path = history / "reports" / report_id / "result-metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["lineage"]["lineage_version"] = 99
    _rewrite_artifact_with_valid_authorities(
        history, report_id, "result-metadata.json", _internal_bytes(metadata)
    )

    with pytest.raises(AutomaticReportHistoryVersionError):
        store.read(report_id)
