"""SC185. Preserve each historical task, charge and the inactive projection."""

from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from sqlalchemy import Connection
from test_position_zero_catalog import _TASK, _connection
from test_standing_intake import NOW, debit, original, read

from game_market_intel.storage.postgresql import (
    position_zero,
    position_zero_upgrade,
    standing_continuation,
    standing_eleventh,
    standing_eleventh_catalog,
    standing_eleventh_upgrade,
    standing_final,
    standing_followon,
    standing_intake,
    standing_reentry,
    standing_resume,
    standing_return,
    standing_successor,
    standing_tenth,
    standing_tenth_catalog,
    standing_tenth_upgrade,
)
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.verification.catalog_measurement import isolated_pins


def test_only_the_followon_gets_a_eleventh_slot() -> None:
    sql = standing_eleventh.storage()
    assert "cycle IN (4,5,6,7,8,9,10,11) AND followon IS NOT NULL" in sql
    assert "cycle IN (2,3,4,5,6,7,8,9,10,11) AND isfinite(ends)" in sql
    assert sql.replace(",10,11)", ",10)") == standing_tenth.storage()


def test_eleventh_keeps_all_empty_checks_and_expired_first_tasks() -> None:
    base = standing_followon.enable()
    for step in (
        standing_final,
        standing_continuation,
        standing_successor,
        standing_resume,
        standing_reentry,
        standing_return,
        standing_tenth,
    ):
        base = step.enable(base)
    sql = standing_eleventh.enable(base)
    assert "prior.n IN (3,4,5,6,7,8,9,10) AND f.singleton" in sql
    assert "count(*)=prior.n-1" in sql
    assert "v.cycle BETWEEN 2 AND prior.n" in sql
    assert "v.cycle=prior.n OR z.recorded<=" in sql
    assert "AND (v.cycle NOT IN (6,7,9) OR (" in sql
    assert "count(*)=1 AND bool_and(" in sql
    assert "t.ordinal=1 AND t.lane='name' AND t.supersedes IS NULL" in sql
    assert "t.submitted BETWEEN k.recorded AND z.recorded" in sql
    assert "t.deadline<=least(s.deadline,a.starts)" in sql
    assert "execution_permit=v.execution_permit AND v.cycle NOT IN (6,7,9)" in sql
    tail = "UNION ALL SELECT FROM gmi.provider_observations"
    end = "AND prior.n=prior.last_cycle"
    assert sql.split(tail, 1)[1].split(end)[0] == base.split(tail, 1)[1].split(end)[0]
    assert "prior.closed AND (CASE WHEN prior.n=10 THEN" in sql
    assert "prior.reserved<=interval '1000 minutes'" in sql
    assert sql.count("a.deadline-a.starts<=interval '100 minutes'") == 5
    assert "prior.reserved+(a.deadline-a.starts)<=interval '1100 minutes'" in sql
    assert "a.deadline<=a.starts+interval '3 hours'" in sql
    assert "count(*)=3 AND count(DISTINCT t.intent)=1" in sql
    assert "prev.decision=i.decision AND prev.cycle IN (6,7,9)" in sql
    assert sql.split("WHEN prior.n=9 THEN")[1] == base.split("WHEN prior.n=9 THEN")[1]
    with pytest.raises(ValueError, match="predecessor is ambiguous"):
        standing_eleventh.enable(sql)


def test_first_name_matches_three_distinct_parents() -> None:
    base = standing_intake.service()
    for step in (
        standing_final,
        standing_continuation,
        standing_successor,
        standing_resume,
        standing_reentry,
        standing_return,
        standing_tenth,
    ):
        base = step.submit(base)
    sql = standing_eleventh.submit(base)
    assert "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10,11)" in sql
    assert "WHERE execution_permit=p_scope AND cycle IN (8,9)" in sql
    assert sql.index("Invalid task session") < sql.index("cycle IN (10,11)) THEN")
    guard = sql.split("cycle IN (10,11)) THEN", 1)[1].split("IF (p_deadline<=", 1)[0]
    assert "Task deadline unavailable" in guard
    assert "IF next_slot=1" in guard
    assert "count(*)=3 AND count(DISTINCT prev.cycle)=3" in guard
    assert "count(DISTINCT t.parent)=3" in guard
    assert "t.intent=p_intent AND t.parent<>p_parent" in guard
    assert "t.supersedes IS NULL AND t.deadline<=a.starts" in guard
    assert "prev.decision=p_decision AND prev.cycle IN (6,7,9)) IS NOT TRUE" in guard
    assert "Task history intent differs" in guard
    tail = "OR p_lane=(ARRAY['name','profile','name','profile'])[next_slot]"
    assert sql.split(tail, 1)[1] == base.split(tail, 1)[1]
    with pytest.raises(ValueError, match="predecessor is ambiguous"):
        standing_eleventh.submit(sql)


