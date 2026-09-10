import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    ResearchReportPipelineErrorKind,
    run_research_report_example,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE_PACKET = (
    ROOT
    / "data"
    / "research_reports"
    / "examples"
    / "synthetic_foundation"
    / "source_packet.json"
)


def _offline_settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        }
    )


@pytest.fixture(scope="module")
def completed_report() -> ResearchReportResult:
    return run_research_report_example(
        "synthetic-foundation",
        settings=_offline_settings(),
    )


def _client(
    runner: Callable[[str], ResearchReportResult],
) -> TestClient:
    return TestClient(
        create_app(
            surface="legacy_workbench",
            settings=_offline_settings(),
            research_report_runner=runner,
        )
    )


def _assert_error(
    response: Any,
    *,
    status_code: int,
    category: str,
    field: str | None = None,
) -> None:
    assert response.status_code == status_code
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert len(payload["errors"]) == 1
    assert payload["errors"][0]["category"] == category
    assert payload["errors"][0]["field"] == field
    serialized = json.dumps(payload, ensure_ascii=False)
    for marker in (
        "Traceback",
        "C:\\Users",
        ".codex",
        ".env",
        "OPENAI_API_KEY",
        "source_packet.json",
        "fixture_fact_extraction.json",
        "raw provider payload",
    ):
        assert marker.lower() not in serialized.lower()


def test_catalogue_is_exact_safe_lazy_metadata_and_never_calls_runner(
    completed_report: ResearchReportResult,
) -> None:
    calls: list[str] = []

    def runner(example_id: str) -> ResearchReportResult:
        calls.append(example_id)
        return completed_report

    response = _client(runner).get("/api/research-report-examples")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "data": {
            "operation": "research_report_example_list",
            "examples": [
                {
                    "id": "synthetic-foundation",
                    "label": "Synthetic automatic-report foundation",
                    "description": (
                        "Fictional checked-in source packet proving the offline "
                        "generalized source/fact/claim and fixed-report contracts."
                    ),
                    "disclosure": (
                        "Synthetic checked-in fixture; not live research or "
                        "representative market evidence."
                    ),
                }
            ],
        },
        "warnings": [],
        "errors": [],
    }
    assert calls == []


def test_catalogue_rejects_query_parameters_without_runner_call(
    completed_report: ResearchReportResult,
) -> None:
    calls: list[str] = []

    def runner(example_id: str) -> ResearchReportResult:
        calls.append(example_id)
        return completed_report

    response = _client(runner).get("/api/research-report-examples?unexpected=1")

    _assert_error(
        response,
        status_code=400,
        category="research_report_input",
    )
    assert calls == []


