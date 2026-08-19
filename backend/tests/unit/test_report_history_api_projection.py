"""Strict public projection tests for G12.2 automatic-report history."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
from report_history_test_support import (
    ELIGIBLE_OPERATIONS,
    make_descriptor,
    make_request,
    write_exact_v1_bundle,
)

from game_market_intel.api.report_history import (
    CAPTURE_FAILURE_WARNING,
    CLEANUP_PENDING_WARNING,
    AutomaticReportHistoryApiProjectionError,
    AutomaticReportHistoryEnvelopeSizeError,
    automatic_report_history_save_request,
    capture_successful_automatic_report,
    history_delete_data,
    history_list_data,
    history_read_data,
    projected_history_success_envelope_size,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.storage.errors import AutomaticReportHistoryWriteError

_BROWSER_HANDOFF = {
    "method": "webextension_active_tab",
    "capture_protocol": "steam_store_browser_parser_capsule_v1",
    "explicit_user_action": "send_current_steam_page",
    "user_completion_attestation": "manual_provider_access_outside_gmi",
    "backend_fetched_accepted_page": False,
    "challenge_automation_performed": False,
    "cookie_or_account_state_imported": False,
    "raw_capture_retained": False,
}


def _public_data(request: AutomaticReportHistorySaveRequest) -> dict[str, Any]:
    metadata = request.operation_metadata.model_dump(mode="json")
    data: dict[str, Any] = {
        "operation": request.operation,
        "rendered_markdown": request.rendered_markdown,
        "json_export": request.json_export.model_dump(mode="json"),
        "run_metadata": request.run_metadata.model_dump(mode="json"),
    }
    if request.operation == "research_report_igdb_game_profile_run":
        data["research_source"] = {"source_game_id": int(metadata["igdb_source_id"])}
    elif request.operation == "research_report_wikidata_game_profile_run":
        data["research_source"] = {
            "wikidata_qid": metadata["wikidata_qid"],
            "selected_match_id": metadata["selected_match_id"],
            "aggregation_revision": metadata["aggregation_revision"],
            "selection_revision": metadata["selection_revision"],
        }
    elif request.operation == "research_report_igdb_wikidata_game_profile_run":
        pass
    else:
        data["research_sources"] = {
            "igdb_game_profile": {"source_game_id": int(metadata["igdb_source_id"])},
            "steam_store_product_page": {
                "steam_app_id": metadata["steam_app_id"],
                "title": metadata["steam_expected_title"],
            },
        }
        data["coverage"] = {"source_count": metadata["collected_source_count"]}
        if "player_feedback" in request.operation:
            data["coverage"]["player_feedback"] = {
                "language_pairs": [
                    {
                        "language_code": "english",
                        "status": metadata["english_status"],
                    },
                    {
                        "language_code": "schinese",
                        "status": metadata["simplified_chinese_status"],
                    },
                ]
            }
        if "browser_page" in request.operation:
            data["source_handoff"] = dict(_BROWSER_HANDOFF)
    return data


def _descriptor_for_data(data: dict[str, Any]) -> Any:
    return make_descriptor(cast(Any, data["operation"]))


@pytest.mark.parametrize("operation", ELIGIBLE_OPERATIONS)
def test_all_seven_public_success_shapes_build_the_exact_save_request(
    operation: str,
    tmp_path: Path,
) -> None:
    expected = make_request("report-a11111111111", operation=cast(Any, operation))

    actual = automatic_report_history_save_request(
        _public_data(expected), expected.regeneration_descriptor
    )

    assert actual == expected
    data = _public_data(expected)
    history = AutomaticReportHistoryService(tmp_path / operation)
    unconfigured = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=None,
        response_byte_limit=4 * 1024 * 1024,
    )
    saved = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=history,
        response_byte_limit=4 * 1024 * 1024,
    )
    replay = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=history,
        response_byte_limit=4 * 1024 * 1024,
    )
    assert unconfigured.data["history_capture"] == "not_configured"
    assert saved.data["history_capture"] == "saved"
    assert replay.data["history_capture"] == "saved"
    assert tuple(saved.data)[-1] == "history_capture"
    assert len(history.list().reports) == 1


@pytest.mark.parametrize("mode", ("combined", "igdb_partial", "wikidata_partial"))
def test_combined_publication_modes_project_only_collected_source_ids(
    mode: str,
    tmp_path: Path,
) -> None:
    expected = make_request(
        "report-a22222222222",
        operation="research_report_igdb_wikidata_game_profile_run",
        combined_publication_mode=cast(Any, mode),
    )

    actual = automatic_report_history_save_request(
        _public_data(expected), expected.regeneration_descriptor
    )

    assert actual == expected
    history = AutomaticReportHistoryService(tmp_path / mode)
    capture = capture_successful_automatic_report(
        _public_data(expected),
        existing_warnings=(),
        regeneration_descriptor=expected.regeneration_descriptor,
        service=history,
        response_byte_limit=4 * 1024 * 1024,
    )
    projected = history_read_data(history.read(expected.run_metadata.report_id))
    assert capture.data["history_capture"] == "saved"
    assert projected.json_export.model_dump(mode="json") == (
        expected.json_export.model_dump(mode="json")
    )


def test_capture_statuses_are_explicit_and_capture_failure_is_non_fatal(
    tmp_path: Path,
) -> None:
    request = make_request("report-a33333333333")
    data = _public_data(request)

    unconfigured = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=None,
        response_byte_limit=4 * 1024 * 1024,
    )
    saved = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=AutomaticReportHistoryService(tmp_path / "history"),
        response_byte_limit=4 * 1024 * 1024,
    )

    class FailingService:
        def save(self, _request: AutomaticReportHistorySaveRequest) -> None:
            raise AutomaticReportHistoryWriteError("private path detail")

    failed = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=cast(AutomaticReportHistoryService, FailingService()),
        response_byte_limit=4 * 1024 * 1024,
    )

    cleanup_result = (
        AutomaticReportHistoryService(tmp_path / "cleanup-history")
        .save(request)
        .model_copy(update={"cleanup_pending": True})
    )

    class CleanupPendingService:
        def save(self, _request: AutomaticReportHistorySaveRequest) -> object:
            return cleanup_result

    cleanup_pending = capture_successful_automatic_report(
        data,
        existing_warnings=(),
        regeneration_descriptor=_descriptor_for_data(data),
        service=cast(AutomaticReportHistoryService, CleanupPendingService()),
        response_byte_limit=4 * 1024 * 1024,
    )

    assert unconfigured.data["history_capture"] == "not_configured"
    assert unconfigured.warning is None
    assert saved.data["history_capture"] == "saved"
    assert saved.warning is None
    assert failed.data["history_capture"] == "save_failed"
    assert failed.warning == CAPTURE_FAILURE_WARNING
    assert "private" not in failed.warning.message
    assert cleanup_pending.data["history_capture"] == "saved"
    assert cleanup_pending.warning == CLEANUP_PENDING_WARNING


def test_worst_case_envelope_is_checked_before_storage(tmp_path: Path) -> None:
    data = _public_data(make_request("report-a44444444444"))
    existing_warnings = (
        {
            "category": "steam_review_pair_unavailable",
            "message": (
                "The English Steam review pair was unavailable because its positive "
                "stratum request timed out. The pair was omitted atomically."
            ),
        },
        {
            "category": "review_fact_trust_filtering",
            "message": "A bounded synthetic trust-filtering warning.",
        },
    )

    class CountingService:
        calls = 0

        def save(self, _request: AutomaticReportHistorySaveRequest) -> None:
            self.calls += 1

    service = CountingService()

    worst_case_data = {**data, "history_capture": "save_failed"}
    exact_limit = projected_history_success_envelope_size(
        worst_case_data,
        (*existing_warnings, CAPTURE_FAILURE_WARNING.public_dict()),
    )
    accepted = capture_successful_automatic_report(
        data,
        existing_warnings=existing_warnings,
        regeneration_descriptor=_descriptor_for_data(data),
        service=None,
        response_byte_limit=exact_limit,
    )
    assert accepted.worst_case_response_bytes == exact_limit

    with pytest.raises(AutomaticReportHistoryEnvelopeSizeError):
        capture_successful_automatic_report(
            data,
            existing_warnings=existing_warnings,
            regeneration_descriptor=_descriptor_for_data(data),
            service=cast(AutomaticReportHistoryService, service),
            response_byte_limit=exact_limit - 1,
        )

    assert service.calls == 0


def test_capture_conflict_is_one_safe_failure_without_retry(tmp_path: Path) -> None:
    history = AutomaticReportHistoryService(tmp_path / "history")
    first = make_request("report-a77777777777")
    history.save(first)
    conflict = make_request(
        "report-a77777777777", operation="research_report_wikidata_game_profile_run"
    )

    outcome = capture_successful_automatic_report(
        _public_data(conflict),
        existing_warnings=(),
        regeneration_descriptor=conflict.regeneration_descriptor,
        service=history,
        response_byte_limit=4 * 1024 * 1024,
    )

    assert outcome.data["history_capture"] == "save_failed"
    assert outcome.warning == CAPTURE_FAILURE_WARNING
    assert len(history.list().reports) == 1


def test_history_projection_is_typed_and_excludes_private_storage_fields(
    tmp_path: Path,
) -> None:
    service = AutomaticReportHistoryService(tmp_path / "history")
    saved = service.save(make_request("report-a55555555555"))

    listed = history_list_data(service.list()).model_dump(mode="json")
    read = history_read_data(service.read(saved.report.report_id)).model_dump(
        mode="json"
    )
    deleted = history_delete_data(service.delete(saved.report.report_id)).model_dump(
        mode="json"
    )

    assert listed["operation"] == "research_report_history_list"
    assert listed["reports"][0]["report_id"] == saved.report.report_id
    assert listed["retention"] == {
        "policy": "global_latest_five",
        "limit": 5,
        "active_count": 1,
    }
    assert read["operation"] == "research_report_history_read"
    assert (
        read["rendered_markdown"]
        == make_request("report-a55555555555").rendered_markdown
    )
    assert read["json_export"] == make_request(
        "report-a55555555555"
    ).json_export.model_dump(mode="json")
    assert set(read["metadata"]) == {
        "public_schema_version",
        "report_contract_version",
        "outer_schema_version",
        "sources",
        "section_statuses",
        "provider",
        "operation_metadata",
        "lineage",
        "retention",
    }
    assert not ({"manifest", "paths", "hashes", "transaction"} & set(read))
    assert deleted == {
        "operation": "research_report_history_delete",
        "report_id": saved.report.report_id,
        "deleted": True,
        "cleanup_pending": False,
    }


def test_projection_rejects_unknown_operations_and_malformed_browser_handoff() -> None:
    data = _public_data(
        make_request(
            "report-a66666666666",
            operation="research_report_igdb_steam_store_browser_page_run",
        )
    )
    data["source_handoff"] = {**data["source_handoff"], "raw_capture_retained": True}

    with pytest.raises(AutomaticReportHistoryApiProjectionError):
        automatic_report_history_save_request(
            data, make_descriptor(cast(Any, data["operation"]))
        )
    with pytest.raises(AutomaticReportHistoryApiProjectionError):
        automatic_report_history_save_request(
            {**data, "operation": "unknown"},
            make_descriptor(cast(Any, data["operation"])),
        )


def test_v1_history_read_download_projection_remains_public_and_unchanged(
    tmp_path: Path,
) -> None:
    root = tmp_path / "history"
    request = make_request("report-a88888888888")
    write_exact_v1_bundle(root, request)
    service = AutomaticReportHistoryService(root)

    projected = history_read_data(
        service.read(request.run_metadata.report_id)
    ).model_dump(mode="json")

    assert projected["rendered_markdown"] == request.rendered_markdown
    assert projected["json_export"] == request.json_export.model_dump(mode="json")
    assert "regeneration_descriptor" not in projected
    assert "metadata_version" not in projected