def test_readback_preserves_charges_and_fences_the_eleventh_history() -> None:
    head = original()
    first = read(11, True, *head)
    assert first.reserved == read(10, True, *head).reserved == (22, 5_836_800)
    assert first.next_slot("name", NOW) == 1
    with pytest.raises(Unsettled):
        first.next_slot("profile", NOW)
    delivered = debit(11, 1, True, "name")
    second = read(11, True, *head, delivered)
    assert second.next_slot("profile", NOW) == 2
    with pytest.raises(Unsettled):
        second.next_slot("name", NOW)
    with pytest.raises(ValidationError):
        read(11, True, *head, debit(10, 1, True, "name"))
    with pytest.raises(ValidationError):
        read(11, True, *head, debit(11, 1, True, "profile"))
    with pytest.raises(ValidationError):
        read(11, True, *head, debit(12, 1, True, "name"))


def test_only_current_zero_version_guards_move() -> None:
    before, after = standing_tenth_catalog, standing_eleventh_catalog
    assert after.REVISION == "r6el0216"
    assert after.CONTRACT == "gml-security-v185-standing-eleventh"
    assert after.COUNTS == before.COUNTS
    ddl = position_zero.disabled_installation()
    environment = ddl.split("CREATE FUNCTION gmi.review_zero_environment(", 1)[1]
    environment = environment.split("REVOKE ALL ON FUNCTION", 1)[0]
    reduce = ddl.split("CREATE FUNCTION gmi.review_zero_reduce(", 1)[1]
    reduce = reduce.split("REVOKE ALL ON FUNCTION", 1)[0]
    environment = standing_tenth_upgrade._environment(environment)
    reduce = standing_tenth_upgrade._marker(reduce)
    assert environment.count(before.CONTRACT) == 2
    assert environment.count(before.REVISION) == 1
    assert reduce.count(before.CONTRACT) == 1
    assert standing_eleventh_upgrade._environment(environment) == environment.replace(
        before.CONTRACT, after.CONTRACT
    ).replace(before.REVISION, after.REVISION)
    assert standing_eleventh_upgrade._marker(reduce) == reduce.replace(
        before.CONTRACT, after.CONTRACT
    )
    install_check = position_zero_upgrade.require_installed
    readback = position_zero_upgrade.verify_readback
    assert standing_eleventh_upgrade.require_installed is install_check
    assert standing_eleventh_upgrade.verify_readback is readback
    missing = environment.replace(before.REVISION, "")
    for broken in (environment + before.REVISION, missing):
        with pytest.raises(ValueError, match="predecessor is ambiguous"):
            standing_eleventh_upgrade._environment(broken)


def test_profiles_keep_disjoint_measurements(monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = standing_eleventh_catalog
    assert catalog.measurements(_connection(_TASK)) == catalog.DISABLED
    assert isolated_pins(catalog) == catalog.DISABLED
    hosted = catalog.measurements(_connection("hosted"))
    assert hosted != catalog.DISABLED
    assert hosted == (catalog.FULL_SHA256, catalog.COMPACT_SHA256, catalog.FULL_BYTES)
    connection = Mock(spec=Connection)
    monkeypatch.setattr(catalog, "DISABLED", standing_tenth_catalog.DISABLED)
    with pytest.raises(ValueError, match="Missing reviewed SC185 measurements"):
        catalog.verify_upgrade(connection)
    assert not connection.mock_calls
