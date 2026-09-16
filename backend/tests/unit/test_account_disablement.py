"""Phase 6G - R4 request, privacy and transaction-outcome regressions."""

from __future__ import annotations

import io
import json
import sys
import warnings
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.account_disablement import (
    DisablementError,
    DisablementRequest,
    DisablementResult,
    DisablementTarget,
    InspectionResult,
)
from game_market_intel.storage.postgresql import account_disablement as adapter
from tools import account_disablement as cli

MESSAGE = (
    "The anyio.abc.BlockingPortal alias is deprecated, "
    "use anyio.from_thread.BlockingPortal instead."
)


def request_for(directory: Path) -> DisablementRequest:
    now = datetime.now(UTC)
    return DisablementRequest(
        operation_id=uuid4(),
        owner=uuid4(),
        action="disable_preserve_data",
        reason="author_verified_request",
        authorization_basis="Synthetic verification",
        valid_from=now - timedelta(minutes=1),
        valid_until=now + timedelta(minutes=10),
        target=DisablementTarget(
            host="synthetic.example.invalid",
            port=5432,
            database="synthetic",
            operator="synthetic_operator",
            ca_file=directory / "ca.pem",
        ),
    )


def result_for(request: DisablementRequest) -> dict[str, Any]:
    return dict(
        operation_id=str(request.operation_id),
        outcome="disabled",
        occurred_at=datetime.now(UTC).isoformat(),
        disabled_at=datetime.now(UTC).isoformat(),
        status_changed=True,
        revoked_count=2,
        eligibility_changed=False,
        replayed=False,
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("action", "enable"),
        ("reason", "anything"),
        ("owner", []),
        ("operation_id", None),
        ("password", "secret"),
        ("target", {"dsn": "secret"}),
        ("all_users", True),
    ],
)
def test_strict_request(tmp_path: Path, field: str, value: object) -> None:
    raw = request_for(tmp_path).model_dump(mode="json")
    raw[field] = value
    path = tmp_path / "request.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(DisablementError, match="invalid_request"):
        cli.load_request(path)


@pytest.mark.parametrize("change", ["expired", "future", "long", "naive", "blank"])
def test_request_window(tmp_path: Path, change: str) -> None:
    request = request_for(tmp_path)
    now = datetime.now(UTC)
    changes: dict[str, Any] = {
        "expired": {"valid_until": now - timedelta(seconds=1)},
        "future": {"valid_from": now + timedelta(seconds=1)},
        "long": {"valid_until": now + timedelta(days=1)},
        "naive": {"valid_from": now.replace(tzinfo=None)},
        "blank": {"authorization_basis": " "},
    }
    with pytest.raises(DisablementError):
        request.model_copy(update=changes[change]).validate_at(now)


def test_duplicate_and_large_json(tmp_path: Path) -> None:
    path = tmp_path / "request.json"
    for raw in ('{"owner":1,"owner":2}', " " * 16_385):
        path.write_text(raw, encoding="utf-8")
        with pytest.raises(DisablementError):
            cli.load_request(path)


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        ("before", "rolled_back"),
        ("commit", "commit_uncertain"),
        ("after_commit", "commit_uncertain"),
        ("close", "committed_receipt_incomplete"),
        ("rollback", "rollback_unconfirmed"),
    ],
)
def test_no_retry_commit_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str, expected: str
) -> None:
    request = request_for(tmp_path)
    connection = MagicMock()
    connection.autocommit = True
    committed = []
    connection.execute.return_value.fetchone.return_value = {
        "result": result_for(request)
    }

    def admit(*args: object) -> None:
        if failure in ("before", "rollback"):
            raise RuntimeError("private sentinel")

    def commit() -> None:
        if failure == "commit":
            raise OSError("private sentinel")
        committed.append(True)
        if failure == "after_commit":
            raise OSError("private sentinel")

    monkeypatch.setattr(adapter, "admit_operator", admit)
    connection.commit.side_effect = commit
    if failure == "close":
        connection.close.side_effect = OSError("private sentinel")
    if failure == "rollback":
        connection.rollback.side_effect = OSError("private sentinel")
    factory = MagicMock(return_value=connection)
    with pytest.raises(DisablementError) as caught:
        adapter.PostgresqlAccountDisablement(factory).run(request, "disable")
    assert caught.value.outcome == expected
    assert "private" not in str(caught.value)
    assert factory.call_count == 1
    assert connection.commit.call_count == (
        0 if failure in ("before", "rollback") else 1
    )
    assert connection.close.call_count == 1
    assert bool(committed) == (failure in ("after_commit", "close"))
    assert connection.rollback.call_count == (0 if failure == "close" else 1)


