"""Offline production receipt wiring: no collection, secrets or USD inference."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_application_config import (
    BffApplicationConfigurationError,
    load_bff_application_configuration,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.services.official_web_accounting_handoff import (
    OwnedOfficialWebAccounting,
)
from game_market_intel.services.official_web_runtime_receipts import (
    BoundedOfficialWebReceipts,
)
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_event_model_input import acquire, prepared
    from test_official_web_budget_handoff import Probe
    from test_official_web_budget_readiness import BudgetProbe
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import journal, logs
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_event_model_input import acquire, prepared
    from tests.unit.test_official_web_budget_handoff import Probe
    from tests.unit.test_official_web_budget_readiness import BudgetProbe
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import journal, logs


FIELD = "GMI_BFF_TAVILY_LOG_ACCOUNT_SHA256"


@pytest.mark.parametrize("configured", [False, True])
def test_explicit_account_configuration_has_no_ambient_fallback(
    configured: bool,
) -> None:
    inputs = synthetic_configuration()
    if configured:
        inputs[FIELD] = "4" * 64
    value = load_bff_application_configuration(inputs)
    assert value is not None
    assert value.official_web_log_account_sha256 == ("4" * 64 if configured else None)


@pytest.mark.parametrize("value", ["", "4" * 63, "4" * 65, "A" * 64, " " + "4" * 64])
def test_invalid_account_is_rejected_without_echo(value: str) -> None:
    inputs = synthetic_configuration() | {FIELD: value}
    with pytest.raises(BffApplicationConfigurationError) as error:
        load_bff_application_configuration(inputs)
    assert str(error.value) == f"BFF configuration invalid: {FIELD}."


@pytest.mark.parametrize("success", [False, True])
def test_one_exact_logs_read_preserves_search_outcome_and_unknown_money(
    success: bool,
) -> None:
    saved = journal(success=success)
    before = canonical(saved)
    sent: list[httpx.Request] = []
    key = Mock(return_value=SecretStr("synthetic-private-key"))

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(
            200, content=logs(), headers={"content-type": "application/json"}
        )

    reader = BoundedOfficialWebReceipts(
        account_sha256="4" * 64,
        api_key=key,
        transport=lambda: httpx.MockTransport(answer),
        utc_clock=lambda: NOW + timedelta(seconds=3),
    )
    result = asyncio.run(reader.read(saved, check=Mock()))
    assert len(sent) == key.call_count == 1
    assert str(sent[0].url) == "https://api.tavily.com/logs"
    assert json.loads(sent[0].content)["filter_by_api_key"] is True
    assert result.credits is not None and result.credits.evidence.charged_credits == 1
    assert result.money is None and canonical(saved) == before
    assert saved.failure == (None if success else "web_response_invalid")


@pytest.mark.parametrize("status", [200, 403, 429, 503])
def test_missing_or_refused_log_keeps_original_hold_without_retry(status: int) -> None:
    saved = journal()
    sent: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(
            status, content=logs([]), headers={"content-type": "application/json"}
        )

    reader = BoundedOfficialWebReceipts(
        account_sha256="4" * 64,
        api_key=lambda: SecretStr("synthetic-private-key"),
        transport=lambda: httpx.MockTransport(answer),
        utc_clock=lambda: NOW + timedelta(seconds=3),
    )
    result = asyncio.run(reader.read(saved, check=Mock()))
    assert result.credits is None and result.money is None and len(sent) == 1
    assert saved.held_usd_nano == saved.binding.supplier_quote.reserve_usd_nano
    assert saved.held_credits == 1


def test_account_mismatch_and_authority_failure_do_not_read_key_or_call() -> None:
    key = Mock(side_effect=AssertionError("Unexpected credential read"))
    transport = Mock(side_effect=AssertionError("Unexpected provider dispatch"))
    wrong = BoundedOfficialWebReceipts(
        account_sha256="a" * 64, api_key=key, transport=transport
    )
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(wrong.read(journal(), check=Mock()))
    matching = BoundedOfficialWebReceipts(
        account_sha256="4" * 64, api_key=key, transport=transport
    )
    with pytest.raises(RuntimeError, match="revoked"):
        asyncio.run(
            matching.read(journal(), check=Mock(side_effect=RuntimeError("revoked")))
        )
    key.assert_not_called()
    transport.assert_not_called()


def test_failed_content_with_verified_logs_uses_atomic_budget_completion() -> None:
    probe = Probe()
    before = probe.attempt
    sent: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        assert not probe.active
        sent.append(request)
        return httpx.Response(
            200, content=logs(), headers={"content-type": "application/json"}
        )

    reader = BoundedOfficialWebReceipts(
        account_sha256="4" * 64,
        api_key=lambda: SecretStr("synthetic-private-key"),
        transport=lambda: httpx.MockTransport(answer),
        utc_clock=lambda: probe.now,
    )
    owner = OwnedOfficialWebAccounting(
        probe.factory, probe.executor, reader, clock=lambda: probe.now
    )
    with probe.scope():
        saved = asyncio.run(owner.complete(probe.journal, check=probe.check))
    assert len(sent) == 1 and probe.writes == 2
    assert saved.failure == "web_response_invalid" and saved.snapshot is None
    assert saved.money is None and saved.credits is not None
    assert saved.budget_assessment is not None and saved.held_usd_nano == 0
    assert probe.attempt.spent_units == 0 and probe.attempt.assessed_units == 100
    assert probe.attempt.held_units + probe.attempt.assessed_units == before.held_units
    assert probe.attempt.stages == before.stages
    assert not probe.attempt.successful_report


@pytest.mark.parametrize("logged", [False, True])
def test_bad_search_content_and_single_steam_survivor_keep_fee_guard(
    logged: bool,
) -> None:
    class BadContent(BudgetProbe):
        async def handle(self, request: httpx.Request) -> httpx.Response:
            response = await super().handle(request)
            body = response.json()
            body["query"] = "Different subject query"
            return httpx.Response(response.status_code, json=body)

    probe = BadContent()
    collected = acquire(probe)
    row = collected.search
    assert row is not None and row.failure == "web_response_invalid"
    assert collected.extraction is None and len(probe.calls) == 1
    assert isinstance(row.observation, WebResponseObservation)
    assert row.observation.receipt is not None and row.dispatched_at is not None
    observed = row.observation.receipt
    dispatched = row.dispatched_at.isoformat()
    requested: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(
            200,
            json={
                "request_id": "separate-log-request",
                "count": int(logged),
                "logs": [
                    {
                        "request_id": observed.request_id,
                        "endpoint": "search",
                        "depth": "basic",
                        "timestamp": dispatched,
                        "credits": 1,
                    }
                ]
                if logged
                else [],
            },
        )

    reader = BoundedOfficialWebReceipts(
        account_sha256="4" * 64,
        api_key=lambda: SecretStr("synthetic-private-key"),
        transport=lambda: httpx.MockTransport(answer),
        utc_clock=probe.now,
    )
    receipt = asyncio.run(reader.read(row, check=probe.check))
    assert len(requested) == 1 and receipt.money is None
    if logged:
        assert receipt.credits is not None
        row = row.verify_credits(receipt.credits.evidence, probe.now())
        row = row.assess_budget(
            prepare_web_budget_assessment(row, receipt.credits, now=probe.now()),
            probe.now(),
        )
    value = prepared(probe, replace(collected, search=row), usable=True)
    assert value.records and all(
        item.version == "retained-news-excerpt-v1" for item in value.records
    )
    assert value.web[0].failure == "web_response_invalid"
    assert value.web[0].money is None
    if logged:
        value.require_model_wait(probe.now())
        binding = value.model_binding(UUID(int=701), now=probe.now())
        assert binding.scope == value.scope
    else:
        with pytest.raises(ValueError, match="fee recovery"):
            value.model_binding(UUID(int=701), now=probe.now())
    assert probe.attempt.result is None and not probe.attempt.successful_report
