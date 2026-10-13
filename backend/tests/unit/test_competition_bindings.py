"""An IGDB match alone cannot substitute a different Steam product or revision."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.competition_bindings import history_subject
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.sources.itad_history_contract import HistoryRequest
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_strategy_inputs import NOW, grants
else:
    from tests.unit.test_strategy_inputs import NOW, grants


def test_history_matches_full_saved_binding_without_mutating_original() -> None:
    raw = originals(NOW)
    selection = request_for(raw, NOW)
    rows = {row.report_id: data for row, data in zip(selection.selections, raw)}
    base = build_bundle(selection, rows, grants(), now=NOW)
    saved = JointReportExport.model_validate_json(raw[0])
    assert saved.pricing is not None
    request = HistoryRequest(
        binding=saved.pricing.binding,
        window_start=NOW - timedelta(days=31),
        window_end=NOW,
    )
    assert history_subject(base, request, rows) == "subject-0"
    assert rows[selection.selections[0].report_id] == raw[0]


@pytest.mark.parametrize(
    "changes",
    [
        {"steam_app_id": 900001},
        {"itad_id": "00000000-0000-4000-8000-000000000061"},
        {"selection_revision": 2},
        {"igdb_id": 101},
        {"igdb_id": 999},
        {"country": "GB"},
        {"platform": "Linux"},
    ],
)
def test_full_product_revision_and_scope_mismatch_is_rejected(
    changes: dict[str, Any],
) -> None:
    raw = originals(NOW)
    selection = request_for(raw, NOW)
    rows = {row.report_id: data for row, data in zip(selection.selections, raw)}
    base = build_bundle(selection, rows, grants(), now=NOW)
    saved = JointReportExport.model_validate_json(raw[0])
    assert saved.pricing is not None
    data = HistoryRequest(
        binding=saved.pricing.binding,
        window_start=NOW - timedelta(days=31),
        window_end=NOW,
    ).model_dump(mode="json")
    data["binding"].update(changes)
    with pytest.raises((ValueError, ValidationError)):
        request = HistoryRequest.model_validate_json(json.dumps(data))
        history_subject(base, request, rows)


@pytest.mark.parametrize("missing", [True, False])
def test_missing_or_changed_owner_original_is_rejected(missing: bool) -> None:
    raw = originals(NOW)
    selection = request_for(raw, NOW)
    rows = {row.report_id: data for row, data in zip(selection.selections, raw)}
    base = build_bundle(selection, rows, grants(), now=NOW)
    saved = JointReportExport.model_validate_json(raw[0])
    assert saved.pricing is not None
    request = HistoryRequest(
        binding=saved.pricing.binding,
        window_start=NOW - timedelta(days=31),
        window_end=NOW,
    )
    key = selection.selections[0].report_id
    if missing:
        rows.pop(key)
    else:
        rows[key] += b" "
    with pytest.raises(ValueError, match="absent or changed"):
        history_subject(base, request, rows)
