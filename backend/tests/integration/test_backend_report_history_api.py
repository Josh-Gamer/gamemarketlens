"""Offline FastAPI integration tests for automatic-report history."""

from __future__ import annotations

import importlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.config import AppSettings
from game_market_intel.research_reports.export import (
    render_automatic_research_report_json,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    IgdbGameProfileOperationMetadata,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    IgdbGameProfileRegenerationDescriptor,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.services.research_reports import run_research_report_example
from game_market_intel.storage.errors import (
    AutomaticReportHistoryValidationError,
    AutomaticReportHistoryWriteError,
)

_PATH = "/api/research-reports/history"
api_app = importlib.import_module("game_market_intel.api.app")


def _settings(**overrides: object) -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
            **overrides,
        }
    )


def _request(report_id: str) -> AutomaticReportHistorySaveRequest:
    result = run_research_report_example(
        "synthetic-foundation",
        settings=_settings(),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: report_id,
    )
    report = result.report.model_copy(
        update={
            "source_records": tuple(
                source.model_copy(update={"provider_source_id": "123"})
                if index == 0
                else source
                for index, source in enumerate(result.report.source_records)
            )
        }
    )
    render_automatic_research_report_json(report)
    provider = report.provider_metadata
    return AutomaticReportHistorySaveRequest(
        operation="research_report_igdb_game_profile_run",
        rendered_markdown=report.markdown,
        json_export=report,
        run_metadata=AutomaticReportRunMetadata(
            schema_version=report.schema_version,
            report_contract_version=report.report_contract_version,
            report_id=report.report_id,
            generated_at=report.generated_at,
            provider=provider.provider,
            provider_mode=provider.mode,
            extractor_model=provider.extractor_model,
            extractor_prompt_version=provider.extractor_prompt_version,
            synthesizer_model=provider.synthesizer_model,
            synthesizer_prompt_version=provider.synthesizer_prompt_version,
            provider_call_count=provider.provider_call_count,
        ),
        operation_metadata=IgdbGameProfileOperationMetadata(igdb_source_id="123"),
        regeneration_descriptor=IgdbGameProfileRegenerationDescriptor(
            igdb_id=123,
            selected_title="Example",
            research_object_revision=1,
        ),
        lineage=AutomaticReportHistoryLineageRequest(
            refinement_kind="initial",
            parent_report_id=None,
            refinement_note=None,
        ),
    )


def _assert_envelope(response: object) -> dict[str, object]:
    payload = response.json()  # type: ignore[attr-defined]
    assert set(payload) == {"data", "warnings", "errors"}
    assert response.headers["cache-control"] == "no-store"  # type: ignore[attr-defined]
    return cast(dict[str, object], payload)


def test_history_requires_explicit_independent_root_without_startup_write(
    tmp_path: Path,
) -> None:
    absent = tmp_path / "must-not-exist"
    client = TestClient(api_app.create_app(settings=_settings()))

    response = client.get(_PATH)
    payload = _assert_envelope(response)

    assert response.status_code == 503
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert payload["errors"] == [
        {
            "category": "report_history_root",
            "message": (
                "Automatic report history requires restarting the local backend "
                "with an explicit report history root."
            ),
            "field": None,
        }
    ]
    assert not absent.exists()


def test_empty_list_is_read_only_and_uses_exact_public_contract(tmp_path: Path) -> None:
    root = tmp_path / "history"
    client = TestClient(
        api_app.create_app(settings=_settings(GMI_REPORT_HISTORY_ROOT=root))
    )

    response = client.get(_PATH)
    payload = _assert_envelope(response)

    assert response.status_code == 200
    assert payload == {
        "data": {
            "operation": "research_report_history_list",
            "reports": [],
            "retention": {
                "policy": "global_latest_five",
                "limit": 5,
                "active_count": 0,
            },
            "cleanup_pending": False,
        },
        "warnings": [],
        "errors": [],
    }
    assert not root.exists()


def test_list_read_delete_round_trip_exposes_only_public_artifacts(
    tmp_path: Path,
) -> None:
    root = tmp_path / "history"
    service = AutomaticReportHistoryService(root)
    request = _request("report-a11111111111")
    saved = service.save(request)
    stored_detail = service.read(saved.report.report_id)
    client = TestClient(
        api_app.create_app(settings=_settings(), report_history_service=service)
    )

    listed_response = client.get(_PATH)
    read_response = client.get(f"{_PATH}/{saved.report.report_id}")
    delete_response = client.delete(f"{_PATH}/{saved.report.report_id}")
    missing_response = client.get(f"{_PATH}/{saved.report.report_id}")

    listed = _assert_envelope(listed_response)
    read = _assert_envelope(read_response)
    deleted = _assert_envelope(delete_response)
    missing = _assert_envelope(missing_response)
    assert listed_response.status_code == 200
    assert listed["data"]["reports"][0]["report_id"] == saved.report.report_id  # type: ignore[index]
    detail = read["data"]
    assert read_response.status_code == 200
    assert detail["rendered_markdown"] == request.rendered_markdown  # type: ignore[index]
    assert detail["json_export"] == request.json_export.model_dump(mode="json")  # type: ignore[index]
    assert (
        json.dumps(
            detail["json_export"],  # type: ignore[index]
            ensure_ascii=False,
            indent=2,
            sort_keys=False,
        )
        + "\n"
        == stored_detail.report_json
    )
    serialized = json.dumps(detail, ensure_ascii=False)
    for private_name in ("manifest", "transaction", "staging", str(root)):
        assert private_name not in serialized
    assert deleted == {
        "data": {
            "operation": "research_report_history_delete",
            "report_id": saved.report.report_id,
            "deleted": True,
            "cleanup_pending": False,
        },
        "warnings": [],
        "errors": [],
    }
    assert missing_response.status_code == 404
    assert missing["errors"][0]["category"] == "report_history_record"  # type: ignore[index]
    assert str(root) not in json.dumps(missing)


