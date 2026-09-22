"""Frozen 5.6 accounting and explicit future model selection regressions."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal, cast
from uuid import uuid4

import pytest
from pydantic import SecretStr
from test_research_cost_luna import OWNER, luna_response

from game_market_intel.api.bff_application_config import load_controlled_research
from game_market_intel.config import AppSettings
from game_market_intel.llm import (
    ProviderConfigurationError,
    create_competitor_summary_provider,
)
from game_market_intel.research_reports.controlled_research import (
    current_cost_policy,
    r3_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    HISTORIC_MODEL,
    HISTORIC_PRICING,
    LUNA_MODEL,
    LUNA_PRICING,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.providers.factory import (
    create_openai_research_report_providers,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)
from tools.verification.offline_isolation import build_offline_child_environment


def test_frozen_5_6_ledger_shape_price_and_closed_execution() -> None:
    old = r3_cost_policy()
    new = current_cost_policy()
    frozen = old.model_dump(mode="json")
    assert frozen["model"] == HISTORIC_MODEL
    assert frozen["settlement"] == HISTORIC_PRICING
    assert (
        frozen["input_rate"],
        frozen["cached_input_rate"],
        frozen["output_rate"],
    ) == (500, 40, 1800)
    assert ResearchCostPolicy.model_validate(json.loads(old.model_dump_json())) == old
    assert old.reserve("extraction") == 532_372_800
    assert old.reserve("synthesis") == 536_059_200
    raw = luna_response()
    raw["model"] = HISTORIC_MODEL
    assert old.usage_cost("extraction", raw) == 43_700
    assert new.usage_cost("extraction", raw) is None
    assert new.model == LUNA_MODEL and new.settlement == LUNA_PRICING
    with pytest.raises(ResearchCostUnavailable):
        old.check_execution()


def test_frozen_5_6_operation_settles_and_closes_without_new_dispatch() -> None:
    policy = r3_cost_policy()
    calls: list[str] = []

    class Uow:
        research_cost: Any

        def __init__(self) -> None:
            self.research_cost = self

        def __enter__(self) -> Uow:
            return self

        def __exit__(self, *args: Any) -> Literal[False]:
            return False

        def commit(self) -> None:
            pass

        def policy(self) -> ResearchCostPolicy:
            return policy

        def command(
            self, operation: object, action: str, **kwargs: Any
        ) -> dict[str, str]:
            calls.append(action)
            return {"outcome": {"settle": "settled", "close": "closed"}[action]}

    admission = ResearchCostAdmission(cast(Any, lambda owner: Uow()))
    operation = ResearchCostOperation(uuid4(), OWNER, policy)
    with pytest.raises(ResearchCostUnavailable):
        admission.reserve(OWNER, policy.model)
    with pytest.raises(ResearchCostUnavailable):
        admission.dispatch(operation, "extraction")
    admission.settle(operation, "extraction", 43_700)
    admission.close(operation)
    assert calls == ["settle", "close"]


def test_explicit_5_6_local_models_reject_before_client_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_client(**kwargs: object) -> None:
        raise AssertionError("Retired model must not construct a client.")

    monkeypatch.setattr("game_market_intel.llm.factory.OpenAI", no_client)
    monkeypatch.setattr(
        "game_market_intel.research_reports.providers.factory.OpenAI", no_client
    )
    analysis = AppSettings.model_validate(
        {
            "provider": "openai",
            "openai_api_key": SecretStr("synthetic-key"),
            "openai_model": HISTORIC_MODEL,
        }
    )
    with pytest.raises(
        ProviderConfigurationError, match=r"set OPENAI_MODEL=gpt-6-luna"
    ):
        create_competitor_summary_provider(analysis)
    report = AppSettings.model_validate(
        {
            "research_report_provider": "openai",
            "openai_api_key": SecretStr("synthetic-key"),
            "research_report_openai_model": HISTORIC_MODEL,
        }
    )
    with pytest.raises(
        ProviderConfigurationError,
        match=r"set GMI_RESEARCH_REPORT_OPENAI_MODEL=gpt-6-luna",
    ):
        create_openai_research_report_providers(report)
    assert (
        AppSettings.model_validate(
            {"provider": "mock", "openai_model": HISTORIC_MODEL}
        ).provider
        == "mock"
    )


def test_closed_bff_old_model_loads_and_active_old_model_denies() -> None:
    closed = load_controlled_research(
        {
            "GMI_BFF_RESEARCH_MODE": "closed",
            "GMI_BFF_REPORT_MODEL": HISTORIC_MODEL,
        }
    )
    assert closed is not None and closed.mode == "closed"
    with pytest.raises(ValueError):
        load_controlled_research(
            {
                "GMI_BFF_RESEARCH_MODE": "igdb_only",
                "GMI_BFF_REPORT_MODEL": HISTORIC_MODEL,
            }
        )


def test_real_installed_sdk_mock_transport_two_stage_and_unknown_usage() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "tools.verification.research_cost_luna_sdk", "--child"],
        env=build_offline_child_environment(Path(__file__).resolve().parents[2]),
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    result = json.loads(completed.stdout)
    assert result["http_mock_attempts"] == 17
    assert result["real_model_calls"] == 0
    assert result["cases"][0] == "success"
    assert {"missing_write", "wrong_model", "wrong_tier"} <= set(result["cases"])
