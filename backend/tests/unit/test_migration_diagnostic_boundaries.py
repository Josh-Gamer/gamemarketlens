"""Exercise the actual rehearsal boundaries without opening a database."""

from __future__ import annotations

import asyncio
import sys
from contextlib import nullcontext
from datetime import UTC, datetime
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID, uuid4

import psycopg
import pytest
from sqlalchemy.exc import DBAPIError

from alembic import command
from tools.database_diagnostics import Denied, Stage, collect_diagnostics
from tools.verification import postgresql_foundation as pg


def _driver_failure(*args: object) -> None:
    print("private-stderr", file=sys.stderr)
    raise DBAPIError(
        "private-query",
        {"key": "private-parameter"},
        psycopg.errors.LockNotAvailable("private-message"),
    )


@pytest.mark.parametrize(
    ("direction", "stage"), [("upgrade", Stage.UPGRADE), ("downgrade", Stage.ROLLBACK)]
)
def test_original_error_survives_bounded_translation(
    direction: str,
    stage: Stage,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(pg, "_alembic_config", Mock())
    monkeypatch.setattr(command, direction, _driver_failure)
    with (
        collect_diagnostics() as events,
        pytest.raises(pg.FoundationVerificationError) as caught,
    ):
        pg._run_alembic(Mock(), direction, "fixture")
    assert caught.value.category == "migration_failed"
    assert str(caught.value) == "migration_failed"
    assert len(events) == 1 and events[0] is caught.value.diagnostic
    event = events[0]
    assert event.stage is stage and event.code == "55P03"
    assert not event.expected and event.elapsed_ms >= 0
    assert "private-" not in event.safe()
    failure = Mock(side_effect=caught.value)
    monkeypatch.setattr(pg, "run_foundation_verification", failure)
    assert pg.main([]) == 1
    message = pg.safe_failure_message("migration_failed")
    assert capsys.readouterr() == ("", message + "\n")


@pytest.mark.parametrize("stage", [Stage.BEFORE, Stage.UPGRADE, Stage.AFTER, None])
def test_session_diagnostic_precedes_coordinator_translation(
    stage: Stage | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    session = import_module("tools.verification.session_upgrade")
    channel = Mock(return_value=nullcontext(Mock()))
    adapter = SimpleNamespace(online=False, channel=channel)
    previous = SimpleNamespace(catalog=session.BEFORE)
    monkeypatch.setattr(pg, "_alembic_config", Mock())
    for at, module, method in (
        (Stage.BEFORE, session.old, "admit_catalog"),
        (Stage.UPGRADE, command, "upgrade"),
        (Stage.AFTER, session.new, "admit_catalog"),
    ):
        error = (
            Mock(side_effect=AssertionError("private-assertion"))
            if at is Stage.AFTER
            else _driver_failure
        )
        monkeypatch.setattr(module, method, error if at == stage else Mock())

    def run(task: UUID) -> None:
        try:
            asyncio.run(
                session.FixtureAdapter.change(
                    adapter, "upgrade", task, previous, datetime.now(UTC)
                )
            )
        except (AssertionError, DBAPIError):
            raise Denied from None

    monkeypatch.setattr(session, "verify", run)
    with collect_diagnostics() as events:
        assert session.main([str(uuid4())]) == int(stage is not None)
    out, err = capsys.readouterr()
    channel.assert_called_once()
    if stage is None:
        assert out == "OK applied upgrade\n" and not err and not events
    else:
        assert len(events) == 1 and events[0].stage is stage
        assert events[0].code == ("-" if stage is Stage.AFTER else "55P03")
        assert events[0].category == ("assertion" if stage is Stage.AFTER else "driver")
        assert not out and err == events[0].safe() + "\n"
        assert "private-" not in err
