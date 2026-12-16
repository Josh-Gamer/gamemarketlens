"""Synthetic task-PG controls. No server, credentials or production operations."""

from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, call, patch
from uuid import UUID

import psycopg
import pytest
from sqlalchemy import URL, event
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError

from alembic import command
from tools.database_diagnostics import Stage, capture, collect_diagnostics
from tools.verification import coverage_editions_postgresql as editions
from tools.verification import evaluation_postgresql as evaluation
from tools.verification import migration_rehearsal as lab
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import installed_offline_cli_guards

TASK = UUID("af6c6e99-4df0-41fc-b75c-0b972a101380")
SUFFIX = TASK.hex[:12]
DATABASE = "gmi_g16w_" + SUFFIX
LOGIN = "gmi_g16k_migration_" + SUFFIX
PRIVATE = "synthetic-sensitive-details"


def fixture() -> tuple[MagicMock, MagicMock, MagicMock]:
    engine = MagicMock(spec=Engine)
    engine.url = URL.create(
        "postgresql+psycopg", host="127.0.0.1", database=DATABASE, username=LOGIN
    )
    writer = MagicMock(spec=Connection)
    reader = MagicMock(spec=Connection)
    engine.connect.side_effect = [writer, reader]
    reader.__enter__.return_value = reader
    writer.engine = engine
    writer.exec_driver_sql.return_value.one.return_value = (DATABASE, LOGIN, LOGIN)
    writer.in_transaction.return_value = True
    writer.connection.driver_connection.info = SimpleNamespace(
        hostaddr="127.0.0.1", dbname=DATABASE, user=LOGIN
    )
    return engine, writer, reader


@pytest.mark.parametrize("module", [editions, evaluation])
def test_versioned_rollback_and_readback(module: ModuleType) -> None:
    engine, writer, reader = fixture()
    with (
        collect_diagnostics() as events,
        patch.object(module, "_check") as check,
        patch.object(pg, "_alembic_config") as config,
        patch.object(command, "upgrade") as upgrade,
    ):
        target: ModuleType
        if module is evaluation:
            evaluation.verify_disposition(engine)
            expected = [
                call(writer, evaluation.standing),
                call(writer, evaluation.disposition),
                call(reader, evaluation.standing),
            ]
            target = evaluation.disposition
        else:
            editions.verify(engine)
            expected = [
                call(writer, installed=False),
                call(writer, installed=True),
                call(reader, installed=False),
            ]
            target = editions.candidate
    assert check.call_args_list == expected and not events
    config.assert_called_once_with(writer)
    upgrade.assert_called_once_with(config.return_value, target.REVISION)
    writer.begin.return_value.rollback.assert_called_once_with()
    writer.commit.assert_not_called()
    assert engine.connect.call_count == 2


@pytest.mark.parametrize(
    "stage",
    [
        Stage.SETUP,
        Stage.CONNECT,
        Stage.IDENTITY,
        Stage.BEFORE,
        Stage.UPGRADE,
        Stage.AFTER,
        Stage.ROLLBACK,
        Stage.READBACK,
    ],
)
def test_rehearsal_stops_at_failure(stage: Stage) -> None:
    engine, writer, reader = fixture()
    failure = AssertionError(PRIVATE)
    with (
        collect_diagnostics() as events,
        patch.object(evaluation, "_check") as check,
        patch.object(pg, "_alembic_config"),
        patch.object(command, "upgrade") as upgrade,
    ):
        if stage == Stage.SETUP:
            engine.url = engine.url.set(host="example.invalid")
        elif stage == Stage.CONNECT:
            engine.connect.side_effect = failure
        elif stage == Stage.IDENTITY:
            writer.exec_driver_sql.return_value.one.return_value = (DATABASE, LOGIN, "")
        elif stage == Stage.UPGRADE:
            upgrade.side_effect = DBAPIError(
                PRIVATE, (PRIVATE,), psycopg.errors.InsufficientPrivilege(PRIVATE)
            )
        elif stage == Stage.ROLLBACK:
            writer.begin.return_value.rollback.side_effect = failure
        else:
            steps = [Stage.BEFORE, Stage.AFTER, Stage.READBACK]
            check.side_effect = [None] * steps.index(stage) + [failure]
        with pytest.raises((ValueError, AssertionError, DBAPIError)):
            evaluation.verify_disposition(engine)
    assert len(events) == 1 and events[0].stage is stage
    assert events[0].code == ("42501" if stage == Stage.UPGRADE else "-")
    assert not events[0].expected and PRIVATE not in events[0].safe()
    assert engine.connect.call_count == (
        0 if stage == Stage.SETUP else 2 if stage == Stage.READBACK else 1
    )
    if stage not in (Stage.SETUP, Stage.CONNECT):
        writer.begin.return_value.rollback.assert_called_once_with()
    if stage != Stage.READBACK:
        reader.__enter__.assert_not_called()
    writer.commit.assert_not_called()
    assert upgrade.call_count <= 1


