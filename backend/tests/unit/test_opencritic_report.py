"""Actual report, original-artifact and SDK paths with wholly synthetic transport."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from openai import OpenAI
from pydantic import SecretStr, ValidationError

from game_market_intel.api.bff_opencritic_config import opencritic_configuration
from game_market_intel.api.igdb_opencritic_report import (
    opencritic_run_data,
    opencritic_save_request,
)
from game_market_intel.config import AppSettings
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.opencritic_evidence import (
    CriticSelection,
    build_critic_evidence,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.research_reports.selected_igdb_opencritic_export import (
    SelectedIgdbOpenCriticExport,
)
from game_market_intel.services.selected_igdb_opencritic_report import (
    SelectedIgdbOpenCriticReportService,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.sources.igdb_critic_identity import IgdbCriticGameProfileAdapter
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticCriticSource,
    OpenCriticInitialScope,
    OpenCriticSourceError,
)
from game_market_intel.storage.errors import AutomaticReportHistoryValidationError
from game_market_intel.storage.report_history_local_json import (
    AutomaticReportHistoryStorage,
)
from tools.verification.offline_isolation import (
    build_offline_child_environment,
)
from tools.verification.opencritic_fixtures import (
    KEY,
    NOW,
    SENTINEL,
    CriticFixture,
    CriticModel,
)

OWNER = UUID(int=9876)


def selected(fixture: CriticFixture) -> SelectedIgdbResearchReportRequest:
    return SelectedIgdbResearchReportRequest(
        igdb_id=fixture.igdb_id,
        selected_title=fixture.title,
        research_object_revision=1,
    )


def binding(fixture: CriticFixture) -> OpenCriticBinding:
    return OpenCriticBinding(
        igdb_id=fixture.igdb_id,
        steam_app_id=fixture.app_id,
        opencritic_game_id=fixture.game_id,
        selection_revision=1,
    )


def profile_inputs(fixture: CriticFixture) -> dict[str, str]:
    return {
        "GMI_BFF_RESEARCH_MODE": "opencritic_selected",
        "GMI_BFF_REPORT_MODEL": LUNA_MODEL,
        "GMI_BFF_RESEARCH_OPENCRITIC": json.dumps(
            {
                "owner": str(OWNER),
                "start": NOW.isoformat().replace("+00:00", "Z"),
                "end": (NOW + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
                "policy": CURRENT_POLICY_VERSION,
                "query": fixture.title,
                "language": "en",
                "selected_title": fixture.title,
                "critic": {
                    "binding": binding(fixture).model_dump(mode="json"),
                    "provider_plan": "ULTRA",
                    "use_authorization": "attributed-excerpts-and-agent-opinion-v1",
                    "max_generations": 2,
                    "max_source_requests": 6,
                },
            }
        ),
    }


def service(
    fixture: CriticFixture,
    model: Any,
    *,
    confirmed: OpenCriticBinding | OpenCriticInitialScope | None = None,
) -> SelectedIgdbOpenCriticReportService:
    values: dict[str, Any] = {
        "_env_file": None,
        "GMI_RESEARCH_REPORT_PROVIDER": "openai",
        "OPENAI_API_KEY": "synthetic-model-key",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL": LUNA_MODEL,
    }
    return SelectedIgdbOpenCriticReportService(
        IgdbGameProfileSourceService(
            fixture,
            IdentityCredentials("synthetic-client", "synthetic-secret"),
            adapter=IgdbCriticGameProfileAdapter(),
            utc_clock=lambda: NOW,
        ),
        OpenCriticCriticSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(fixture.handle),
            utc_clock=lambda: NOW,
        ),
        AppSettings(**values),
        binding=confirmed if confirmed is not None else binding(fixture),
        openai_client=model,
    )


@pytest.mark.parametrize("partial", [False, True])
def test_real_components_preserve_original_quotes_and_canonical_artifacts(
    partial: bool, tmp_path: Path
) -> None:
    fixture, model = CriticFixture(partial), CriticModel()
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    data, descriptor = opencritic_run_data(selected(fixture), result)
    prepared = prepare_automatic_report_publication(
        opencritic_save_request(
            data,
            descriptor,
            AutomaticReportHistoryLineageRequest(),
        )
    )
    assert model.calls == ["extraction", "selection"]
    assert len(fixture.queries) == 1 and len(fixture.requests) == 3
    assert len(model.composite_requests) == (0 if partial else 1)
    raw = prepared.report_json_bytes
    assert SENTINEL.encode() not in raw and KEY.encode() not in raw
    outer = SelectedIgdbOpenCriticExport.model_validate_json(raw, strict=True)
    assert outer.critic_evidence.source.projection.binding == binding(fixture)
    assert outer.markdown.encode() == prepared.report_markdown_bytes
    assert b"not a PC-only score" in prepared.report_markdown_bytes
    assert outer.critic_evidence.source.projection.top_critic_review_count == (
        0 if partial else 12
    )
    assert (
        outer.critic_evidence.source.projection.top_critic_average is None
        if partial
        else True
    )
    if partial:
        assert result.selection.opinion is None
        assert result.selection.high == result.selection.low == ()
        assert b"Not supplied%" not in prepared.report_markdown_bytes
    else:
        assert len(result.selection.high) == len(result.selection.low) == 2
        assert outer.critic_evidence.claims[-1].classification == "analysis_inference"
        for row in fixture.high + fixture.low:
            assert row["snippet"].encode() in raw
            assert row["snippet"] in outer.markdown
        request = model.composite_requests[0]
        assert SENTINEL not in request["input"] and KEY not in request["input"]
        assert "topCriticScore" not in request["input"]
        changed = json.loads(raw)
        changed["critic_evidence"]["facts"][-1]["quote"] = "Invented replacement."
        with pytest.raises(ValidationError):
            SelectedIgdbOpenCriticExport.model_validate_json(json.dumps(changed))
    local = tmp_path / "no-critic-local-fallback"
    with pytest.raises(AutomaticReportHistoryValidationError, match="PostgreSQL"):
        AutomaticReportHistoryStorage(local).save(
            normalize_published_automatic_report(
                opencritic_save_request(
                    data, descriptor, AutomaticReportHistoryLineageRequest()
                ),
            )
        )
    assert not local.exists()


def verify_sdk_transport() -> None:
    fixture, model = CriticFixture(), CriticModel()
    model.costs.policy = current_cost_policy()
    requests = []

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.openai.com/v1/responses"
        assert request.method == "POST" and "cookie" not in request.headers
        body = json.loads(request.content)
        requests.append(body)
        return httpx.Response(200, json=model.create(**body))

    with OpenAI(
        api_key="synthetic-model-key",
        max_retries=0,
        http_client=httpx.Client(
            transport=httpx.MockTransport(handle),
            trust_env=False,
            follow_redirects=False,
        ),
    ) as sdk:
        operation = model.costs.reserve(OWNER, LUNA_MODEL)
        client = CostBoundOpenAIClient(sdk, model.costs, operation)
        try:
            result = asyncio.run(service(fixture, client).run(selected(fixture)))
        finally:
            model.costs.close(operation)
    assert len(requests) == 2 and model.calls == ["extraction", "selection"]
    assert [r["text"]["format"]["name"] for r in requests] == [
        "OpenAISelectedCriticExtractionContent",
        "ReportFactSelectionPlan",
    ]
    assert all(r["model"] == LUNA_MODEL and r["store"] is False for r in requests)
    assert model.costs.held == 0 and model.costs.spent == 39700
    assert result.selection.high and result.selection.low


def test_actual_sdk_mocktransport_in_guarded_child() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "tools.verification.opencritic_sdk"],
        env=build_offline_child_environment(Path(__file__).resolve().parents[2]),
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert json.loads(completed.stdout) == {
        "sdk_mock_requests": 2,
        "source_mock_requests": 3,
        "live_requests": 0,
    }


@pytest.mark.parametrize("status", [429, 500, 503])
def test_review_failure_after_identity_is_disclosed_in_same_family(status: int) -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.http_status = status
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    data, descriptor = opencritic_run_data(selected(fixture), result)
    assert data["operation"] == "research_report_igdb_opencritic_critic_evidence_run"
    assert result.snapshot.coverage == "partial" and result.snapshot.limitation
    assert len(fixture.requests) == 2 and model.calls == ["extraction", "selection"]
    assert not model.composite_requests and not result.selection.high
    assert descriptor.binding == binding(fixture)


@pytest.mark.parametrize(
    "change",
    [{"steamId": "999"}, {"type": "DLC"}, {"name": "Clockwork Orchard Remake"}],
)
def test_conflicting_identity_never_calls_model(change: dict[str, Any]) -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.detail.update(change)
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(service(fixture, model).run(selected(fixture)))
    assert len(fixture.requests) == 1 and model.calls == []


def test_author_window_owner_revision_and_attempt_budget() -> None:
    fixture = CriticFixture()
    config = opencritic_configuration(profile_inputs(fixture))
    gate = ControlledResearchAdmission(config, lambda: NOW)
    request = selected(fixture)
    gate.select(OWNER, "igdb_opencritic_critic_evidence", request)
    for owner, selection in (
        (UUID(int=2), request),
        (OWNER, request.model_copy(update={"research_object_revision": 2})),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.select(owner, "igdb_opencritic_critic_evidence", selection)
    gate.consume_source_attempt(OWNER)
    gate.consume_source_attempt(OWNER)
    with pytest.raises(ResearchCostUnavailable):
        gate.consume_source_attempt(OWNER)


def test_opinion_must_reference_selected_quotes_and_cannot_claim_consensus() -> None:
    fixture, model = CriticFixture(), CriticModel()
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    for selection in (
        CriticSelection(
            high=(),
            low=(),
            opinion="A judgment.",
            opinion_fact_ids=("critic-fact-000000000000",),
        ),
        result.selection.model_copy(
            update={"opinion": "All critics agree this will increase sales."}
        ),
    ):
        with pytest.raises(ValueError):
            build_critic_evidence(
                result.snapshot,
                selection,
                "research-object-000000000000",
                "report-000000000000",
            )
