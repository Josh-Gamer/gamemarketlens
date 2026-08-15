"""Typed storage-boundary tests for successful public automatic reports."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from report_history_test_support import make_request

from game_market_intel.api.igdb_wikidata_game_profile_report import (
    SelectedIgdbWikidataResearchReportJsonExport as ApiCombinedExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    IgdbGameProfileOperationMetadata,
    PublishedAutomaticReportValidationError,
    canonical_public_json_bytes,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    G11cSourceCoverageItem,
    SelectedIgdbWikidataResearchReportJsonExport,
    render_selected_igdb_wikidata_outer_markdown,
)

ELIGIBLE_OPERATIONS = (
    "research_report_igdb_game_profile_run",
    "research_report_wikidata_game_profile_run",
    "research_report_igdb_wikidata_game_profile_run",
    "research_report_igdb_steam_store_profile_run",
    "research_report_igdb_steam_store_browser_page_run",
    "research_report_igdb_steam_store_player_feedback_run",
    "research_report_igdb_steam_store_player_feedback_browser_page_run",
)


def test_api_combined_export_import_compatibility_uses_shared_pure_model() -> None:
    assert ApiCombinedExport is SelectedIgdbWikidataResearchReportJsonExport


@pytest.mark.parametrize("operation", ELIGIBLE_OPERATIONS)
def test_all_and_only_selected_game_public_families_normalize(operation: str) -> None:
    request = make_request("report-111111111111", operation=operation)  # type: ignore[arg-type]

    candidate = normalize_published_automatic_report(request)

    assert candidate.operation == operation
    assert candidate.report_id == "report-111111111111"
    assert candidate.report_markdown_bytes.decode("utf-8") == request.rendered_markdown
    assert candidate.report_json_bytes == canonical_public_json_bytes(
        request.json_export
    )


@pytest.mark.parametrize(
    "operation",
    (
        "research_report_example_run",
        "automatic_report_technical_demo",
        "custom_analysis_run",
        "manual_intake_run",
        "pairing_begin",
        "pairing_cancel",
    ),
)
def test_synthetic_and_nonselected_operations_are_rejected(operation: str) -> None:
    payload = make_request("report-111111111111").model_dump(mode="python")
    payload["operation"] = operation

    with pytest.raises(ValidationError):
        AutomaticReportHistorySaveRequest.model_validate(payload, strict=True)


def test_ordinary_json_bytes_match_browser_download_contract() -> None:
    request = make_request("report-222222222222")
    expected = (
        json.dumps(
            request.json_export.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
            sort_keys=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")

    assert canonical_public_json_bytes(request.json_export) == expected
    assert expected.startswith(b'{\n  "schema_version"')
    assert expected.endswith(b"\n")
    assert not expected.startswith(b"\xef\xbb\xbf")


@pytest.mark.parametrize(
    "publication_mode", ("combined", "igdb_partial", "wikidata_partial")
)
def test_combined_outer_wrapper_and_markdown_remain_exact(
    publication_mode: str,
) -> None:
    request = make_request(
        "report-333333333333",
        operation="research_report_igdb_wikidata_game_profile_run",
        combined_publication_mode=publication_mode,  # type: ignore[arg-type]
    )
    assert isinstance(request.json_export, SelectedIgdbWikidataResearchReportJsonExport)

    candidate = normalize_published_automatic_report(request)
    outer = request.json_export
    expected = render_selected_igdb_wikidata_outer_markdown(
        outer.selection_binding,
        outer.source_coverage,
        outer.conflict_groups,
        outer.report.markdown,
    )

    assert outer.markdown == expected == request.rendered_markdown
    assert candidate.report_markdown_bytes == expected.encode("utf-8")
    assert candidate.report_markdown_bytes != outer.report.markdown.encode("utf-8")
    assert candidate.report_json_bytes == (
        json.dumps(
            outer.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
            sort_keys=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def test_combined_outer_cannot_be_flattened_or_used_by_an_ordinary_operation() -> None:
    request = make_request(
        "report-444444444444",
        operation="research_report_igdb_wikidata_game_profile_run",
    )
    payload = request.model_dump(mode="python")
    payload["operation"] = "research_report_igdb_game_profile_run"
    payload["operation_metadata"] = IgdbGameProfileOperationMetadata(
        igdb_source_id="123"
    )
    mismatched = AutomaticReportHistorySaveRequest.model_validate(payload, strict=True)

    with pytest.raises(PublishedAutomaticReportValidationError):
        normalize_published_automatic_report(mismatched)


@pytest.mark.parametrize("mutation", ("duplicate_provider", "unknown_source_id"))
def test_combined_coverage_must_bind_exact_public_sources(
    mutation: str,
) -> None:
    request = make_request(
        "report-454545454545",
        operation="research_report_igdb_wikidata_game_profile_run",
    )
    assert isinstance(request.json_export, SelectedIgdbWikidataResearchReportJsonExport)
    outer = request.json_export
    first = outer.source_coverage.sources[0]
    changed = (
        G11cSourceCoverageItem(
            provider="igdb",
            status=first.status,
            source_id=first.source_id,
            source_error_code=first.source_error_code,
            explanation=first.explanation,
        )
        if mutation == "duplicate_provider"
        else first.model_copy(update={"source_id": "src-ffffffffffff"})
    )
    coverage = outer.source_coverage.model_copy(
        update={"sources": (changed, outer.source_coverage.sources[1])}
    )
    markdown = render_selected_igdb_wikidata_outer_markdown(
        outer.selection_binding,
        coverage,
        outer.conflict_groups,
        outer.report.markdown,
    )
    changed_outer = outer.model_copy(
        update={"source_coverage": coverage, "markdown": markdown}
    )
    changed_request = request.model_copy(
        update={"json_export": changed_outer, "rendered_markdown": markdown}
    )

    with pytest.raises(PublishedAutomaticReportValidationError):
        normalize_published_automatic_report(changed_request)


@pytest.mark.parametrize(
    "update",
    (
        {"report_id": "report-aaaaaaaaaaaa"},
        {"provider_call_count": 2},
        {"schema_version": "automatic_research_report_v1", "provider": "openai"},
    ),
)
def test_run_metadata_parity_fails_closed(update: dict[str, object]) -> None:
    request = make_request("report-555555555555")
    metadata = request.run_metadata.model_copy(update=update)
    tampered = request.model_copy(update={"run_metadata": metadata})

    with pytest.raises(PublishedAutomaticReportValidationError):
        normalize_published_automatic_report(tampered)


@pytest.mark.parametrize(
    "rendered_markdown",
    ("missing-final-lf", "has\r\ncrlf\r\n", "\ufeffhas-bom\n"),
)
def test_noncanonical_or_mismatched_markdown_fails_closed(
    rendered_markdown: str,
) -> None:
    request = make_request("report-666666666666").model_copy(
        update={"rendered_markdown": rendered_markdown}
    )

    with pytest.raises(PublishedAutomaticReportValidationError):
        normalize_published_automatic_report(request)


def test_strict_save_boundary_forbids_arbitrary_metadata_and_raw_payload() -> None:
    payload = make_request("report-777777777777").model_dump(mode="python")
    payload["raw_provider_response"] = {"private": True}

    with pytest.raises(ValidationError):
        AutomaticReportHistorySaveRequest.model_validate(payload, strict=True)

    operation_payload = make_request(
        "report-777777777777"
    ).operation_metadata.model_dump(mode="python")
    operation_payload["prompt_body"] = "private"
    with pytest.raises(ValidationError):
        IgdbGameProfileOperationMetadata.model_validate(operation_payload, strict=True)


def test_normalized_candidate_has_only_bounded_public_summaries() -> None:
    candidate = normalize_published_automatic_report(
        make_request("report-888888888888")
    )
    safe_projection = json.dumps(
        {
            "research_object": candidate.research_object.model_dump(mode="json"),
            "sources": [source.model_dump(mode="json") for source in candidate.sources],
            "sections": candidate.section_statuses.model_dump(mode="json"),
            "provider": candidate.provider.model_dump(mode="json"),
            "operation": candidate.operation_metadata.model_dump(mode="json"),
        },
        ensure_ascii=False,
    )

    forbidden = (
        "raw_provider_response",
        "raw_review",
        "reviewer_identity",
        "browser_html",
        "browser_capsule",
        "pairing_token",
        "bridge_nonce",
        "cookie",
        "session",
        "payment",
        "api_key",
        "prompt_body",
        "stack_trace",
        "storage_root",
    )
    assert all(term not in safe_projection.casefold() for term in forbidden)


def test_run_metadata_model_is_strict_and_extra_forbidden() -> None:
    payload = make_request("report-999999999999").run_metadata.model_dump(mode="python")
    payload["generated_at"] = "2026-08-01T00:00:00Z"
    payload["raw_request"] = "private"

    with pytest.raises(ValidationError):
        AutomaticReportRunMetadata.model_validate(payload, strict=True)
