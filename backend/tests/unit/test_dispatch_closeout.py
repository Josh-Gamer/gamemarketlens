"""SC155 migration construction only. Actual ledger predicates require task PG."""

from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    comparison_budget_sql,
    evaluation_ledger,
    evaluation_sequence,
)
from game_market_intel.storage.postgresql.dispatch_closeout import close_unconfirmed
from game_market_intel.storage.postgresql.quality_study_schema import CONSUME_HOLD

_SEAL = "a5" * 32


def _predecessor() -> str:
    ledger = evaluation_ledger.transactions().split(" AS $ledger$")[1]
    ledger = ledger.split("$ledger$")[0]
    return comparison_budget_sql.money(evaluation_sequence.money(ledger))


def test_absent_or_malformed_closeout_cannot_touch_the_database() -> None:
    c = Mock(spec=Connection)
    close_unconfirmed(c, None)
    for value in ("", _SEAL.upper(), _SEAL[:-1], _SEAL + "\n", _SEAL[:-1] + "'"):
        with pytest.raises(ValueError, match="seal"):
            close_unconfirmed(c, value)
    assert not c.mock_calls


def test_closeout_rejects_drift_before_posting() -> None:
    c = Mock(spec=Connection)
    sql = _predecessor()
    for altered in (
        sql + sql,
        sql.replace("active_count=active_count-1", "active_count=0"),
        sql.replace("Budget readback differs", "changed readback"),
        sql.replace("INSERT INTO gmi.evaluation_postings", "changed write"),
    ):
        c.scalar.return_value = altered
        with pytest.raises(ValueError, match="accounting definition"):
            close_unconfirmed(c, _SEAL)
    c.execute.assert_not_called()
    c.exec_driver_sql.assert_not_called()


def test_closeout_preserves_the_hold_without_retry_or_grant() -> None:
    c = Mock(spec=Connection)
    c.scalar.return_value = _predecessor()
    c.exec_driver_sql.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        close_unconfirmed(c, _SEAL)
    c.execute.assert_called_once()
    assert c.execute.call_args.args[1] == {"seal": _SEAL}
    c.exec_driver_sql.assert_called_once()
    sql = c.exec_driver_sql.call_args.args[0]
    assert _SEAL not in sql
    # evaluation_drafts.predecessor is a ticket UUID, never the plan seal.
    assert "v_predecessor_seal text:=current_setting('gmi.closeout_seal')" in sql
    assert sql.count("seal=v_predecessor_seal") == 2
    assert "seal=predecessor" not in sql
    assert f"due constant bigint:={charges()[2]};" in sql
    assert sql.count(CONSUME_HOLD) == 1 and sql.count("UPDATE gmi.") == 3
    assert sql.count("INSERT INTO gmi.") == 2
    assert "INSERT INTO gmi.evaluation_results" in sql
    assert "INSERT INTO gmi.evaluation_postings" in sql
    assert all(word not in sql for word in ("DELETE ", "GRANT ", "CREATE ", "ALTER "))
