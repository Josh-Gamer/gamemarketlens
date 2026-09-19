from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.api.bff_report_history_http import _response
from game_market_intel.api.bff_report_history_models import (
    MAX_DETAIL_RESPONSE_BYTES,
    MAX_LIST_RESPONSE_BYTES,
    MAX_SMALL_RESPONSE_BYTES,
    BffReportDeletedData,
    BffReportEnvelope,
    BffReportRetention,
    report_detail,
    report_list,
    report_summary,
)

if TYPE_CHECKING:
    from test_bff_report_history_api import OWNER, REPORT, fixture_detail
else:
    from tests.integration.test_bff_report_history_api import (
        OWNER,
        REPORT,
        fixture_detail,
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"owner_user_id": UUID(int=1)},
        {"report_id": "report-0123456789ab\n"},
        {"generation_number": True},
        {"generation_number": -1},
        {"root_report_id": "report-abcdef012345"},
        {"research_object_title": ""},
        {"research_object_title": "x" * 201},
        {"report_family": "wikidata_game_profile"},
        {"saved_at": None},
        {"research_object_id": "filename.md"},
    ],
)
def test_summary_rejects_invalid_or_cross_owner_results(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(Exception):
        report_summary(replace(fixture_detail().report, **changes), OWNER)


@pytest.mark.parametrize(
    "case", ["too_many", "duplicate", "order", "wrong_owner", "wrong_type"]
)
def test_list_never_repairs_invalid_service_results(case: str) -> None:
    a = fixture_detail().report
    b = replace(
        a,
        report_id="report-abcdef012345",
        root_report_id="report-abcdef012345",
        saved_at=a.saved_at + timedelta(seconds=1),
    )
    values: dict[str, object] = {
        "too_many": (a,) * 6,
        "duplicate": (a, a),
        "order": (a, b),
        "wrong_owner": (replace(a, owner_user_id=UUID(int=1)),),
        "wrong_type": [a],
    }
    with pytest.raises(Exception):
        report_list(values[case], OWNER)
    assert report_list((), OWNER).reports == ()
    assert report_list((b, a), OWNER).reports[0].report_id == b.report_id


@pytest.mark.parametrize(
    "changes",
    [
        {"markdown_sha256": "0" * 64},
        {"json_sha256": "0" * 64},
        {"report_markdown_bytes": b""},
        {"report_json_bytes": b"{}"},
        {"report_markdown_bytes": b"x" * 1_048_577},
        {"metadata_version": 3},
        {"metadata_version": True},
        {"lineage_version": True},
        {"metadata_version": 1},
        {"parent_snapshot_json": b'{"private":"input"}'},
        {
            "report_markdown_bytes": b"\xff",
            "markdown_sha256": hashlib.sha256(b"\xff").hexdigest(),
        },
    ],
)
def test_detail_rejects_entire_invalid_bundle(changes: dict[str, Any]) -> None:
    with pytest.raises(Exception):
        report_detail(replace(fixture_detail(), **changes), OWNER, REPORT)


def test_projection_contains_only_public_fields_and_safe_repr() -> None:
    detail = report_detail(fixture_detail(), OWNER, REPORT)
    data = detail.model_dump(mode="json")
    assert set(data["summary"]) == {
        "report_id",
        "operation",
        "report_family",
        "saved_at",
        "generated_at",
        "root_report_id",
        "parent_report_id",
        "generation_number",
        "research_object_id",
        "research_object_title",
    }
    assert set(data["artifacts"]) == {"markdown", "json"}
    for kind, item in data["artifacts"].items():
        assert set(item) == {"byte_count", "sha256", "download_path"}
        assert item["download_path"] == f"/api/v1/reports/{REPORT}/artifacts/{kind}"
    for value in (detail, detail.summary, BffReportEnvelope(data=detail)):
        assert str(value) == repr(value) == type(value).__name__ + "()"
    assert "owner_user_id" not in data and "regeneration_descriptor" not in data
    assert BffReportRetention().policy == "per_user_five_explicit_delete"
    with pytest.raises(Exception):
        BffReportRetention(policy="global_latest_five")  # type: ignore[arg-type]
    with pytest.raises(Exception):
        BffReportDeletedData(report_id=REPORT, owner_id="private")  # type: ignore[call-arg]
    with pytest.raises(Exception):
        BffReportEnvelope(data={"private": "input"})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "text",
    ["\x01" * 1_048_576, "汉" * 349_525, "😀" * 262_144],
    ids=["control-escaping", "non-ascii", "astral"],
)
def test_large_detail_escaping_uses_its_own_budget_without_truncation(
    text: str,
) -> None:
    # HTTP serialization limit test, deliberately independent of report rendering.
    detail = report_detail(fixture_detail(), OWNER, REPORT).model_copy(
        update={"markdown": text}
    )
    response = _response(detail, limit=MAX_DETAIL_RESPONSE_BYTES)
    import json

    assert MAX_SMALL_RESPONSE_BYTES < len(response.body) <= MAX_DETAIL_RESPONSE_BYTES
    assert json.loads(bytes(response.body))["data"]["markdown"] == text
    with pytest.raises(ValueError):
        _response(detail)
    assert (
        len(_response(report_list((), OWNER), limit=MAX_LIST_RESPONSE_BYTES).body)
        < MAX_LIST_RESPONSE_BYTES
    )


def test_wrong_result_binding_and_artifact_paths_fail_closed() -> None:
    with pytest.raises(ValueError):
        report_detail(fixture_detail(), OWNER, "report-abcdef012345")
    with pytest.raises(ValueError):
        report_detail(fixture_detail(), UUID(int=1), REPORT)
    detail = report_detail(fixture_detail(), OWNER, REPORT)
    bad = detail.artifacts.markdown.model_copy(
        update={"download_path": "https://provider.test/file"}
    )
    with pytest.raises(ValueError):
        type(detail)(
            **{
                **detail.__dict__,
                "artifacts": detail.artifacts.model_copy(update={"markdown": bad}),
            }
        )
