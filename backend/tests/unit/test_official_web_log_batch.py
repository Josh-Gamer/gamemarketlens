"""One bounded Logs read for two original calls; no live provider or fee writes."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebLogUnavailable,
    official_web_log_batch_parameters,
)
from game_market_intel.services.official_web_log_read import OfficialWebLogRead
from game_market_intel.sources.official_web_request import WEB_EXTRACT_BYTES
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_projection import NOW, discovery
    from test_official_web_reconciliation import journal, log_row, logs
    from test_official_web_response import body
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_projection import NOW, discovery
    from tests.unit.test_official_web_reconciliation import journal, log_row, logs
    from tests.unit.test_official_web_response import body


def pair() -> tuple[OfficialWebCollectionRecord, ...]:
    saved = reserved(discovery().extraction((0,)))
    data = saved.model_dump()
    data["binding"]["operation_id"] = UUID(int=20)
    saved = OfficialWebCollectionRecord.model_validate(data)
    raw = body(request_id="extract-request")
    observation = WebResponseObservation(
        status_code=200,
        received_bytes=len(raw),
        body_complete=True,
        elapsed_ms=1,
        receipt=observe_web_response(raw, WEB_EXTRACT_BYTES),
    )
    saved = (
        saved.dispatch(NOW)
        .observe(observation, NOW + timedelta(seconds=1))
        .fail("web_response_invalid", NOW + timedelta(seconds=2))
    )
    return journal(), saved


def batch_reader(
    rows: tuple[OfficialWebCollectionRecord, ...],
    response: bytes,
    sent: list[httpx.Request],
) -> OfficialWebLogRead:
    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(
            200, content=response, headers={"content-type": "application/json"}
        )

    return OfficialWebLogRead(
        rows,
        authenticated_account_sha256="4" * 64,
        api_key=lambda: SecretStr("synthetic-key"),
        check=lambda: None,
        deadline=10,
        clock=lambda: 0,
        utc_clock=lambda: NOW + timedelta(minutes=15),
        transport=httpx.MockTransport(handle),
    )


def test_two_independent_receipts_share_one_lookup_after_source_clocks_end() -> None:
    rows = pair()
    original = tuple(canonical(row) for row in rows)
    sent: list[httpx.Request] = []
    reader = batch_reader(
        rows,
        logs([log_row(), log_row(request_id="extract-request", endpoint="extract")]),
        sent,
    )
    receipts = asyncio.run(reader.read_many())
    assert len(sent) == 1
    assert json.loads(sent[0].content) == {
        "limit": 100,
        "start_date": NOW.date().isoformat(),
        "end_date": (NOW + timedelta(days=1)).date().isoformat(),
        "endpoints": ["extract", "search"],
        "filter_by_api_key": True,
    }
    assert all(receipt is not None for receipt in receipts)
    assert tuple(
        receipt.receipt.binding_sha256 for receipt in receipts if receipt
    ) == tuple(row.binding.sha256 for row in rows)
    assert len({receipt.log_response_sha256 for receipt in receipts if receipt}) == 1
    assert tuple(canonical(row) for row in rows) == original
    assert all(row.money is None and row.held_usd_nano == 100 for row in rows)
    with pytest.raises(WebLogUnavailable):
        asyncio.run(reader.read_many())
    assert len(sent) == 1


@pytest.mark.parametrize(
    "kind", ["absent", "duplicate", "wrong_endpoint", "bad_amount"]
)
def test_one_unavailable_receipt_does_not_invalidate_the_other_or_release_fees(
    kind: str,
) -> None:
    rows = pair()
    selected: list[object] = [log_row()]
    extra = log_row(request_id="extract-request", endpoint="extract")
    if kind == "duplicate":
        selected.extend([extra, extra])
    elif kind == "wrong_endpoint":
        selected.append({**extra, "endpoint": "search"})
    elif kind == "bad_amount":
        selected.append({**extra, "credits": "1"})
    sent: list[httpx.Request] = []
    receipts = asyncio.run(batch_reader(rows, logs(selected), sent).read_many())
    assert receipts[0] is not None and receipts[1] is None
    assert len(sent) == 1
    assert all(row.money is None and row.credits is None for row in rows)
    assert sum(row.held_usd_nano for row in rows) == 200


@pytest.mark.parametrize(
    "response",
    [
        logs([log_row(), log_row()]),
        logs([log_row(credits="invalid")]),
        logs([], count=1),
        logs([{"endpoint": "extract"}]),
    ],
    ids=("duplicate", "invalid-credit", "invalid-count", "unidentified-row"),
)
def test_unverifiable_response_cannot_report_every_receipt_absent(
    response: bytes,
) -> None:
    rows = pair()
    sent: list[httpx.Request] = []
    with pytest.raises(WebLogUnavailable):
        asyncio.run(batch_reader(rows, response, sent).read_many())
    assert len(sent) == 1 and all(row.credits is None for row in rows)


@pytest.mark.parametrize(
    "field",
    [
        "owner_user_id",
        "attempt_id",
        "request_sha256",
        "parent_execution_sha256",
        "policy_sha256",
        "session_id",
        "worker_id",
        "fence",
        "operation_id",
    ],
)
def test_mixed_origin_or_duplicate_operation_is_refused_before_io(field: str) -> None:
    rows = pair()
    data = rows[1].model_dump()
    current = data["binding"][field]
    data["binding"][field] = (
        rows[0].binding.operation_id
        if field == "operation_id"
        else UUID(int=99)
        if isinstance(current, UUID)
        else 99
        if isinstance(current, int)
        else "f" * 64
    )
    changed = OfficialWebCollectionRecord.model_validate(data)
    sent: list[httpx.Request] = []
    with pytest.raises(WebLogUnavailable):
        batch_reader((rows[0], changed), logs(), sent)
    assert not sent


def test_empty_oversized_duplicate_and_different_supplier_are_refused() -> None:
    rows = pair()
    for invalid in ((), rows + rows, (rows[0], rows[0])):
        with pytest.raises(WebLogUnavailable):
            official_web_log_batch_parameters(invalid)
    data = rows[1].model_dump()
    data["binding"]["supplier_quote"]["account_sha256"] = "e" * 64
    changed = OfficialWebCollectionRecord.model_validate(data)
    with pytest.raises(WebLogUnavailable):
        official_web_log_batch_parameters((rows[0], changed))


def test_single_result_api_cannot_silently_drop_second_operation() -> None:
    sent: list[httpx.Request] = []
    reader = batch_reader(pair(), logs(), sent)
    with pytest.raises(WebLogUnavailable):
        asyncio.run(reader.read())
    assert not sent
