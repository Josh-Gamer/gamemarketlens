"""Candidate SQL contract only. Database behavior requires the isolated upgrade."""

import re
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.services.experiment_review import protocol
from game_market_intel.storage.postgresql.evaluation_panel_isolation import (
    ISOLATED,
    STORAGE,
    isolate,
)

_SEAL = "a5" * 32
_PIN = "bd" * 32


def _migration() -> str:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    isolate(c, _SEAL, _PIN)
    c.execute.assert_called_once()
    assert c.execute.call_args.args[1] == {"seal": _SEAL, "decision": _PIN}
    c.exec_driver_sql.assert_called_once()
    sql = c.exec_driver_sql.call_args.args[0]
    assert isinstance(sql, str) and _SEAL not in sql and _PIN not in sql
    return sql


def test_reject_missing_binding_or_transaction_before_sql() -> None:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    for bad in ("", "0" * 64, _PIN.upper(), _PIN[:-1], _PIN + "\n", _PIN[:-1] + "'"):
        with pytest.raises(ValueError):
            isolate(c, bad, _PIN)
        with pytest.raises(ValueError):
            isolate(c, _SEAL, bad)
    with pytest.raises(ValueError):
        isolate(c, _SEAL, _SEAL)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError):
        isolate(c, _SEAL, _PIN)
    c.execute.assert_not_called()
    c.exec_driver_sql.assert_not_called()


def test_unknown_migration_outcome_never_retried_or_committed_here() -> None:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    c.exec_driver_sql.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        isolate(c, _SEAL, _PIN)
    c.exec_driver_sql.assert_called_once()
    c.commit.assert_not_called()
    c.rollback.assert_not_called()


def test_only_execution_counts_and_singleton_audit_can_change() -> None:
    sql = _migration()
    assert "INTO STRICT v_operation" in sql
    assert "FOR UPDATE OF p,r,t,c,l" in sql
    assert "before_post IS DISTINCT FROM evidence.balances" in sql
    assert "evidence.prior IS DISTINCT FROM" in sql
    assert sql.count(f"active_count=1 AND held_units={charges()[23]}") == 2
    assert re.findall(r"UPDATE gmi\.(\w+) SET (.+)", sql) == [
        ("research_cost_control", "active_count=0"),
        ("research_cost_owners", "active_count=0"),
    ]
    assert re.findall(r"INSERT INTO gmi\.(\w+)", sql) == ["evaluation_panel_isolations"]
    assert "DELETE FROM" not in sql and "evaluation_money(" not in sql
    assert "jsonb_set(jsonb_set(before_balances,'{0,3}','0'),'{1,3}','0')" in STORAGE
    assert "evaluation_panel_isolated(v_owner,evidence.study,evidence.ticket)" in sql
    assert "PRIMARY KEY DEFAULT 1 CHECK(singleton=1)" in STORAGE
    assert "FORCE ROW LEVEL SECURITY" in STORAGE
    assert "GRANT INSERT" not in STORAGE and "SECURITY DEFINER" not in STORAGE
    assert f"REVOKE ALL ON FUNCTION gmi.{ISOLATED} FROM PUBLIC" in STORAGE
    grant = f"GRANT EXECUTE ON FUNCTION gmi.{ISOLATED} TO gmi_auth_function_owner"
    assert grant in STORAGE
    write = sql.index("INSERT INTO")
    assert sql.index("GRANT INSERT") < write < sql.index("REVOKE INSERT")
    assert "DROP POLICY evaluation_panel_write" in sql


def test_predecessor_confirmation_and_late_evidence_checked_on_every_read() -> None:
    for sql in (_migration(), STORAGE):
        assert protocol() in sql and protocol(linked=True) not in sql
        assert "stop.decided=p.withdrawn" in sql and "q.state='cancelled'" in sql
        assert "t.lane=0" in sql and "v.position=1 AND v.slot=24" in sql
        assert "v.sample=r.samples[1]" in sql and "extra.ticket=t.ticket" in sql
        assert "c.checked IS NOT NULL" in sql
        assert "c.transition_xid<>h.transition_xid" in sql
        assert "l.until_at<=clock_timestamp()" in sql and "l.fence=c.generation" in sql
        assert "sent.head=gmi.evaluation_tip(t.ticket)" in sql
        assert "c.received IS NULL AND c.status IS NULL" in sql
        assert "c.fingerprint IS NULL" in sql
        assert "h.response_id IS NULL" in sql and "extra.ordinal<>0" in sql
        assert "NOT EXISTS (SELECT FROM gmi.evaluation_results x" in sql
        assert "extra.reason<>'reserve'" in sql and "d.spent_change=0" in sql
        assert "ARRAY['confirm','dispatch','reserve']" in sql
        assert "risk.balances=d.balances" in sql


def test_only_matching_r2_can_account_for_one_additional_hold() -> None:
    assert "p.owner_id=who AND p.study=old_study AND t.ticket=old_task" in STORAGE
    assert "g.old_study=i.study AND g.old_task=i.ticket" in STORAGE
    assert "g.study<>i.study AND g.ticket<>i.ticket" in STORAGE
    assert "f.operation<>i.operation" in STORAGE
    assert "x.n=0 OR (x.n=1 AND x.valid)" in STORAGE
    assert "nd.reason='reserve' AND nd.account_day=f.account_day" in STORAGE
    assert "count(*) FILTER (WHERE f.account_day=i.account_day) AS same_day" in STORAGE
    assert "gmi.evaluation_balances(who,f.account_day)" in STORAGE
    amount = charges()[23]
    for account in (0, 1):
        assert f"(live.b->{account}->>0)::bigint={amount}*(1+x.n)" in STORAGE
        assert f"(live.b->{account}->>3)::bigint=x.n" in STORAGE
    assert f"(live.b->2->>0)::bigint={amount}*(1+x.same_day)" in STORAGE