def test_rollback_failure_does_not_erase_first_failure() -> None:
    engine, writer, _ = fixture()
    writer.begin.return_value.rollback.side_effect = ConnectionError(PRIVATE)
    with (
        collect_diagnostics() as events,
        patch.object(editions, "_check", side_effect=AssertionError(PRIVATE)),
        patch.object(command, "upgrade") as upgrade,
        pytest.raises(ConnectionError),
    ):
        editions.verify(engine)
    assert [e.stage for e in events] == [Stage.BEFORE, Stage.ROLLBACK]
    assert all(PRIVATE not in e.safe() and not e.expected for e in events)
    upgrade.assert_not_called()
    writer.commit.assert_not_called()
    engine.connect.assert_called_once_with()


def test_delay_detaches_on_normal_exit() -> None:
    _, writer, _ = fixture()
    writer.in_transaction.return_value = False
    with (
        collect_diagnostics() as events,
        installed_offline_cli_guards(),
        patch.object(lab, "namespace_suffix", return_value=SUFFIX),
        patch.object(event, "listen") as listen,
        patch.object(event, "remove") as remove,
        lab.delayed_cursors(writer, TASK, milliseconds=0) as count,
    ):
        listener = listen.call_args.args[-1]
        listener()
    assert count.completed == 1 and not events
    remove.assert_called_once_with(writer, "after_cursor_execute", listener)


@pytest.mark.parametrize("delay", [0, 790])
def test_cursor_delay_is_connection_local_and_removed_after_failure(delay: int) -> None:
    _, writer, _ = fixture()
    writer.in_transaction.return_value = False
    with (
        collect_diagnostics() as events,
        installed_offline_cli_guards(),
        patch.object(lab, "namespace_suffix", return_value=SUFFIX),
        patch.object(lab, "sleep") as sleep,
        patch.object(event, "listen") as listen,
        patch.object(event, "remove") as remove,
    ):
        with (
            pytest.raises(AssertionError),
            lab.delayed_cursors(writer, TASK, milliseconds=delay) as count,
            capture(Stage.BEFORE),
        ):
            listener = listen.call_args.args[-1]
            listener()
            listener()
            raise AssertionError(PRIVATE)
        assert count.completed == 2
        assert sleep.call_args_list == ([call(0.79)] * 2 if delay else [])
        listen.assert_called_once_with(writer, "after_cursor_execute", listener)
        remove.assert_called_once_with(writer, "after_cursor_execute", listener)
        writer.exec_driver_sql.assert_not_called()
    assert [e.stage for e in events] == [Stage.BEFORE]


@pytest.mark.parametrize(
    "fault", ["task", "role", "address", "database", "transaction", "closed", "delay"]
)
def test_delay_refuses_wrong_scope_before_listener(fault: str) -> None:
    _, writer, _ = fixture()
    writer.in_transaction.return_value = fault == "transaction"
    if fault == "closed":
        writer.connection.driver_connection = None
    if fault in ("role", "database", "address"):
        key = {"role": "user", "database": "dbname", "address": "hostaddr"}[fault]
        setattr(writer.connection.driver_connection.info, key, PRIVATE)
    with (
        collect_diagnostics() as events,
        installed_offline_cli_guards(),
        patch.object(
            lab, "namespace_suffix", return_value="wrong" if fault == "task" else SUFFIX
        ),
        patch.object(event, "listen") as listen,
        pytest.raises(ValueError),
        lab.delayed_cursors(writer, TASK, milliseconds=-1 if fault == "delay" else 790),
    ):
        pytest.fail("invalid scope reached the rehearsal")
    assert len(events) == 1 and events[0].stage is Stage.SETUP
    listen.assert_not_called()
