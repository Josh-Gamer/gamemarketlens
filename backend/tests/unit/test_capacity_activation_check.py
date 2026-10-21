"""Activation must prove both application wiring and the admitted schema."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, Mock

import pytest

from game_market_intel.api import bff_application_resources as resources_module
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.api.bff_research_observation import BffResearchObservation
from tools.verification.capacity_activation_check import verify_application_activation

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
else:
    from tests.unit.test_bff_application_config import synthetic_configuration

START = datetime(2026, 10, 21, 12, tzinfo=UTC)
SHA = "a" * 40


def observation() -> dict[str, Any]:
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    observer.startup("joint_trial", "synthetic", None, "synthetic")
    observer.product_queue_started()
    return {
        "environment": {
            "GMI_BFF_PRODUCT_QUEUE_ENABLED": "true",
            "GMI_BFF_PDF_RENDER_SECONDS": "16",
        },
        "effective_pdf_seconds": 16,
        "code_sha": SHA,
        "runtime_sha": SHA,
        "catalog_revision": "r6pq0070",
        "ready_status": 204,
        "startup": {**json.loads(receipts[0]), "utc": START.isoformat()},
        "queue_start": {**json.loads(receipts[1]), "utc": START.isoformat()},
        "observed_at": START.isoformat(),
        "tasks": {"operation": "research_job_list", "available": True, "jobs": []},
    }


def test_bootstrap_and_task_readback_is_read_only_and_not_load_acceptance() -> None:
    value = observation()
    before = json.dumps(value)
    verify_application_activation(value, expected_sha=SHA, earliest_start=START)
    assert json.dumps(value) == before


@pytest.mark.parametrize(
    "fault",
    [
        "omitted_flag",
        "disabled_flag",
        "secret_field",
        "pdf",
        "effective_pdf",
        "old_code",
        "old_process",
        "old_schema",
        "not_ready",
        "no_receipt",
        "wrong_boot",
        "worker_false",
        "route_absent",
        "route_invalid",
        "stale_boot",
        "clock_missing",
        "clock_naive",
        "receipt_order",
    ],
)
def test_readable_task_route_cannot_mask_disabled_or_stale_activation(
    fault: str,
) -> None:
    value = observation()
    if fault in {"omitted_flag", "disabled_flag", "secret_field"}:
        env = value["environment"]
        if fault == "omitted_flag":
            env.pop("GMI_BFF_PRODUCT_QUEUE_ENABLED")
        elif fault == "disabled_flag":
            env["GMI_BFF_PRODUCT_QUEUE_ENABLED"] = "false"
        else:
            env["PRIVATE_TOKEN"] = "NOT_A_REAL_SECRET"
    elif fault == "pdf":
        value["environment"]["GMI_BFF_PDF_RENDER_SECONDS"] = "12"
    elif fault == "effective_pdf":
        value["effective_pdf_seconds"] = 12
    elif fault in {"old_code", "old_process", "old_schema", "not_ready"}:
        field = {
            "old_code": "code_sha",
            "old_process": "runtime_sha",
            "old_schema": "catalog_revision",
            "not_ready": "ready_status",
        }[fault]
        value[field] = 503 if fault == "not_ready" else "old"
    elif fault == "no_receipt":
        value.pop("queue_start")
    elif fault == "wrong_boot":
        value["queue_start"]["boot"] = "b" * 32
    elif fault == "worker_false":
        value["queue_start"]["worker_started"] = False
    elif fault == "route_absent":
        value["tasks"]["available"] = False
    elif fault == "route_invalid":
        value["tasks"]["jobs"] = None
    elif fault == "stale_boot":
        value["startup"]["utc"] = "2026-10-20T12:00:00+00:00"
    elif fault == "clock_missing":
        value.pop("observed_at")
    elif fault == "clock_naive":
        value["observed_at"] = "2026-10-21T12:00:00"
    else:
        value["queue_start"]["sequence"] = value["startup"]["sequence"]
    with pytest.raises(ValueError):
        verify_application_activation(value, expected_sha=SHA, earliest_start=START)


@pytest.mark.parametrize("mode", ["enabled", "disabled", "start_failure"])
def test_queue_receipt_requires_actual_owned_worker_start(
    mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    owner = BffApplicationResources(
        replace(config, product_queue_enabled=mode != "disabled"),
        resources_module.BffApplicationFactories(),
    )
    direct = Mock()
    owner._direct = direct
    owner._history = direct.history
    owner._queue_store = Mock()
    owner._continuation = Mock()
    lines: list[str] = []
    owner._observation = BffResearchObservation(lines.append)
    worker = Mock()
    worker.aclose = AsyncMock()
    if mode == "start_failure":
        worker.start.side_effect = RuntimeError("Synthetic startup failure.")
    constructor = Mock(return_value=worker)
    monkeypatch.setattr(resources_module, "BffProductJobWorker", constructor)

    async def run() -> None:
        if mode == "enabled":
            async with owner.product_worker(direct) as actual:
                assert actual is worker
                worker.start.assert_called_once()
                assert json.loads(lines[0])["event"] == "product_queue_started"
        else:
            with pytest.raises(RuntimeError):
                async with owner.product_worker(direct):
                    raise AssertionError("Unavailable worker cannot be exposed.")
            assert lines == []
        assert owner._queue_worker is None

    asyncio.run(run())
    if mode == "disabled":
        constructor.assert_not_called()
        worker.aclose.assert_not_awaited()
    else:
        worker.aclose.assert_awaited_once()
