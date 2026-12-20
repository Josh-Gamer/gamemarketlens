"""Reject foreign process-fixture authority before any database access."""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from importlib import import_module
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import URL

from tools.verification.offline_isolation import build_offline_child_environment


@pytest.mark.parametrize(
    "changed,accepted",
    [
        ({}, True),
        ({"host": "example.invalid"}, False),
        ({"username": "gmi_g16w_admin_123456abcdef"}, False),
        ({"database": "production"}, False),
        ({"query": {"sslmode": "disable", "options": "unsafe-extra-input"}}, False),
    ],
)
def test_process_child_rejects_foreign_authority_without_echoing_input(
    changed: dict[str, object],
    accepted: bool,
) -> None:
    backend = Path(__file__).resolve().parents[2]
    fields: dict[str, object] = dict(
        username="gmi_g16k_authenticated_123456abcdef",
        password="synthetic-not-for-display-" + "x" * 17,
        host="127.0.0.1",
        port=55432,
        database="gmi_g16w_123456abcdef",
        query={"connect_timeout": "5", "sslmode": "disable"},
    )
    fields.update(changed)
    query = fields["query"]
    assert isinstance(query, dict)
    # No connection is created: the child calls only the actual input validator.
    url = URL.create(
        "postgresql+psycopg",
        username=str(fields["username"]),
        password=str(fields["password"]),
        host=str(fields["host"]),
        port=int(str(fields["port"])),
        database=str(fields["database"]),
        query=query,
    )
    program = """
import json
import sys
from tools.verification.durable_artwork_process_cases import validated_url
from tools.verification.offline_isolation import installed_offline_cli_guards
try:
    with installed_offline_cli_guards():
        validated_url(sys.stdin.read())
    print("accepted")
except Exception as error:
    print(json.dumps(dict(error=type(error).__name__)), file=sys.stderr)
    raise SystemExit(1) from None
"""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", program],
        input=url.render_as_string(hide_password=False),
        cwd=backend,
        env=build_offline_child_environment(backend),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if accepted:
        assert result.returncode == 0
        assert result.stdout == "accepted\n" and result.stderr == ""
    else:
        assert result.returncode == 1
        assert result.stdout == ""
        assert json.loads(result.stderr) == {"error": "AssertionError"}
    assert str(fields["password"]) not in result.stderr
    assert url.render_as_string(hide_password=False) not in result.stderr


@pytest.mark.parametrize("payload", [b'{"pid": 1}\n', b""])
def test_process_message_distinguishes_delivery_from_thread_exit(
    monkeypatch: pytest.MonkeyPatch, payload: bytes
) -> None:
    cases = import_module("tools.verification.durable_artwork_process_cases")
    receive: Callable[[BytesIO, Callable[[], None]], object] = cases.message

    class DelayedExit:
        # Queue.put has delivered the line but Thread.run has not yet returned.
        def __init__(self, *, target: Callable[[], None], daemon: bool) -> None:
            self.target = target
            self.joined = False

        def start(self) -> None:
            self.target()

        def is_alive(self) -> bool:
            return not self.joined

        def join(self, timeout: int) -> None:
            self.joined = True

    monkeypatch.setattr(cases, "threading", SimpleNamespace(Thread=DelayedExit))
    pipe = BytesIO()
    if payload:
        assert receive(BytesIO(payload), pipe.close) == {"pid": 1}
        assert not pipe.closed
    else:
        with pytest.raises(AssertionError):
            receive(BytesIO(payload), pipe.close)
        assert pipe.closed


def test_actual_process_is_killed_and_launcher_reaped_without_database() -> None:
    backend = Path(__file__).resolve().parents[2]
    program = """
import json
import os
from tools.verification.durable_artwork_process_cases import launched, receipt, stopped
from tools.verification.offline_isolation import installed_offline_cli_guards
with installed_offline_cli_guards():
    process = launched(b"offline-process-ownership-probe", "probe")
    try:
        value = receipt(process)
        assert value == dict(pid=process.pid, state="blocked")
        assert process.launcher.poll() is None
        if os.name == "nt":
            assert process.handle is not None
    finally:
        exitcode = stopped(process)
    assert exitcode == (73 if os.name == "nt" else -9)
    assert process.launcher.poll() is not None
    assert process.handle is None
    assert stopped(process) == exitcode
    print(json.dumps(dict(actual=process.pid, launcher=process.launcher.pid,
                          exitcode=exitcode, actual_exit_observed=True,
                          launcher_reaped=True, database_connections=0)))
"""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", program],
        cwd=backend,
        env=build_offline_child_environment(backend),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=45,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    evidence = json.loads(result.stdout)
    assert evidence["actual"] > 0 and evidence["launcher"] > 0
    assert evidence["actual_exit_observed"] and evidence["launcher_reaped"]
    assert evidence["database_connections"] == 0
    assert evidence["exitcode"] == (73 if sys.platform == "win32" else -9)
