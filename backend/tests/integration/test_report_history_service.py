"""Offline integration tests for the automatic-report history service boundary."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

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
    AutomaticReportHistoryNotFoundError,
    AutomaticReportHistoryValidationError,
)


class ServiceClock:
    def __init__(self) -> None:
        self._value = datetime(2026, 8, 15, 12, tzinfo=UTC)
        self._lock = threading.Lock()

    def __call__(self) -> datetime:
        with self._lock:
            value = self._value
            self._value += timedelta(seconds=1)
            return value


def make_request(
    report_id: str,
    *,
    parent_report_id: str | None = None,
    refinement_kind: str = "initial",
    refinement_note: str | None = None,
) -> AutomaticReportHistorySaveRequest:
    result = run_research_report_example(
        "synthetic-foundation",
        settings=AppSettings.model_validate(
            {"GMI_PROVIDER": "mock", "GMI_RESEARCH_REPORT_PROVIDER": "mock"}
        ),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: report_id,
    )
    sources = tuple(
        source.model_copy(update={"provider_source_id": "123"})
        if index == 0
        else source
        for index, source in enumerate(result.report.source_records)
    )
    report = result.report.model_copy(update={"source_records": sources})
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
            refinement_kind=refinement_kind,  # type: ignore[arg-type]
            parent_report_id=parent_report_id,
            refinement_note=refinement_note,
        ),
    )


def test_service_save_list_read_delete_and_reconcile_exact_public_bytes(
    tmp_path: Path,
) -> None:
    service = AutomaticReportHistoryService(
        tmp_path / "explicit-root", clock=ServiceClock()
    )
    request = make_request("report-a11111111111")

    saved = service.save(request)
    listed = service.list()
    detail = service.read("report-a11111111111")

    assert saved.created is True
    assert saved.idempotent_replay is False
    assert saved.committed is True
    assert saved.cleanup_pending is False
    assert listed.reports == (saved.report,)
    assert listed.cleanup_pending is False
    assert detail.report == saved.report
    assert detail.report_markdown_bytes == request.rendered_markdown.encode("utf-8")
    assert detail.report_json_bytes == (
        json.dumps(
            request.json_export.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
            sort_keys=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    assert detail.report_markdown == request.rendered_markdown
    assert detail.report_json.endswith("\n")
    assert service.reconcile().cleanup_pending is False

    deleted = service.delete("report-a11111111111")
    assert deleted.committed is True
    assert deleted.deleted_report_id == "report-a11111111111"
    assert service.list().reports == ()
    with pytest.raises(AutomaticReportHistoryNotFoundError):
        service.read("report-a11111111111")


def test_service_normalization_rejects_noncanonical_public_result(
    tmp_path: Path,
) -> None:
    service = AutomaticReportHistoryService(tmp_path / "explicit-root")
    request = make_request("report-a22222222222").model_copy(
        update={"rendered_markdown": "different\n"}
    )

    with pytest.raises(AutomaticReportHistoryValidationError) as raised:
        service.save(request)

    assert "eligible" in str(raised.value)
    assert str(tmp_path) not in str(raised.value)
    assert not (tmp_path / "explicit-root" / "automatic-reports").exists()


def test_service_same_scope_child_keeps_parent_snapshot_after_parent_delete(
    tmp_path: Path,
) -> None:
    service = AutomaticReportHistoryService(
        tmp_path / "explicit-root", clock=ServiceClock()
    )
    parent = service.save(make_request("report-a33333333333"))
    child = service.save(
        make_request(
            "report-a44444444444",
            parent_report_id=parent.report.report_id,
            refinement_kind="rerun_same_scope",
            refinement_note="Same bounded public scope.",
        )
    )

    assert child.report.root_report_id == parent.report.report_id
    assert child.report.parent_report_id == parent.report.report_id
    assert child.report.generation_number == 1
    parent_snapshot = service.read(
        child.report.report_id
    ).result_metadata.lineage.parent_snapshot
    assert parent_snapshot is not None
    assert parent_snapshot.report_id == parent.report.report_id

    service.delete(parent.report.report_id)
    retained = service.read(child.report.report_id)
    assert retained.result_metadata.lineage.parent_snapshot == parent_snapshot


def test_two_service_instances_share_serialized_latest_five(tmp_path: Path) -> None:
    root = tmp_path / "explicit-root"
    clock = ServiceClock()
    services = (
        AutomaticReportHistoryService(root, clock=clock),
        AutomaticReportHistoryService(root, clock=clock),
    )
    for value in range(5):
        services[0].save(make_request(f"report-b{value:011x}"))
    barrier = threading.Barrier(2)

    def save(index: int) -> str:
        barrier.wait()
        return (
            services[index].save(make_request(f"report-c{index:011x}")).report.report_id
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        created = tuple(executor.map(save, (0, 1)))

    listed = services[0].list()
    assert set(created).issubset({summary.report_id for summary in listed.reports})
    assert len(listed.reports) == 5


def test_service_keeps_explicit_path_ownership_with_separate_settings_wiring(
    tmp_path: Path,
) -> None:
    with pytest.raises(TypeError):
        AutomaticReportHistoryService(str(tmp_path))  # type: ignore[arg-type]

    settings_fields = {name.casefold() for name in AppSettings.model_fields}
    assert "gmi_report_history_root" not in settings_fields
    assert "report_history_root" in settings_fields
    assert "project_storage_root" in settings_fields
