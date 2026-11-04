"""Internal origin adaptation retains current guards; native proof is separate."""

import pytest

from game_market_intel.storage.postgresql import event_model_completion as completed
from game_market_intel.storage.postgresql import event_model_records as events
from game_market_intel.storage.postgresql import official_web_wait_custody as custody
from game_market_intel.storage.postgresql import official_web_wait_origin as origin


@pytest.mark.parametrize(
    "previous", (events.READ, completed.INPUT), ids=("dispatch", "publication")
)
def test_exact_successor_changes_only_historical_origin_comparison(
    previous: str,
) -> None:
    value = origin.source_reader(previous)
    for line in previous.splitlines():
        if "RAISE EXCEPTION" in line:
            assert line.strip() in value
    for guard in (
        "gmi.require_product_job_model_phase(p_owner,p_attempt,'news')",
        "gmi.read_completed_event_steam_input_internal(p_owner,p_attempt)"
        if previous == completed.INPUT
        else "gmi.read_event_steam_input_internal(p_owner,p_attempt,p_seconds=0)",
        "gmi.read_official_web_event_input_internal(p_owner,p_attempt)",
        "gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content)",
        "Mixed event requires usable unique substantive evidence.",
    ):
        assert guard in value
    assert "gmi.official_web_wait_source_origin_internal(" in value
    assert "source_origin->'session_id'" in value
    assert "set_config" not in origin.ORIGIN
    assert "credential_digest" not in origin.ORIGIN
    assert "GRANT" not in origin.ORIGIN
    assert "SECURITY INVOKER" in origin.ORIGIN
    with pytest.raises(ValueError):
        origin.source_reader(value)
    with pytest.raises(ValueError):
        origin.source_reader("SELECT false")


def test_origin_can_only_use_ready_original_phase_and_newer_fence() -> None:
    for guard in (
        "gmi.require_product_job_model_phase(p_owner,p_request,'news')",
        "w.close_reason IS DISTINCT FROM 'ready'",
        "j.fence<=w.original_fence",
        "w.scope->>'request_sha256' IS DISTINCT FROM j.request_sha256",
        "gmi.official_web_wait_checkpoint_internal(j)",
        "e.sha256=w.scope->>'plan_sha256'",
        "source_origin.session_id IS DISTINCT FROM anchor.session_id",
        "source_origin.worker_id IS DISTINCT FROM anchor.worker_id",
        "source_origin.fence IS DISTINCT FROM anchor.fence",
    ):
        assert guard in origin.ORIGIN
    assert "gmi.official_web_wait_source_origin_internal(" in custody.INPUT
    assert "jsonb_array_length(records) NOT BETWEEN 0 AND 23" in custody.INPUT
    assert "read_official_web_wait_input_internal" in custody.INPUT
