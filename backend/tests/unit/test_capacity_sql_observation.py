"""SQL diagnostics preserve failure evidence, bounds and parameter privacy."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from tools.verification import capacity_sql_observation as observation


@pytest.mark.parametrize("limit,retained,dropped", [(20, 6, 0), (2, 2, 4)])
def test_failure_trace_keeps_timing_and_reports_overflow(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    limit: int,
    retained: int,
    dropped: int,
) -> None:
    callbacks: dict[str, Any] = {}
    removed: list[str] = []
    monkeypatch.setattr(
        event,
        "listen",
        lambda target, name, callback: callbacks.update({name: callback}),
    )
    monkeypatch.setattr(
        event, "remove", lambda target, name, callback: removed.append(name)
    )
    connection = SimpleNamespace(
        connection=SimpleNamespace(
            driver_connection=SimpleNamespace(info=SimpleNamespace(backend_pid=41))
        )
    )
    failure = RuntimeError("PRIVATE-FAILURE")
    with pytest.raises(RuntimeError) as caught:
        with observation.observe_sql(tmp_path, limit=limit):
            callbacks["begin"](connection)
            callbacks["before_cursor_execute"](
                connection,
                None,
                "SELECT synthetic(:value)",
                {"value": "PRIVATE-INPUT"},
                None,
                False,
            )
            callbacks["after_cursor_execute"](connection, None, "", {}, None, False)
            callbacks["before_cursor_execute"](
                connection,
                None,
                "SELECT blocked(:value)",
                {"value": "PRIVATE-INPUT"},
                None,
                False,
            )
            callbacks["handle_error"](
                SimpleNamespace(
                    connection=connection,
                    original_exception=SimpleNamespace(sqlstate="55P03"),
                )
            )
            callbacks["rollback"](connection)
            raise failure
    assert caught.value is failure
    assert set(removed) == set(callbacks)
    raw = (tmp_path / "sql-timing.json").read_text()
    rows = json.loads(raw)
    assert len(rows) == retained
    assert [row["action"] for row in rows[-2:]] == ["error", "rollback"]
    assert rows[-2]["sqlstate"] == "55P03"
    assert all(row["pid"] == 41 for row in rows)
    assert [row["at"] for row in rows] == sorted(row["at"] for row in rows)
    assert "PRIVATE-INPUT" not in raw and "PRIVATE-FAILURE" not in raw
    assert json.loads((tmp_path / "sql-timing-summary.json").read_text()) == dict(
        retained=retained, dropped=dropped, limit=limit
    )


@pytest.mark.parametrize("limit", [0, -1, 50001, True])
def test_invalid_bound_does_not_install_listeners(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, limit: int
) -> None:
    monkeypatch.setattr(
        event, "listen", lambda *_args: pytest.fail("Listener installed")
    )
    with pytest.raises(ValueError, match="limit"):
        with observation.observe_sql(tmp_path, limit=limit):
            pytest.fail("Invalid observation entered")
