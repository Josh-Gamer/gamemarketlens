"""Response accounting survives content failure without becoming a settlement."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import WEB_SEARCH_BYTES
from game_market_intel.sources.official_web_response import (
    WebResponseReceipt,
    observe_web_response,
)
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    OfficialWebSourceError,
    WebObservation,
    WebResponseObservation,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_projection import NOW, search
    from test_official_web_source import Probe
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_projection import NOW, search
    from tests.unit.test_official_web_source import Probe

REQUEST_ID = "8442d8d0-8b74-4fca-a89e-5b1b6dd33295"


def body(**values: object) -> bytes:
    return json.dumps(
        {
            "query": search().query,
            "results": [],
            "request_id": REQUEST_ID,
            "usage": {"credits": 1},
            **values,
        }
    ).encode()


def test_score_precision_does_not_invalidate_identity_or_credits() -> None:
    raw = body(results=[{"score": 0.12345678901234567}])
    receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
    assert receipt.request_id == REQUEST_ID
    assert receipt.usage.reported_credits == 1
    assert project_web_search(raw, search(), NOW).usage == receipt.usage


@pytest.mark.parametrize(
    "raw,diagnostic",
    [
        (b"{", "stage=envelope result=unreadable"),
        (
            b'{"score":9e999999999999999999999}',
            "stage=fields request_id=not_reported usage=not_reported",
        ),
        (b"{}", "stage=fields request_id=not_reported usage=not_reported"),
        (body(request_id=False), "stage=fields request_id=invalid usage=reported"),
        (
            body(usage={"credits": "bad"}),
            "stage=fields request_id=reported usage=invalid",
        ),
    ],
)
def test_receipt_diagnostics_log_only_field_statuses(
    raw: bytes, diagnostic: str, caplog: pytest.LogCaptureFixture
) -> None:
    observe_web_response(raw, WEB_SEARCH_BYTES)
    assert diagnostic in caplog.text
    assert REQUEST_ID not in caplog.text and search().query not in caplog.text


def test_receipt_is_minimal_not_a_charge_or_page_copy() -> None:
    # This payload includes fields the accounting evidence must exclude.
    raw = body(extra="PRIVATE_PAGE_OR_KEY", results=[{"raw_content": "PRIVATE_TEXT"}])
    receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
    assert receipt.request_id == REQUEST_ID
    assert receipt.response_sha256 == hashlib.sha256(raw).hexdigest()
    assert receipt.response_bytes == len(raw)
    assert receipt.usage.reported_credits == 1 and not receipt.usage.cost_settled
    assert "PRIVATE" not in receipt.model_dump_json()
    assert "actual_usd_nano" not in receipt.model_dump()


@pytest.mark.parametrize(
    "value", [None, "", "x" * 129, "bad\nvalue", "<script>", 12, True]
)
def test_invalid_ids_do_not_become_correlation_or_discard_content(
    value: object,
) -> None:
    probe = Probe()
    probe.response = httpx.Response(
        200,
        content=body(request_id=value),
        headers={"content-type": "application/json"},
    )
    result = asyncio.run(probe.source().acquire())
    observation = probe.observations[0]
    assert isinstance(observation, WebResponseObservation)
    assert observation.receipt.request_id_status == "invalid"
    assert observation.receipt.request_id is None
    assert result.usage == observation.receipt.usage and len(probe.calls) == 1


@pytest.mark.parametrize(
    ("usage", "expected"),
    [
        ({"credits": 0}, "reported"),
        ({"credits": 1}, "reported"),
        ({"credits": True}, "invalid"),
        ({"credits": -1}, "invalid"),
        ({"credits": "0"}, "invalid"),
        ({"credits": 1001}, "invalid"),
        ({}, "invalid"),
    ],
)
def test_reported_zero_and_invalid_usage_never_settle(
    usage: object, expected: str
) -> None:
    receipt = observe_web_response(body(usage=usage), WEB_SEARCH_BYTES)
    assert bool(receipt.usage.exceeds_credit_bound) == (usage == {"credits": 1001})
    assert receipt.usage.status == expected and not receipt.usage.cost_settled
    if expected == "invalid":
        assert receipt.usage.reported_credits is None


def test_missing_and_malformed_are_distinct_and_not_zero() -> None:
    missing = observe_web_response(b"{}", WEB_SEARCH_BYTES)
    assert missing.request_id_status == "not_reported"
    assert missing.usage.status == "not_reported"
    for raw in (b"{", b"[]", b'{"request_id":"a","request_id":"b"}'):
        invalid = observe_web_response(raw, WEB_SEARCH_BYTES)
        assert invalid.request_id_status == "invalid"
        assert invalid.usage.status == "invalid"
        assert invalid.usage.reported_credits is None


def test_received_receipt_survives_rejected_content_and_roundtrips_unknown() -> None:
    probe = Probe()
    raw = body(results="invalid-content-shape")
    probe.response = httpx.Response(
        200, content=raw, headers={"content-type": "application/json"}
    )
    with pytest.raises(OfficialWebSourceError, match="web_response_invalid"):
        asyncio.run(probe.source().acquire())
    observation = probe.observations[0]
    assert isinstance(observation, WebResponseObservation)
    journal = (
        reserved()
        .dispatch(NOW)
        .observe(observation, NOW)
        .fail("web_response_invalid", NOW)
    )
    reread = OfficialWebCollectionRecord.model_validate_json(canonical(journal))
    assert canonical(reread) == canonical(journal)
    assert isinstance(reread.observation, WebResponseObservation)
    assert reread.observation.receipt.request_id == REQUEST_ID
    assert reread.snapshot is None and reread.money is None and reread.credits is None
    assert reread.actual_usd_nano is None and reread.held_credits == Decimal(1)
    assert len(probe.calls) == 1


def test_old_observation_bytes_are_not_rewritten_to_new_receipt() -> None:
    old = WebObservation(
        status_code=200, received_bytes=5, body_complete=True, elapsed_ms=1
    )
    journal = (
        reserved().dispatch(NOW).observe(old, NOW).fail("web_response_invalid", NOW)
    )
    before = canonical(journal)
    assert canonical(OfficialWebCollectionRecord.model_validate_json(before)) == before
    assert b'"receipt"' not in before and b"observation-v2" not in before


@pytest.mark.parametrize("field", ["response_sha256", "usage"])
def test_successful_projection_must_match_received_accounting(field: str) -> None:
    raw = body()
    receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
    observation = WebResponseObservation(
        status_code=200,
        received_bytes=len(raw),
        body_complete=True,
        elapsed_ms=1,
        receipt=receipt,
    )
    initial = reserved().dispatch(NOW).observe(observation, NOW)
    snapshot = project_web_search(raw, search(), NOW)
    changed = snapshot.model_dump()
    changed[field] = (
        "f" * 64
        if field == "response_sha256"
        else {
            "status": "reported",
            "reported_credits": Decimal(2),
            "cost_settled": False,
        }
    )
    invalid = type(snapshot).model_validate(changed)
    with pytest.raises(ValueError, match="differs"):
        initial.project(invalid, NOW)
    saved = initial.project(snapshot, NOW)
    assert saved.observation == observation and saved.actual_usd_nano is None


def test_late_observation_keeps_correlation_without_publishing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = Probe()
    probe.response = httpx.Response(
        200, content=body(), headers={"content-type": "application/json"}
    )

    def late(raw: bytes, maximum: int) -> WebResponseReceipt:
        receipt = observe_web_response(raw, maximum)
        probe.tick = 61.0
        return receipt

    monkeypatch.setattr(
        "game_market_intel.sources.official_web_source.observe_web_response", late
    )
    source = probe.source()
    with pytest.raises(OfficialWebExecutionExpired):
        asyncio.run(source.acquire())
    assert not probe.observations
    assert isinstance(source.pending_observation, WebResponseObservation)
    assert source.pending_observation.receipt.request_id == REQUEST_ID
    assert len(probe.calls) == 1


@pytest.mark.parametrize(
    "changes", [{"status_code": 503}, {"body_complete": False}, {"received_bytes": 1}]
)
def test_receipt_cannot_attach_to_a_different_or_partial_response(
    changes: dict[str, object],
) -> None:
    raw = body()
    values = dict(
        status_code=200,
        body_complete=True,
        received_bytes=len(raw),
        elapsed_ms=1,
        receipt=observe_web_response(raw, WEB_SEARCH_BYTES),
    )
    values.update(changes)
    with pytest.raises(ValueError):
        WebResponseObservation.model_validate(values)


def test_late_settlement_is_not_implicitly_created_after_observation() -> None:
    raw = body(usage={"credits": 0})
    observation = WebResponseObservation(
        status_code=200,
        body_complete=True,
        received_bytes=len(raw),
        elapsed_ms=1,
        receipt=observe_web_response(raw, WEB_SEARCH_BYTES),
    )
    journal = (
        reserved()
        .dispatch(NOW)
        .observe(observation, NOW)
        .fail("web_response_invalid", NOW + timedelta(seconds=1))
    )
    assert journal.money is None and journal.credits is None
    assert journal.held_usd_nano == journal.binding.supplier_quote.reserve_usd_nano
    assert journal.held_credits == 1