def test_run_returns_exact_validated_current_response_contract(
    completed_report: ResearchReportResult,
) -> None:
    calls: list[str] = []

    def runner(example_id: str) -> ResearchReportResult:
        calls.append(example_id)
        return completed_report

    response = _client(runner).post(
        "/api/research-report-examples/synthetic-foundation/run"
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert set(data) == {
        "operation",
        "example",
        "rendered_markdown",
        "json_export",
        "run_metadata",
    }
    assert data["operation"] == "research_report_example_run"
    assert set(data["example"]) == {"id", "label", "description", "disclosure"}
    assert data["example"]["id"] == "synthetic-foundation"
    export = data["json_export"]
    assert export == completed_report.report.model_dump(mode="json")
    assert data["rendered_markdown"] == completed_report.markdown == export["markdown"]
    metadata = export["provider_metadata"]
    assert data["run_metadata"] == {
        "schema_version": "automatic_research_report_v1",
        "report_contract_version": "general_game_report_v1",
        "report_id": export["report_id"],
        "generated_at": export["generated_at"],
        "provider": "mock",
        "provider_mode": "offline",
        "extractor_model": metadata["extractor_model"],
        "extractor_prompt_version": metadata["extractor_prompt_version"],
        "synthesizer_model": metadata["synthesizer_model"],
        "synthesizer_prompt_version": metadata["synthesizer_prompt_version"],
        "provider_call_count": 0,
    }
    assert calls == ["synthetic-foundation"]

    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    source_packet = json.loads(SOURCE_PACKET.read_text(encoding="utf-8"))
    assert '"content_text"' not in serialized
    for source in source_packet["sources"]:
        if len(source["content_text"]) > 500:
            assert source["content_text"] not in serialized
    for marker in (
        "raw provider payload",
        "OPENAI_API_KEY",
        "source_packet.json",
        "fixture_fact_extraction.json",
        "C:\\Users",
        ".codex",
    ):
        assert marker.lower() not in serialized.lower()


def test_unknown_id_and_invalid_request_shapes_never_call_runner(
    completed_report: ResearchReportResult,
) -> None:
    calls: list[str] = []

    def runner(example_id: str) -> ResearchReportResult:
        calls.append(example_id)
        return completed_report

    client = _client(runner)
    _assert_error(
        client.post("/api/research-report-examples/missing-example/run"),
        status_code=404,
        category="unknown_research_report_example_id",
        field="example_id",
    )
    _assert_error(
        client.post(
            "/api/research-report-examples/synthetic-foundation/run?unexpected=1"
        ),
        status_code=400,
        category="research_report_input",
    )
    _assert_error(
        client.post(
            "/api/research-report-examples/synthetic-foundation/run",
            json={},
        ),
        status_code=400,
        category="research_report_input",
    )
    assert calls == []


@pytest.mark.parametrize(
    ("kind", "category", "status_code"),
    (
        ("input_validation", "research_report_input", 500),
        ("provider_configuration", "provider_configuration", 503),
        ("provider_execution", "provider_execution", 502),
        ("citation_validation", "citation_validation", 500),
        ("invalid_export", "invalid_export", 500),
        ("unknown_internal", "unexpected_internal", 500),
    ),
)
def test_pipeline_errors_map_to_safe_api_categories(
    kind: str,
    category: str,
    status_code: int,
) -> None:
    def runner(_example_id: str) -> ResearchReportResult:
        raise ResearchReportPipelineError(
            "Display-safe research-report failure.",
            kind=cast(ResearchReportPipelineErrorKind, kind),
        )

    response = _client(runner).post(
        "/api/research-report-examples/synthetic-foundation/run"
    )

    _assert_error(response, status_code=status_code, category=category)
    message = response.json()["errors"][0]["message"]
    if kind == "unknown_internal":
        assert message == "The checked-in automatic report failed safely."
    else:
        assert message == "Display-safe research-report failure."


@pytest.mark.parametrize(
    "mutation",
    ("invalid_json", "model_mismatch", "markdown_mismatch", "metadata_mismatch"),
)
def test_publication_mismatches_fail_closed_as_invalid_export(
    completed_report: ResearchReportResult,
    mutation: str,
) -> None:
    if mutation == "invalid_json":
        invalid = completed_report.model_copy(update={"json_export": "{"})
    else:
        payload = json.loads(completed_report.json_export)
        if mutation == "model_mismatch":
            payload["report_id"] = "report-ffffffffffff"
        elif mutation == "markdown_mismatch":
            payload["markdown"] = "Mismatched Markdown\n"
        else:
            payload["provider_metadata"]["extractor_model"] = "mismatched-model"
        invalid = completed_report.model_copy(
            update={"json_export": json.dumps(payload, ensure_ascii=False)}
        )

    response = _client(lambda _example_id: invalid).post(
        "/api/research-report-examples/synthetic-foundation/run"
    )

    _assert_error(response, status_code=500, category="invalid_export")


def test_projected_response_over_one_mib_fails_closed(
    completed_report: ResearchReportResult,
) -> None:
    oversized_markdown = "x" * 1_100_000
    oversized_report = completed_report.report.model_copy(
        update={"markdown": oversized_markdown}
    )
    oversized_result = completed_report.model_copy(
        update={
            "report": oversized_report,
            "markdown": oversized_markdown,
            "json_export": json.dumps(
                oversized_report.model_dump(mode="json"),
                ensure_ascii=False,
            ),
        }
    )

    response = _client(lambda _example_id: oversized_result).post(
        "/api/research-report-examples/synthetic-foundation/run"
    )

    _assert_error(response, status_code=500, category="invalid_export")
    assert "bounded size" in response.json()["errors"][0]["message"]
