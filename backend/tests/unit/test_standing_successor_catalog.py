"""SC179. Check the SQL delta against the reviewed SC178 predecessor."""

from collections.abc import Callable
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    standing_continuation,
    standing_final,
    standing_followon,
    standing_intake,
)
from game_market_intel.storage.postgresql import standing_continuation_catalog as prior
from game_market_intel.storage.postgresql import standing_successor as paired
from game_market_intel.storage.postgresql import standing_successor_catalog as catalog
from game_market_intel.storage.postgresql import standing_successor_upgrade as upgrade


def test_only_the_existing_followon_can_reach_six_and_never_seven() -> None:
    ddl = paired.storage()
    assert "cycle BETWEEN 1 AND 3 OR (cycle IN (4,5,6) AND followon IS NOT NULL)" in ddl
    assert "followon IS NOT NULL AND cycle IN (2,3,4,5,6)" in ddl
    assert (
        ddl.replace("(4,5,6)", "(4,5)").replace("(2,3,4,5,6)", "(2,3,4,5)")
        == standing_continuation.storage()
    )
    assert catalog.REVISION == "r6sz0210"
    assert catalog.CONTRACT == "gml-security-v179-standing-successor"
    assert catalog.COUNTS == prior.COUNTS
    assert catalog.LIMITS == prior.LIMITS
    assert upgrade._marker(prior.CONTRACT) == catalog.CONTRACT


def test_only_one_more_round_after_four_ordered_stops_and_no_intervening_use() -> None:
    old = standing_continuation.enable(
        standing_final.enable(standing_followon.enable())
    )
    new = paired.enable(old)
    assert new.count("prior.n IN (3,4,5) AND f.singleton") == 1
    assert new.replace("prior.n IN (3,4,5)", "prior.n IN (3,4)") == old
    assert "f.first_cycle=2 AND r.profiles=2" in new
    assert "a.purpose='product:name,profile'" in new
    assert "a.period_seconds=600 AND a.turns=4" in new
    assert "prior.n=prior.last_cycle" in new
    assert "prior.closed AND prior.reserved+" in new
    assert "interval '10 hours'" in new and "interval '3 hours'" in new
    assert "count(*)=prior.n-1" in new
    assert "v.cycle BETWEEN 2 AND prior.n" in new
    assert "v.followon=f.evidence AND v.ends=f.until_at" in new
    assert "v.cycle=prior.n OR z.recorded<=" in new
    assert "u.decision=i.decision AND u.cycle=v.cycle+1" in new
    assert "k.supplement=r.proof AND k.approval<>p_approval" in new
    assert "JOIN gmi.provider_scope_stops z" in new
    assert "z.xmin<>pg_current_xact_id()::xid" in new
    for table in (
        "tasks",
        "observations",
        "draws",
        "presentations",
        "deliveries",
        "confirmations",
    ):
        assert f"FROM gmi.provider_{table}" in new
    assert "JOIN gmi.provider_presentations USING(challenge)" in new
    assert new.count("WHERE execution_permit=v.execution_permit") == 6


def test_earlier_paired_rounds_and_the_successor_share_the_actual_slot_guard() -> None:
    old = standing_continuation.submit(standing_final.submit(standing_intake.service()))
    new = paired.submit(old)
    assert "execution_permit=p_scope AND cycle IN (4,5,6)" in new
    assert "p_lane=(ARRAY['name','profile','name','profile'])[next_slot]" in new
    assert new.replace("cycle IN (4,5,6)", "cycle IN (4,5)") == old


@pytest.mark.parametrize(
    ("rewrite", "fragment"),
    [
        (paired.enable, "prior.n IN (3,4) AND f.singleton"),
        (paired.submit, "WHERE execution_permit=p_scope AND cycle IN (4,5))"),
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
    with pytest.raises(ValueError, match="Missing reviewed SC179 measurements"):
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
    with pytest.raises(ValueError, match="Standing successor catalog differs"):
        catalog.verify_upgrade(c)
    counts["constraints"] -= 1
    stamp.return_value = "c" * 64
    with pytest.raises(ValueError, match="Standing successor catalog differs"):
        catalog.verify_upgrade(c)
    full.assert_not_called()
    stamp.return_value = "a" * 64
    full.return_value = prior.FULL_SHA256
    with pytest.raises(ValueError, match="Standing successor definitions differ"):
        catalog.verify_upgrade(c)
