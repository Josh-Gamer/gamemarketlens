"""Correlate refused search content using only its original top-level receipt."""

import asyncio
import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebLogUnavailable,
)
from game_market_intel.sources.official_web_request import WEB_SEARCH_BYTES
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import (
    OfficialWebSourceError,
    WebResponseObservation,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import log_row, logs, verify
    from test_official_web_response import REQUEST_ID, body
    from test_official_web_source import Probe
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import log_row, logs, verify
    from tests.unit.test_official_web_response import REQUEST_ID, body
    from tests.unit.test_official_web_source import Probe


@pytest.mark.parametrize("usage", [{"credits": 1}, {"credits": "unknown"}])
def test_original_id_survives_refused_rows_and_matches_only_its_log(
    usage: dict[str, object],
) -> None:
    raw = body(results=[{}] * 33, usage=usage)
    probe = Probe()
    probe.response = httpx.Response(
        200, content=raw, headers={"content-type": "application/json"}
    )
    with pytest.raises(OfficialWebSourceError, match="web_response_invalid"):
        asyncio.run(probe.source().acquire())
    observation = probe.observations[0]
    assert len(probe.calls) == 1 and isinstance(observation, WebResponseObservation)
    dispatched = reserved().dispatch(NOW)
    saved = dispatched.observe(observation, NOW).fail("web_response_invalid", NOW)
    saved = OfficialWebCollectionRecord.model_validate_json(saved.model_dump_json())
    assert observation.receipt.request_id == REQUEST_ID
    assert observation.receipt.response_sha256 == hashlib.sha256(raw).hexdigest()
    assert observation.receipt.usage.status == (
        "reported" if usage["credits"] == 1 else "invalid"
    )
    near = log_row(request_id="similar-search", credits=2)
    with pytest.raises(WebLogUnavailable):
        verify(saved, logs([near], request_id=REQUEST_ID))
    with pytest.raises(WebLogUnavailable):
        verify(saved, logs([near]))
    orders: tuple[list[object], ...] = ([near, log_row()], [log_row(), near])
    for rows in orders:
        verified = verify(saved, logs(rows))
        assert verified.receipt.binding_sha256 == dispatched.binding.sha256
        assert verified.receipt.supplier_request_id == REQUEST_ID
        posted = saved.verify_credits(verified.evidence, verified.evidence.verified_at)
        replay = verify(posted, logs(rows), at=NOW + timedelta(minutes=1))
        assert (
            posted.verify_credits(replay.evidence, replay.evidence.verified_at)
            is posted
        )
        assert posted.snapshot is None and posted.actual_usd_nano is None


@pytest.mark.parametrize("credits", [1001, 10**80])
def test_rejected_search_preserves_observed_credit_overrun(credits: int) -> None:
    raw = body(results=[{}] * 33, usage={"credits": credits})
    receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
    assert receipt.request_id == REQUEST_ID
    assert receipt.usage.status == "invalid" and receipt.usage.exceeds_credit_bound


def test_conflicting_id_still_records_excessive_usage() -> None:
    raw = b'{"request_id":"x","request_id":"y","usage":{"credits":1001}}'
    receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
    assert receipt.request_id_status == "invalid" and receipt.request_id is None
    assert receipt.usage.exceeds_credit_bound


@pytest.mark.parametrize(
    "raw",
    [
        b'{"results":[{"request_id":"nested-only"}],"x":1e200}',
        b'{"request_id":"first","request_id":"second","x":1e200}',
        b'{"request_id":"prefix-only","x":',
    ],
)
def test_untrusted_identity_never_becomes_a_receipt(raw: bytes) -> None:
    receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
    assert receipt.request_id is None and receipt.request_id_status != "reported"
