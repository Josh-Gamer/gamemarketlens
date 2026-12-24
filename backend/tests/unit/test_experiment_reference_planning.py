"""SC154 Owner planning contract and unchanged independent receipt checks."""

from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from tools import experiment_reference_operator as audit
from tools import experiment_sealed_transfer as sealed
from tools import experiment_transfer as handoff


def _owner() -> Mock:
    reader = Mock(spec=Connection)
    reader.in_transaction.return_value = True
    reader.in_nested_transaction.return_value = False
    raw = reader.connection.driver_connection
    raw.autocommit = False
    raw.info.transaction_status = TransactionStatus.INTRANS
    reader.exec_driver_sql.return_value.one_or_none.return_value = ("4", "4", "off")
    return reader


@pytest.mark.parametrize("committed", [True, False])
@pytest.mark.parametrize("recovery", [True, False])
def test_inspect_plans_only_the_new_citation_snapshot(
    committed: bool, recovery: bool
) -> None:
    reader = _owner()
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    evidence = Mock(spec=audit.Evidence, expected=Mock(), trial=uuid4())
    link = evidence.transfer
    link.comparison_approval = "b" * 64 if recovery else None
    actor = "c" * 64
    pin = evidence.expected
    pin.basis = "d" * 64
    actual = reader.execute.return_value.scalar_one_or_none
    actual.return_value = pin.basis
    with (
        patch.object(handoff, "inspect", return_value=committed) as history,
        patch.object(sealed, "verify") as verify,
        patch.object(audit, "_virtual_basis", return_value=pin.basis) as virtual,
    ):
        assert audit.inspect_receipt(reader, evidence, actor=actor) is committed
        history.assert_called_once_with(reader, link, pin, actor)
        verify.assert_called_once_with(reader, link, pin, evidence.trial, committed)
        if committed:
            actual.assert_called_once_with()
            virtual.assert_not_called()
        else:
            virtual.assert_called_once_with(
                reader, evidence.fields.return_value, link.sealed_study, pin.head
            )
            reader.execute.assert_not_called()
        reader.exec_driver_sql.assert_called_once()
        sql = reader.exec_driver_sql.call_args.args[0]
        if recovery:
            # The final true scopes each option to this transaction only.
            assert sql.count("set_config(") == 3
            for name, value in (
                ("join_collapse_limit", "4"),
                ("from_collapse_limit", "4"),
                ("jit", "off"),
            ):
                assert f"pg_catalog.set_config('{name}','{value}',true)" in sql
            assert "current_setting('transaction_read_only')='on'" in sql
            assert "current_setting('transaction_isolation')='repeatable read'" in sql
            assert "timeout" not in sql and ";" not in sql
        else:
            assert sql == "SHOW transaction_read_only"
        actual.return_value = virtual.return_value = "e" * 64
        with pytest.raises(PermissionError, match="basis"):
            audit.inspect_receipt(reader, evidence, actor=actor)
        assert history.call_count == verify.call_count == 2
    reader.commit.assert_not_called()
    reader.rollback.assert_not_called()


@pytest.mark.parametrize("bad", ["idle", "nested", "autocommit", "lost", "missing"])
def test_citation_inspection_needs_the_existing_owner_transaction(bad: str) -> None:
    reader = _owner()
    raw = reader.connection.driver_connection
    if bad == "idle":
        reader.in_transaction.return_value = False
    elif bad == "nested":
        reader.in_nested_transaction.return_value = True
    elif bad == "autocommit":
        raw.autocommit = True
    elif bad == "lost":
        raw.info.transaction_status = TransactionStatus.UNKNOWN
    else:
        reader.connection.driver_connection = None
    with pytest.raises(PermissionError, match="transaction"):
        audit._plan_citation_inspection(reader)
    reader.exec_driver_sql.assert_not_called()
    reader.execute.assert_not_called()


@pytest.mark.parametrize(
    "settings", [None, ("8", "4", "off"), ("4", "8", "off"), ("4", "4", "on")]
)
def test_wrong_snapshot_or_local_settings_stop_before_history(
    settings: tuple[str, ...] | None,
) -> None:
    reader = _owner()
    reader.exec_driver_sql.return_value.one_or_none.return_value = settings
    evidence = Mock(spec=audit.Evidence)
    evidence.transfer.comparison_approval = "b" * 64
    with pytest.raises(PermissionError, match="read-only"):
        audit.inspect_receipt(reader, evidence, actor="c" * 64)
    evidence.fields.assert_not_called()
    reader.execute.assert_not_called()
    reader.commit.assert_not_called()
