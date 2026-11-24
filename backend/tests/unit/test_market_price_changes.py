"""Exercise saved market comparisons without collection or model dispatch."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.market_price_changes import (
    SavedAnalysisRef,
    SavedAnalysisVersion,
    compare_price_history,
    target_history,
)
from game_market_intel.research_reports.market_price_chart import compared_chart
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
)

if TYPE_CHECKING:
    from test_competition_bundle import saved
    from test_itad_history import NOW, REQUEST, USE, body, event
else:
    from tests.unit.test_competition_bundle import saved
    from tests.unit.test_itad_history import NOW, REQUEST, USE, body, event

BASELINE = SavedAnalysisVersion(
    selection=SavedAnalysisRef(report_id="report-000000000001", run_id=UUID(int=1)),
    original_sha256="a" * 64,
    artifact_sha256="b" * 64,
)
UPDATE = SavedAnalysisVersion(
    selection=SavedAnalysisRef(report_id="report-000000000002", run_id=UUID(int=2)),
    original_sha256="c" * 64,
    artifact_sha256="d" * 64,
)
LATER = NOW + timedelta(minutes=10)
READ_AT = NOW + timedelta(hours=2)


def snapshot(
    rows: list[dict[str, Any]],
    *,
    later: bool = False,
    request: HistoryRequest = REQUEST,
    display: bool = True,
    export: bool = True,
) -> HistorySnapshot:
    use = USE.model_copy(
        update={"request_sha256": request.sha256, "display": display, "export": export}
    )
    return project_history(
        json.dumps(rows).encode(), request, use, LATER if later else NOW
    )


def test_compare_preserves_exact_evidence_and_gaps_in_the_change_log() -> None:
    baseline = project_history(body(), REQUEST, USE, NOW)
    update = snapshot(
        [
            event("2026-01-10T00:00:00Z", "0.00"),
            event("2026-01-19T00:00:00Z", "10"),
            event("2026-02-01T00:00:00Z", "19.999998"),
        ],
        later=True,
    )
    originals = (baseline.model_dump_json(), update.model_dump_json())
    result = compare_price_history(BASELINE, UPDATE, baseline, update, now=READ_AT)
    assert result.baseline == BASELINE and result.update == UPDATE
    assert result.before and result.before.snapshot_sha256 == baseline.sha256
    assert result.after and result.after.response_sha256 == update.response_sha256
    assert result.status == "compared"
    assert [r.status for r in result.observations] == [
        "unchanged",
        "unknown",
        "added",
        "value_changed",
    ]
    same, missing, added, revised = result.observations
    assert same.before and same.before.locator == "/events/1"
    assert same.after and same.after.locator == "/events/0"
    assert missing.before and missing.before.deal is None and missing.after is None
    assert added.before is None and added.after and added.after.locator == "/events/1"
    assert revised.before and revised.before.deal
    assert revised.after and revised.after.deal
    assert revised.before.deal.price.amount == Decimal("19.999999")
    assert revised.after.deal.price.amount == Decimal("19.999998")
    assert originals == (baseline.model_dump_json(), update.model_dump_json())


def test_newer_snapshot_keeps_raw_money_and_only_compares_denominated_prices() -> None:
    date = "2026-01-15T00:00:00Z"
    old = event(date)
    updated = event(date, "19.9900")
    updated["deal"]["price"]["amountInt"] = 199900
    first = snapshot([old])
    second = snapshot([updated], later=True)
    changes = compare_price_history(BASELINE, UPDATE, first, second, now=READ_AT)
    (row,) = changes.observations
    assert row.status == "unchanged"
    assert row.before and row.before.deal and row.before.deal.price.amountInt == 1999
    assert row.after and row.after.deal and row.after.deal.price.amountInt == 199900


def test_observations_after_the_baseline_cutoff_can_be_new() -> None:
    cutoff = "2026-02-02T00:00:00Z"
    request = REQUEST.model_copy(update={"window_end": NOW})
    old = snapshot([event("2026-02-01T00:00:00Z")])
    new = snapshot([event(cutoff)], request=request, later=True)
    compared = compare_price_history(BASELINE, UPDATE, old, new, now=READ_AT)
    assert [row.status for row in compared.observations] == ["unknown", "added"]
    assert compared.observations[1].observed_at == NOW


def test_missing_source_null_event_and_empty_history_are_distinct() -> None:
    # A known observation can disappear from the bounded feed or become null.
    date = "2026-01-15T00:00:00Z"
    known, empty = snapshot([event(date)]), snapshot([], later=True)
    null = snapshot([event(date, None)], later=True)
    missing = compare_price_history(BASELINE, UPDATE, known, None, now=READ_AT)
    assert missing.status == "missing_history" and missing.after is None
    for updated in (empty, null):
        compared = compare_price_history(BASELINE, UPDATE, known, updated, now=READ_AT)
        (row,) = compared.observations
        assert row.status == "unknown"
        assert (row.after is None) == (updated is empty)
    result = compare_price_history(BASELINE, UPDATE, snapshot([]), empty, now=READ_AT)
    assert result.status == "no_observations" and result.observations == ()


def test_shifted_window_does_not_turn_old_omission_into_a_market_change() -> None:
    known = snapshot([event("2026-01-10T00:00:00Z")])
    request = REQUEST.model_copy(
        update={"window_start": REQUEST.window_end - timedelta(days=2)}
    )
    later = snapshot([event("2026-02-01T00:00:00Z")], later=True, request=request)
    result = compare_price_history(BASELINE, UPDATE, known, later, now=READ_AT)
    assert [row.status for row in result.observations] == [
        "outside_comparison_window",
        "added",
    ]


def test_reused_observation_is_not_a_refresh() -> None:
    original = snapshot([event("2026-01-15T00:00:00Z")])
    reused = compare_price_history(BASELINE, UPDATE, original, original, now=READ_AT)
    assert reused.status == "same_snapshot" and not reused.observations
    with pytest.raises(ValueError, match="distinct"):
        compare_price_history(BASELINE, BASELINE, original, original, now=READ_AT)
    with pytest.raises(ValueError, match="later"):
        compare_price_history(
            BASELINE, UPDATE, snapshot([], later=True), original, now=READ_AT
        )


@pytest.mark.parametrize("field", ["display", "export"])
def test_reader_permissions_checked_for_both_inputs(field: str) -> None:
    allowed = snapshot([])
    denied = snapshot(
        [], later=True, display=field != "display", export=field != "export"
    )
    for left, right in ((allowed, denied), (denied, allowed)):
        with pytest.raises(ValueError, match="unavailable"):
            compare_price_history(BASELINE, UPDATE, left, right, now=READ_AT)
    with pytest.raises(ValueError, match="unavailable"):
        compare_price_history(
            BASELINE, UPDATE, allowed, None, now=NOW + timedelta(days=1)
        )


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("steam_app_id", 900099, "incomparable"),
        ("itad_id", "00000000-0000-4000-8000-000000000062", "incomparable"),
        ("selection_revision", 2, "compared"),
    ],
)
def test_market_binding_uses_provider_identity(
    key: str, value: object, expected: str
) -> None:
    row = event("2026-01-15T00:00:00Z")
    binding = REQUEST.binding.model_copy(update={key: value})
    request = REQUEST.model_copy(update={"binding": binding})
    later = snapshot([row], request=request, later=True)
    result = compare_price_history(
        BASELINE, UPDATE, snapshot([row]), later, now=READ_AT
    )
    assert result.status == expected
    if expected == "incomparable":
        assert not result.observations
        chart = compared_chart(result, None, None)
        assert chart.figure is None and chart.changes is None


def test_chart_with_one_missing_history_preserves_available_provenance() -> None:
    original = snapshot([])
    result = compare_price_history(BASELINE, UPDATE, original, None, now=READ_AT)
    chart = compared_chart(result, None, None)
    assert chart.status == "missing_history"
    assert chart.before is not None and chart.before.snapshot_sha256 == original.sha256
    assert chart.after is None and chart.figure is None and chart.changes is None
    assert chart.baseline_specification_sha256 is None


def test_owned_service_reads_only_requested_versions_and_requires_both_receipts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original, _ = saved()
    history = target_history(original)
    assert history is not None
    service = OwnedStrategyService(Mock(), clock=lambda: history.retrieved_at)
    owner = UUID(int=123)
    first, second = BASELINE.selection, UPDATE.selection
    receipts = {
        version.selection.run_id: Mock(
            owner_user_id=owner,
            report_id=version.selection.report_id,
            run_id=version.selection.run_id,
            artifact_sha256=version.artifact_sha256,
        )
        for version in (BASELINE, UPDATE)
    }
    selected: list[tuple[str, UUID | None]] = []
    current_runs = {item.report_id: item.run_id for item in (first, second)}

    def read(account: UUID, report_id: str, *, run_id: UUID | None) -> StrategyView:
        assert account == owner
        selected.append((report_id, run_id))
        receipt = receipts[run_id if run_id is not None else current_runs[report_id]]
        return StrategyView(b"synthetic original", original, receipt, None)

    monkeypatch.setattr(service, "read", read)
    reused = service.compare_saved_prices(owner, first, second)
    assert reused.status == "same_snapshot"
    ordered_pair = [(first.report_id, first.run_id), (second.report_id, second.run_id)]
    assert selected == ordered_pair * 2
    selected.clear()
    assert (
        service.compare_saved_prices(owner, first.report_id, second.report_id) == reused
    )
    assert selected == [(first.report_id, None), (second.report_id, None)] * 2
    selected.clear()
    chart = service.compare_saved_price_charts(owner, first.report_id, second.report_id)
    assert chart is not None and chart.figure is not None and chart.changes is not None
    assert chart.status == "same_snapshot"
    assert not any(chart.changes.model_dump().values())
    assert chart.baseline == reused.baseline and chart.update == reused.update
    assert chart.figure.snapshot_sha256 == history.sha256
    assert selected == [(first.report_id, None), (second.report_id, None)] * 2
    assert BASELINE.artifact_sha256 == reused.baseline.artifact_sha256
    assert reused.update.artifact_sha256 == UPDATE.artifact_sha256
    assert reused.baseline.original_sha256 == reused.update.original_sha256
    for field, wrong in (
        ("owner_user_id", UUID(int=456)),
        ("run_id", UUID(int=789)),
        ("report_id", first.report_id),
    ):
        old = getattr(receipts[second.run_id], field)
        setattr(receipts[second.run_id], field, wrong)
        with pytest.raises(ResearchCostUnavailable):
            service.compare_saved_prices(owner, first, second)
        setattr(receipts[second.run_id], field, old)

    def change_during_read(
        account: UUID, report_id: str, *, run_id: UUID
    ) -> StrategyView:
        view = read(account, report_id, run_id=run_id)
        if run_id == second.run_id:
            receipts[first.run_id].artifact_sha256 = "9" * 64
        return view

    monkeypatch.setattr(service, "read", change_during_read)
    with pytest.raises(ResearchCostUnavailable):
        service.compare_saved_prices(owner, first, second)
