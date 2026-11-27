"""Keep the phase check in each evidence reader before reserving event fees."""

import pytest

from game_market_intel.storage.postgresql import (
    event_model_fees,
    event_model_records,
    event_reservation_upgrade,
    news_model_records,
    site_claim_upgrade,
)


def test_reservation_removes_only_the_phase_check_repeated_by_the_readers() -> None:
    predecessor = site_claim_upgrade.bind_reservation(event_model_fees.RESERVE)
    result = event_reservation_upgrade.reservation_definition(predecessor)
    lines = predecessor.splitlines(keepends=True)
    redundant = (
        "       OR gmi.require_product_job_model_phase(p_owner,linked.attempt_id,"
        "'news') IS DISTINCT FROM true\n"
    )
    assert lines.count(redundant) == 1
    lines.remove(redundant)
    assert result == "".join(lines)
    ownership = result.index("OR linked.attempt_id IS NULL")
    mixed = result.index("input:=convert_from(gmi.read_event_model_input_internal")
    legacy = result.index("records:=gmi.require_news_model_input(")
    fees = result.index("SELECT * INTO control FROM gmi.research_cost_control")
    assert ownership < mixed < legacy < fees
    guard = "gmi.require_product_job_model_phase(p_owner,p_attempt,'news')"
    assert event_model_records.READ.index(guard) < event_model_records.READ.index(
        "steam:=convert_from("
    )
    assert news_model_records.REQUIRE.index(guard) < news_model_records.REQUIRE.index(
        "SELECT * INTO journal"
    )
    assert event_model_fees.FRESH.index("RETURN gmi.news_binding_canonical(") < (
        event_model_fees.FRESH.index(guard)
    )
    assert "gmi.read_event_model_input_internal(p_owner,p_attempt,p_seconds)" in (
        event_model_fees.FRESH
    )
    with pytest.raises(ValueError, match="ambiguous"):
        event_reservation_upgrade.reservation_definition(result)
