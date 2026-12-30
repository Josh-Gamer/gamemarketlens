"""SC178 SQL composition and catalog guards. Exercise live SQL in the isolated lab."""

from collections.abc import Callable
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import standing_continuation as paired
from game_market_intel.storage.postgresql import (
    standing_continuation_catalog as catalog,
)
from game_market_intel.storage.postgresql import (
    standing_continuation_upgrade as upgrade,
)
from game_market_intel.storage.postgresql import (
    standing_final,
    standing_followon,
    standing_intake,
)
from game_market_intel.storage.postgresql import standing_final_catalog as prior


def test_no_new_interval_for_unrenewed_entry_or_new_ledger_ddl() -> None:
    ddl = paired.storage()
    assert "cycle BETWEEN 1 AND 3 OR (cycle IN (4,5) AND followon IS NOT NULL)" in ddl
    assert "followon IS NOT NULL AND cycle IN (2,3,4,5)" in ddl
    assert standing_followon._ORIGINAL in ddl
    for verb in ("DELETE ", "INSERT ", "UPDATE ", "TRUNCATE ", "GRANT ", "DROP TABLE"):
        assert verb not in ddl.upper()
    assert catalog.REVISION == "r6nz0209"
    assert catalog.CONTRACT == "gml-security-v178-standing-continuation"
    assert catalog.COUNTS == prior.COUNTS
    assert catalog.LIMITS == prior.LIMITS
    assert upgrade._marker(prior.CONTRACT) == catalog.CONTRACT


def test_exactly_one_new_case_preserves_renewal_fence_and_cumulative_limits() -> None:
    old = standing_final.enable(standing_followon.enable())
    new = paired.enable(old)
    before, after = old.split(standing_final._FINAL.strip())
    assert new.startswith(before) and new.endswith(after)
    assert "prior.n=prior.last_cycle" in after
    assert "prior.closed AND prior.reserved+" in after
    assert "interval '10 hours'" in after and "interval '3 hours'" in after
    extra = new[len(before) : -len(after)]
    assert extra.startswith("(prior.n IN (1,2) OR (")
    assert (
        "prior.n IN (3,4) AND f.singleton AND f.first_cycle=2 AND r.profiles=2" in extra
    )
    assert "a.purpose='product:name,profile'" in extra
    assert "a.period_seconds=600 AND a.turns=4" in extra
    assert "count(*)=prior.n-1" in extra
    assert "v.cycle BETWEEN 2 AND prior.n" in extra
    assert "s.starts<=k.recorded AND k.recorded<=z.recorded" in extra
    assert "v.cycle=prior.n OR z.recorded<=" in extra
    assert "u.decision=i.decision AND u.cycle=v.cycle+1" in extra
    assert "v.decision=i.decision" in extra and "v.followon=f.evidence" in extra
    assert "k.supplement=r.proof AND k.approval<>p_approval" in extra
    assert "JOIN gmi.provider_scope_stops z" in extra
    assert "z.actor=i.actor" in extra
    assert "z.xmin<>pg_current_xact_id()::xid" in extra
    for table in (
        "tasks",
        "observations",
        "draws",
        "presentations",
        "deliveries",
        "confirmations",
    ):
        assert f"FROM gmi.provider_{table}" in extra
    assert "JOIN gmi.provider_presentations USING(challenge)" in extra
    assert extra.count("WHERE execution_permit=v.execution_permit") == 6


def test_slot_guard_uses_actual_next_delivery_in_rounds_four_and_five() -> None:
    old = standing_intake.service()
    new = paired.submit(standing_final.submit(old))
    start = old.index("\n", old.index("IF (p_deadline<=a.deadline"))
    guard = new[start : start + len(new) - len(old)]
    assert "NOT EXISTS (SELECT FROM gmi.provider_intervals" in guard
    assert "execution_permit=p_scope AND cycle IN (4,5)" in guard
    assert "p_lane=(ARRAY['name','profile','name','profile'])[next_slot]" in guard
    assert new.index(guard) > new.index("INTO next_slot FROM gmi.provider_deliveries")
    assert new.index(guard) < new.index("INSERT INTO gmi.provider_tasks")
    assert new.replace(guard, "") == old


@pytest.mark.parametrize(
    ("rewrite", "fragment"),
    [
        (paired.enable, standing_final._FINAL.strip()),
        (paired.submit, "WHERE execution_permit=p_scope AND cycle=4)"),
    ],
)
def test_changed_or_ambiguous_predecessor_stops(
    rewrite: Callable[[str], str], fragment: str
) -> None:
    for source in ("", fragment + fragment):
        with pytest.raises(ValueError, match="predecessor is ambiguous"):
            rewrite(source)


def test_measurement_required_before_reading_catalog(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = Mock(spec=Connection)
    monkeypatch.setattr(catalog, "FULL_BYTES", 0)
    with pytest.raises(ValueError, match="Missing reviewed SC178 measurements"):
        catalog.verify_upgrade(c)
    assert not c.mock_calls


def test_compact_and_full_readback_are_both_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = Mock(spec=Connection)
    counts = dict(catalog.COUNTS)
    monkeypatch.setattr(catalog, "FULL_BYTES", 100)
    monkeypatch.setattr(catalog, "COMPACT_SHA256", "a" * 64)
    monkeypatch.setattr(catalog, "FULL_SHA256", "b" * 64)
    observed = Mock(return_value={"catalog": {"counts": counts}})
    stamp = Mock(return_value="a" * 64)
    full = Mock(return_value="b" * 64)
    monkeypatch.setattr(catalog, "snapshot", observed)
    monkeypatch.setattr(catalog, "catalog_fingerprint", stamp)
    monkeypatch.setattr(catalog, "definition_digest", full)
    catalog.verify_upgrade(c)
    observed.assert_called_once_with(c, compact=True)
    assert full.call_args.kwargs["expected_size"] == 100
    full.reset_mock()
    counts["constraints"] += 1
    with pytest.raises(ValueError, match="Standing continuation catalog differs"):
        catalog.verify_upgrade(c)
    counts["constraints"] -= 1
    stamp.return_value = "c" * 64
    with pytest.raises(ValueError, match="Standing continuation catalog differs"):
        catalog.verify_upgrade(c)
    full.assert_not_called()
    stamp.return_value = "a" * 64
    full.return_value = prior.FULL_SHA256
    with pytest.raises(ValueError, match="Standing continuation definitions differ"):
        catalog.verify_upgrade(c)