@pytest.mark.parametrize("method", ("GET", "DELETE"))
def test_history_rejects_invalid_ids_queries_and_bodies(
    tmp_path: Path, method: str
) -> None:
    client = TestClient(
        api_app.create_app(
            settings=_settings(),
            report_history_service=AutomaticReportHistoryService(tmp_path / "history"),
        )
    )

    invalid = client.request(method, f"{_PATH}/not-a-report")
    query = client.request(method, f"{_PATH}/report-a11111111111?unexpected=1")
    body = client.request(
        method,
        f"{_PATH}/report-a11111111111",
        content=b"{}",
        headers={"content-type": "application/json"},
    )

    for response in (invalid, query, body):
        payload = _assert_envelope(response)
        assert response.status_code == 400
        assert payload["data"] is None
        assert payload["warnings"] == []
        assert payload["errors"][0]["category"] == "report_history_input"  # type: ignore[index]


def test_history_list_rejects_queries_and_bodies(tmp_path: Path) -> None:
    client = TestClient(
        api_app.create_app(
            settings=_settings(),
            report_history_service=AutomaticReportHistoryService(tmp_path / "history"),
        )
    )

    responses = (
        client.get(f"{_PATH}?unexpected=1"),
        client.request(
            "GET",
            _PATH,
            content=b"{}",
            headers={"content-type": "application/json"},
        ),
    )

    for response in responses:
        payload = _assert_envelope(response)
        assert response.status_code == 400
        assert payload["errors"][0]["category"] == "report_history_input"  # type: ignore[index]


def test_storage_failures_are_safely_mapped_without_private_details() -> None:
    class FailingService:
        def list(self) -> None:
            raise AutomaticReportHistoryValidationError("C:\\private\\manifest.json")

        def read(self, _report_id: str) -> None:
            raise AutomaticReportHistoryValidationError("secret hash detail")

        def delete(self, _report_id: str) -> None:
            raise AutomaticReportHistoryWriteError("private transaction detail")

    client = TestClient(
        api_app.create_app(
            settings=_settings(),
            report_history_service=cast(
                AutomaticReportHistoryService, FailingService()
            ),
        )
    )

    responses = (
        client.get(_PATH),
        client.get(f"{_PATH}/report-a11111111111"),
        client.delete(f"{_PATH}/report-a11111111111"),
    )

    assert [response.status_code for response in responses] == [409, 409, 500]
    for response in responses:
        payload = _assert_envelope(response)
        serialized = json.dumps(payload).lower()
        assert payload["errors"][0]["category"] == "report_history_record"  # type: ignore[index]
        assert "private" not in serialized
        assert "secret" not in serialized
        assert "manifest" not in serialized
        assert "transaction" not in serialized


def test_response_cap_is_enforced_before_success(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    service = AutomaticReportHistoryService(tmp_path / "history")
    service.save(_request("report-a22222222222"))
    client = TestClient(
        api_app.create_app(settings=_settings(), report_history_service=service)
    )
    monkeypatch.setattr(api_app, "MAX_REPORT_HISTORY_LIST_RESPONSE_BYTES", 1)

    response = client.get(_PATH)
    payload = _assert_envelope(response)

    assert response.status_code == 409
    assert payload["data"] is None
    assert payload["errors"][0]["category"] == "report_history_record"  # type: ignore[index]


def test_detail_response_cap_is_enforced_before_success(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    service = AutomaticReportHistoryService(tmp_path / "history")
    saved = service.save(_request("report-a33333333333"))
    client = TestClient(
        api_app.create_app(settings=_settings(), report_history_service=service)
    )
    monkeypatch.setattr(api_app, "MAX_REPORT_HISTORY_DETAIL_RESPONSE_BYTES", 1)

    response = client.get(f"{_PATH}/{saved.report.report_id}")
    payload = _assert_envelope(response)

    assert response.status_code == 409
    assert payload["data"] is None
    assert payload["errors"][0]["category"] == "report_history_record"  # type: ignore[index]
