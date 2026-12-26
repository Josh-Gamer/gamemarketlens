"""SC162 guard construction and failure handling. SQL needs a real rehearsal."""

from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import independent_panel_idle as panel
from game_market_intel.storage.postgresql import intake_upgrade
from game_market_intel.storage.postgresql.lookup_history import idle_guard
from game_market_intel.storage.postgresql.lookup_upgrade import STUDY_GUARD


def _connection(count: int) -> Mock:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.one.return_value = (False,) * count
    return c


def test_inherits_predecessor_locks_quiescence_and_provider_checks() -> None:
    old, new = _connection(5), _connection(6)
    intake_upgrade.require_idle(old, closed_lookup=True)
    panel.require_idle(new)
    locks, drain, read = new.exec_driver_sql.call_args_list
    original, existing = old.exec_driver_sql.call_args_list
    assert locks.args[0] + ";\n" + drain.args[0] == original.args[0]
    assert all(
        call.kwargs == {"execution_options": {"no_parameters": True}}
        for call in (locks, drain, read)
    )
    assert read.args[0] == existing.args[0].replace(
        f"({idle_guard(STUDY_GUARD)})",
        f"({panel._NOT_CURRENT}), ({panel.STUDY_GUARD})",
    )
    assert "i.xmin=pg_current_xact_id_if_assigned()::xid" in panel._NOT_CURRENT
    assert "transaction_isolation" in panel._NOT_CURRENT
    new.commit.assert_not_called()
    new.rollback.assert_not_called()


def test_single_isolated_unsettled_operation_and_original_source_guard() -> None:
    old = idle_guard(STUDY_GUARD)
    prefix, rest = old.split("OR EXISTS(SELECT FROM gmi.evaluation_holds h")
    assert "q.slot=47" in prefix and "WHERE x.operation IS NULL" in rest
    assert panel.STUDY_GUARD.startswith(prefix)
    tail = panel.STUDY_GUARD.removeprefix(prefix)
    assert "evaluation_rosters WHERE stopped IS NULL" in tail
    assert "count(*)<>1 OR count(*) FILTER" in tail
    join = "LEFT JOIN gmi.evaluation_panel_isolations i ON i.operation=h.operation"
    assert join in tail
    assert "gmi.evaluation_panel_isolated(i.owner_id,i.study,i.ticket) IS TRUE" in tail
    assert ")<>1" in tail and tail.rstrip().endswith("WHERE x.operation IS NULL)")
    assert "evaluation_panel_isolated" not in old


@pytest.mark.parametrize("value", [True, None, 0])
@pytest.mark.parametrize("index", range(6))
def test_any_non_false_check_blocks_the_upgrade(index: int, value: object) -> None:
    c = _connection(6)
    c.exec_driver_sql.return_value.one.return_value = (
        (False,) * index + (value,) + (False,) * (5 - index)
    )
    with pytest.raises(ValueError, match="Unverified panel"):
        panel.require_idle(c)
    c.commit.assert_not_called()


def test_missing_transaction_incomplete_result_and_failure_cannot_retry() -> None:
    c = _connection(5)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError, match="transaction"):
        panel.require_idle(c)
    c.exec_driver_sql.assert_not_called()
    c.in_transaction.return_value = True
    with pytest.raises(ValueError, match="Unverified panel"):
        panel.require_idle(c)
    c.reset_mock()
    c.exec_driver_sql.return_value.one.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        panel.require_idle(c)
    c.exec_driver_sql.return_value.one.assert_called_once()
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
