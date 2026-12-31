"""SC186. Preserve the three original first tasks and the closed projection."""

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
    standing_tenth_upgrade,
    standing_twelfth,
    standing_twelfth_catalog,
    standing_twelfth_upgrade,
)
from game_market_intel.storage.postgresql.standing_history import MAX_CYCLE, Unsettled
from tools.verification.catalog_measurement import isolated_pins


def test_only_the_followon_gets_a_twelfth_slot() -> None:
    sql = standing_twelfth.storage()
    assert "cycle IN (4,5,6,7,8,9,10,11,12) AND followon IS NOT NULL" in sql
    assert "cycle IN (2,3,4,5,6,7,8,9,10,11,12) AND isfinite(ends)" in sql
    assert sql.replace(",11,12)", ",11)") == standing_eleventh.storage()


def test_twelfth_keeps_all_stops_and_the_three_expired_first_names() -> None:
    enable = standing_followon.enable()
    submit = standing_intake.service()
    for step in (
        standing_final,
        standing_continuation,
        standing_successor,
        standing_resume,
        standing_reentry,
        standing_return,
        standing_tenth,
        standing_eleventh,
    ):
        enable = step.enable(enable)
        submit = step.submit(submit)
    sql = standing_twelfth.enable(enable)
    old, new = "(3,4,5,6,7,8,9,10)", "(3,4,5,6,7,8,9,10,11)"
    assert f"prior.n IN {new} AND f.singleton" in sql
    assert "count(*)=prior.n-1" in sql
    assert "v.cycle BETWEEN 2 AND prior.n" in sql
    assert "AND (v.cycle NOT IN (6,7,9) OR (" in sql
    assert "execution_permit=v.execution_permit AND v.cycle NOT IN (6,7,9)" in sql
    assert "prior.closed AND (CASE WHEN prior.n=11 THEN" in sql
    head, extra = sql.split("CASE WHEN prior.n=11 THEN")
    guard, tail = extra.split("WHEN prior.n=10 THEN")
    assert "prior.reserved<=interval '1100 minutes'" in guard
    assert "a.deadline-a.starts<=interval '100 minutes'" in guard
    assert "prior.reserved+(a.deadline-a.starts)<=interval '1200 minutes'" in guard
    assert "count(*)=3 AND count(DISTINCT t.intent)=1" in guard
    assert "prev.decision=i.decision AND prev.cycle IN (6,7,9)" in guard
    assert head.replace(new, old) + "CASE WHEN prior.n=10 THEN" + tail == enable
    with pytest.raises(ValueError, match="predecessor is ambiguous"):
        standing_twelfth.enable(sql)

    sql = standing_twelfth.submit(submit)
    assert "execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10,11,12)" in sql
    assert "execution_permit=p_scope AND cycle IN (10,11,12)) THEN" in sql
    assert sql.replace(",11,12)", ",11)") == submit
    assert "count(*)=3 AND count(DISTINCT prev.cycle)=3" in sql
    assert "count(DISTINCT t.parent)=3" in sql
    assert "t.intent=p_intent AND t.parent<>p_parent" in sql
    assert "t.supersedes IS NULL AND t.deadline<=a.starts" in sql
    assert "prev.decision=p_decision AND prev.cycle IN (6,7,9)) IS NOT TRUE" in sql
    with pytest.raises(ValueError, match="predecessor is ambiguous"):
        standing_twelfth.submit(sql)


def test_twelfth_preserves_prior_charges_and_cannot_reuse_the_previous_cycle() -> None:
    head = original()
    assert MAX_CYCLE == 2_147_483_647  # Wire range, independent of SC186 above.
    first = read(12, True, *head)
    assert first.reserved == read(11, True, *head).reserved == (22, 5_836_800)
    assert first.next_slot("name", NOW) == 1
    with pytest.raises(Unsettled):
        first.next_slot("profile", NOW)
    second = read(12, True, *head, debit(12, 1, True, "name"))
    assert second.next_slot("profile", NOW) == 2
    with pytest.raises(Unsettled):
        second.next_slot("name", NOW)
    with pytest.raises(ValidationError):
        read(12, True, *head, debit(11, 1, True, "name"))
    with pytest.raises(ValidationError):
        read(12, True, *head, debit(12, 1, True, "profile"))
    with pytest.raises(ValidationError):
        read(12, True, *head, debit(13, 1, True, "name"))
    with pytest.raises(ValidationError):
        read(MAX_CYCLE + 1, True, *head)
    with pytest.raises(ValidationError):
        debit(MAX_CYCLE + 1, 1, True, "name")


def test_only_current_zero_version_guards_move() -> None:
    before, after = standing_eleventh_catalog, standing_twelfth_catalog
    assert after.REVISION == "r6tw0217"
    assert after.CONTRACT == "gml-security-v186-standing-twelfth"
    assert after.COUNTS == before.COUNTS
    ddl = position_zero.disabled_installation()
    environment = ddl.split("CREATE FUNCTION gmi.review_zero_environment(", 1)[1]
    environment = environment.split("REVOKE ALL ON FUNCTION", 1)[0]
    reduce = ddl.split("CREATE FUNCTION gmi.review_zero_reduce(", 1)[1]
    reduce = reduce.split("REVOKE ALL ON FUNCTION", 1)[0]
    for step in (standing_tenth_upgrade, standing_eleventh_upgrade):
        environment = step._environment(environment)
        reduce = step._marker(reduce)
    assert environment.count(before.CONTRACT) == 2
    assert environment.count(before.REVISION) == 1
    assert reduce.count(before.CONTRACT) == 1
    assert standing_twelfth_upgrade._environment(environment) == environment.replace(
        before.CONTRACT, after.CONTRACT
    ).replace(before.REVISION, after.REVISION)
    assert standing_twelfth_upgrade._marker(reduce) == reduce.replace(
        before.CONTRACT, after.CONTRACT
    )
    install_check = position_zero_upgrade.require_installed
    readback = position_zero_upgrade.verify_readback
    assert standing_twelfth_upgrade.require_installed is install_check
    assert standing_twelfth_upgrade.verify_readback is readback
    missing = environment.replace(before.REVISION, "")
    for broken in (environment + before.REVISION, missing):
        with pytest.raises(ValueError, match="predecessor is ambiguous"):
            standing_twelfth_upgrade._environment(broken)


def test_profiles_keep_disjoint_measurements(monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = standing_twelfth_catalog
    assert catalog.measurements(_connection(_TASK)) == catalog.DISABLED
    assert isolated_pins(catalog) == catalog.DISABLED
    hosted = catalog.measurements(_connection("hosted"))
    assert hosted != catalog.DISABLED
    assert hosted == (catalog.FULL_SHA256, catalog.COMPACT_SHA256, catalog.FULL_BYTES)
    connection = Mock(spec=Connection)
    monkeypatch.setattr(catalog, "DISABLED", standing_eleventh_catalog.DISABLED)
    with pytest.raises(ValueError, match="Missing reviewed SC186 measurements"):
        catalog.verify_upgrade(connection)
    assert not connection.mock_calls
