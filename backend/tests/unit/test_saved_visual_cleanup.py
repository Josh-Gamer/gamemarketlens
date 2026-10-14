"""Expired-cache cleanup truthfulness, finite attempts and secret-safe CLI."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, cast
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
)
from tools import saved_visual_cleanup as cli
from tools.saved_visual_cleanup_protocol import (
    CacheState,
    CleanupOrder,
    SavedVisualCleanup,
)


def order() -> CleanupOrder:
    now = datetime.now(UTC).replace(microsecond=0)
    return CleanupOrder(
        SavedReportVisualConfiguration(
            "saved-report-visual-v2",
            uuid4(),
            uuid4(),
            "report-111111111111",
            "a" * 64,
            14593,
            now - timedelta(hours=3),
            now - timedelta(hours=2),
            1,
            1,
            8388608,
            "private-owner",
            "Synthetic cleanup test only.",
            now - timedelta(hours=1),
        ),
        now - timedelta(seconds=1),
        now + timedelta(minutes=10),
    )


def state(*, cleared: bool = False, pid: int = 1) -> CacheState:
    return CacheState(
        datetime.now(UTC),
        "synthetic",
        pid,
        True,
        cleared,
        cleared,
        cleared,
        0 if cleared else 123,
        0 if cleared else 456,
        "b" * 64,
    )


class FakeCleanup(SavedVisualCleanup):
    def __init__(self, states: list[CacheState | BaseException]) -> None:
        super().__init__(cast(Engine, None), cast(Engine, None))
        self.states = states
        self.reads = 0
        self.writes = 0
        self.write_error = False

    def read(self, value: CleanupOrder) -> CacheState:
        self.reads += 1
        item = self.states.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def close(self, value: CleanupOrder, database: str) -> bool:
        self.writes += 1
        if self.write_error:
            raise RuntimeError("postgres://private-password and private body")
        return True


def test_success_and_minimized_receipt() -> None:
    value = order()
    service = FakeCleanup([state(), state(cleared=True, pid=2)])
    result = service.run(value, "close")
    assert result["outcome"] == "cleared_readback"
    assert result["transaction"] == "commit_confirmed"
    assert result["verified_cleared"] is True
    assert result["claims_unchanged"] is True
    assert service.writes == 1 and service.reads == 2
    raw = json.dumps(result)
    assert str(value.config.owner_user_id) not in raw
    assert "synthetic" not in raw and "backend_pid" not in raw


@pytest.mark.parametrize(
    "change", ["future", "ended", "early", "long", "v1", "short", "manual"]
)
def test_invalid_or_outside_window_has_zero_connections(change: str) -> None:
    value = order()
    if change == "future":
        value = replace(
            value, starts_at=value.ends_at, ends_at=value.ends_at + timedelta(minutes=1)
        )
    elif change == "ended":
        value = replace(value, ends_at=value.starts_at)
    elif change == "early":
        value = replace(value, starts_at=value.config.starts_at)
    elif change == "long":
        value = replace(value, ends_at=value.starts_at + timedelta(hours=2))
    elif change == "short":
        value = replace(value, ends_at=datetime.now(UTC) + timedelta(seconds=14))
    elif change == "manual":
        value = replace(
            value,
            config=replace(
                value.config, version="saved-report-visual-v3", display_ends_at=None
            ),
        )
    else:
        value = replace(
            value, config=replace(value.config, version="saved-report-visual-v1")
        )
    service = FakeCleanup([])
    assert service.run(value, "close")["verified_cleared"] is False
    assert service.writes == service.reads == 0


@pytest.mark.parametrize("mode", ["close", "readback"])
def test_already_closed_never_repeats_write(mode: str) -> None:
    service = FakeCleanup([state(cleared=True), state(cleared=True, pid=2)])
    result = service.run(order(), cast(Literal["close", "readback"], mode))
    assert result["verified_cleared"] is True
    assert result["transaction"] == "not_attempted"
    assert service.writes == 0


def test_readback_only_does_not_mutate_open_cache() -> None:
    service = FakeCleanup([state(), state(pid=2)])
    assert service.run(order(), "readback")["outcome"] == "not_verified"
    assert service.writes == 0


@pytest.mark.parametrize("change", ["exact", "clock", "absent"])
def test_preflight_mismatch_stops_write(change: str) -> None:
    before: CacheState | Exception = state()
    if change == "exact":
        before = replace(state(), exact=False)
    elif change == "clock":
        before = replace(state(), observed_at=order().ends_at)
    else:
        before = ValueError("private SQL parameters")
    service = FakeCleanup([before])
    result = service.run(order(), "close")
    assert result["verified_cleared"] is False
    assert service.writes == 0 and service.reads == 1
    assert "private" not in json.dumps(result)


@pytest.mark.parametrize(
    "change", ["claims", "exact", "web", "pdf", "closed", "pid", "database", "clock"]
)
def test_invalid_readback_never_claims_success(change: str) -> None:
    before, after = state(), state(cleared=True, pid=2)
    changes: dict[str, dict[str, Any]] = {
        "claims": {"claims_sha256": "c" * 64},
        "exact": {"exact": False},
        "web": {"web_null": False},
        "pdf": {"pdf_null": False},
        "closed": {"closed": False},
        "pid": {"backend_pid": 1},
        "database": {"database": "other"},
        "clock": {"observed_at": order().ends_at},
    }
    service = FakeCleanup([before, replace(after, **changes[change])])
    result = service.run(order(), "close")
    assert result["verified_cleared"] is False
    assert result["transaction"] == "commit_confirmed"
    assert service.writes == 1


def test_commit_unknown_reconciles_readback_without_replay() -> None:
    service = FakeCleanup([state(), state(cleared=True, pid=2)])
    service.write_error = True
    result = service.run(order(), "close")
    assert result["verified_cleared"] is True
    assert result["transaction"] == "outcome_unknown"
    assert service.writes == 1
    assert "password" not in json.dumps(result)


def test_readback_failure_then_manual_inspect_and_no_repeated_write() -> None:
    service = FakeCleanup([state(), RuntimeError("private-password")])
    value = order()
    result = service.run(value, "close")
    assert result["outcome"] == "readback_unknown"
    assert result["transaction"] == "commit_confirmed"
    service.states = [state()]
    assert service.run(value, "close")["outcome"] == "attempt_already_used"
    assert service.writes == 1
    service.states = [state(cleared=True), state(cleared=True, pid=3)]
    assert service.run(value, "readback")["verified_cleared"] is True
    assert service.writes == 1


@pytest.mark.parametrize("phase", ["close", "readback"])
def test_interrupt_preserves_outcome(
    phase: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = FakeCleanup(
        [
            state(),
            KeyboardInterrupt() if phase == "readback" else state(cleared=True, pid=2),
        ]
    )
    if phase == "close":
        monkeypatch.setattr(service, "close", Mock(side_effect=KeyboardInterrupt()))
    result = service.run(order(), "close")
    assert result["mutation_attempts"] == 1
    if phase == "close":
        assert result["transaction"] == "outcome_unknown"
        assert result["verified_cleared"] is True
    else:
        assert result["transaction"] == "commit_confirmed"
        assert result["outcome"] == "readback_unknown"
        assert result["verified_cleared"] is False


@pytest.mark.parametrize("timeout", [15, 20, 25, 30])
def test_transport_has_finite_tls_and_no_pool(
    timeout: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    create = Mock()
    monkeypatch.setattr(cli, "create_engine", create)
    cli.engine(
        "database.example.invalid", "db", "operator", "not-a-real-secret", timeout
    )
    kwargs = create.call_args.kwargs
    assert kwargs["poolclass"] is NullPool
    assert kwargs["echo"] is False and kwargs["hide_parameters"] is True
    assert kwargs["connect_args"]["connect_timeout"] == timeout
    assert kwargs["connect_args"]["sslmode"] == "verify-full"
    assert kwargs["connect_args"]["channel_binding"] == "require"
    assert Path(kwargs["connect_args"]["sslrootcert"]).is_file()


@pytest.mark.parametrize("timeout", [0, 5, 14, 31])
def test_invalid_connection_timeout_is_rejected(timeout: int) -> None:
    with pytest.raises(ValueError, match="Invalid connection timeout"):
        cli.engine("db.example.invalid", "db", "operator", "synthetic", timeout)
    with pytest.raises(ValueError, match="Invalid connection timeout"):
        SavedVisualCleanup(cast(Engine, None), cast(Engine, None), timeout)


def test_each_late_connection_is_refused_before_engine_use() -> None:
    migration, operator = Mock(), Mock()
    service = SavedVisualCleanup(migration, operator, 30)
    short = replace(order(), ends_at=datetime.now(UTC) + timedelta(seconds=29))
    with pytest.raises(ValueError, match="Insufficient connection window"):
        service.read(short)
    assert service.close(short, "synthetic") is False
    migration.connect.assert_not_called()
    operator.begin.assert_not_called()


def test_noninteractive_password_has_no_echo_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    prompt = Mock()
    monkeypatch.setattr("getpass.getpass", prompt)
    with pytest.raises(ValueError, match="private terminal"):
        cli.password("Migration")
    prompt.assert_not_called()


def test_receipt_reservation_and_durable_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "receipt.jsonl"
    with path.open("x", encoding="utf-8", newline="\n") as output:
        cli.append_receipt(output, {"outcome": "started_no_final_receipt"})
        cli.append_receipt(output, {"verified_cleared": True})
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows == [{"outcome": "started_no_final_receipt"}, {"verified_cleared": True}]
    with pytest.raises(FileExistsError):
        # A previous receipt must never be replaced.
        path.open("x", encoding="utf-8")


@pytest.mark.parametrize(
    "case", ["success", "future", "existing", "oversize", "duplicate", "short"]
)
def test_cli_boundaries(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    value = order()
    if case == "future":
        value = replace(
            value, starts_at=value.ends_at, ends_at=value.ends_at + timedelta(minutes=1)
        )
    if case == "short":
        value = replace(value, ends_at=datetime.now(UTC) + timedelta(seconds=14))
    selector, receipt = tmp_path / "selector.json", tmp_path / "receipt.jsonl"
    raw = json.dumps(value.config.document(), ensure_ascii=True)
    if case == "oversize":
        raw += " " * 2049
    elif case == "duplicate":
        raw = raw[:-1] + ', "version": "saved-report-visual-v2"}'
    selector.write_text(raw, encoding="utf-8")
    if case == "existing":
        receipt.write_text("preserved", encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        [
            "cleanup",
            "close",
            "--selector",
            str(selector),
            "--window-start",
            value.starts_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "--window-end",
            value.ends_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "--host",
            "db.example.invalid",
            "--database",
            "synthetic",
            "--migration-user",
            "migration",
            "--operator-user",
            "operator",
            "--receipt",
            str(receipt),
        ],
    )
    prompt, build = Mock(return_value="never-real"), Mock(return_value=Mock())
    monkeypatch.setattr(cli, "password", prompt)
    monkeypatch.setattr(cli, "engine", build)
    service = Mock()
    service.run.return_value = {
        "verified_cleared": True,
        "outcome": "cleared_readback",
        "transaction": "commit_confirmed",
    }
    factory = Mock(return_value=service)
    monkeypatch.setattr(cli, "SavedVisualCleanup", factory)
    code = cli.main()
    output = capsys.readouterr().out
    assert "never-real" not in output and str(value.config.owner_user_id) not in output
    if case == "success":
        assert code == 0 and prompt.call_count == build.call_count == 2
        rows = [json.loads(line) for line in receipt.read_text().splitlines()]
        assert rows[0]["verified_cleared"] is False
        assert rows[1]["verified_cleared"] is True
        service.run.assert_called_once()
    else:
        assert code != 0
        prompt.assert_not_called()
        build.assert_not_called()
        factory.assert_not_called()
        if case == "existing":
            assert receipt.read_text() == "preserved"