def test_inspect_only_read_transaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = request_for(tmp_path)
    connection = MagicMock()
    connection.autocommit = True
    connection.execute.return_value.fetchone.return_value = {
        "result": dict(
            operation_id=str(request.operation_id),
            outcome="observed",
            historical_outcome="uncertain",
            invariants_satisfied=True,
            retained_sessions=2,
            unrevoked_sessions=0,
        )
    }
    monkeypatch.setattr(adapter, "admit_operator", lambda *args: None)
    result = adapter.PostgresqlAccountDisablement(lambda: connection).run(
        request, "inspect"
    )
    assert (
        isinstance(result, InspectionResult)
        and result.historical_outcome == "uncertain"
    )
    sql = [call.args[0] for call in connection.execute.call_args_list]
    assert sql[0] == "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"
    assert all(
        "disable_account(" not in value and "FOR UPDATE" not in value for value in sql
    )
    connection.commit.assert_not_called()
    connection.rollback.assert_called_once()


@pytest.mark.parametrize("both", [False, True])
def test_cli_commit_receipt_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, both: bool
) -> None:
    request = request_for(tmp_path)
    path = tmp_path / "private.json"
    path.write_text(request.model_dump_json(), encoding="utf-8")
    result = DisablementResult.model_validate_json(json.dumps(result_for(request)))
    service = MagicMock()
    service.run.return_value = result
    monkeypatch.setattr(cli, "PostgresqlAccountDisablement", lambda *args: service)

    class Broken(io.StringIO):
        def write(self, value: str) -> int:
            raise OSError("private sentinel")

    err = Broken() if both else io.StringIO()
    monkeypatch.setattr(sys, "stdout", Broken())
    monkeypatch.setattr(sys, "stderr", err)
    assert (
        cli.main(
            ["disable", "--request", str(path)], password_input=lambda: "synthetic"
        )
        == 3
    )
    service.run.assert_called_once()
    if not both:
        payload = json.loads(err.getvalue())
        assert payload["outcome"] == "committed_receipt_incomplete"
        assert payload["transaction"] == "commit_confirmed"
        for private in (str(request.owner), "sentinel", str(path), "synthetic"):
            assert private not in err.getvalue()


def test_help_never_reads_password() -> None:
    password = MagicMock(side_effect=AssertionError("must not read"))
    assert cli.main(["--help"], password_input=password) == 0
    password.assert_not_called()


@pytest.mark.parametrize(
    ("message", "category", "module", "count"),
    [
        (MESSAGE, DeprecationWarning, "starlette.testclient", 0),
        (MESSAGE, DeprecationWarning, "other.testclient", 1),
        ("different warning", DeprecationWarning, "starlette.testclient", 1),
        (MESSAGE, UserWarning, "starlette.testclient", 1),
        (MESSAGE + " extra", DeprecationWarning, "starlette.testclient", 1),
        (MESSAGE, DeprecationWarning, "starlette.testclient_extra", 1),
    ],
)
def test_warning_filter_is_exact(
    message: str, category: type[Warning], module: str, count: int
) -> None:
    with warnings.catch_warnings(record=True) as found:
        warnings.warn_explicit(message, category, "synthetic.py", 1, module=module)
    assert len(found) == count, (message, category, module)


def test_connection_failure_does_not_claim_rollback(tmp_path: Path) -> None:
    factory = MagicMock(side_effect=OSError("private sentinel"))
    with pytest.raises(DisablementError, match="^unavailable$"):
        adapter.PostgresqlAccountDisablement(factory).run(
            request_for(tmp_path), "disable"
        )
    factory.assert_called_once()


def test_inspection_read_failure_stays_uncertain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    connection = MagicMock()
    connection.autocommit = True
    monkeypatch.setattr(adapter, "admit_operator", lambda *args: None)

    def execute(statement: str, *args: object) -> object:
        if "inspect_account_disablement" in statement:
            raise OSError("private sentinel")
        return MagicMock()

    connection.execute.side_effect = execute
    with pytest.raises(DisablementError, match="^inspection_uncertain$"):
        adapter.PostgresqlAccountDisablement(lambda: connection).run(
            request_for(tmp_path), "inspect"
        )
    connection.commit.assert_not_called()
    connection.rollback.assert_called_once()
    assert all(
        "disable_account(" not in call.args[0]
        for call in connection.execute.call_args_list
    )
