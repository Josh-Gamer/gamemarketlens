"""Offline commercial reading with an incomplete later pipeline and sealed bytes."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    AutomaticGamalyticComparisons,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.storage.commercial_read_snapshot import (
    CommercialComparisonReadSeal,
    CommercialReadPhase,
    StoredCommercialReadPhase,
    StoredCommercialReportSnapshot,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_commercial_strategy_snapshot import commercial_case
    from test_strategy_core import NOW
else:
    from tests.unit.test_commercial_strategy_snapshot import commercial_case
    from tests.unit.test_strategy_core import NOW


def capture(
    monkeypatch: pytest.MonkeyPatch,
    *,
    comparison: bool = True,
    failure: str | None = None,
) -> tuple[bytes, StoredCommercialReportSnapshot]:
    case, stored, _, _ = commercial_case(
        monkeypatch, competition=comparison, failure=failure
    )
    plan = case.evidence.execution
    assert stored.commercial is not None
    phases = tuple(
        GamalyticPhaseResult.model_validate_json(raw)
        for _, raw in stored.commercial.phases
    )
    seal = None
    if comparison:
        preview = phases[1].binding.preview
        assert isinstance(preview, AutomaticGamalyticComparisons)
        # Synthetic independent B readback; SQL custody is a separate native gate.
        seal = CommercialComparisonReadSeal(
            run_id=preview.collection_run_id,
            binding_sha256=preview.collection_binding_sha256,
            bundle_sha256=preview.bundle_sha256,
            collected_at=NOW + timedelta(seconds=21),
        )
    return case.canonical, StoredCommercialReportSnapshot(
        owner=plan.owner_user_id,
        report_id=case.value.original.report_id,
        execution_content=canonical(plan),
        execution_sha256=plan.sha256,
        # Deliberately use the saved-original attempt before either C model.
        attempt=case.evidence.before,
        phases=tuple(
            StoredCommercialReadPhase(
                cast(CommercialReadPhase, phase.binding.preview.phase.phase),
                canonical(phase),
                phase.sha256,
            )
            for phase in phases
        ),
        comparison=seal,
    )


def read(
    raw: bytes,
    stored: StoredCommercialReportSnapshot,
    channel: Literal["web", "pdf"] = "web",
) -> Any:
    return stored.present(
        raw, channel=channel, now=NOW + timedelta(days=400), check=lambda: None
    )


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_target_readable_without_later_comparison_news_or_analysis(
    monkeypatch: pytest.MonkeyPatch, channel: Literal["web", "pdf"]
) -> None:
    raw, stored = capture(monkeypatch)
    incomplete = replace(
        stored,
        phases=(
            stored.phases[0],
            StoredCommercialReadPhase("commercial_comparisons", None, None),
        ),
        comparison=None,
    )
    before = incomplete.attempt.model_dump_json()
    result = read(raw, incomplete, channel)
    assert [slot.state for slot in result.phases] == ["saved", "not_saved"]
    assert result.phases[0].material.subjects[0].state == "available"
    assert result.phases[0].material.subjects[0].metrics
    assert result.phases[1].material is None
    assert incomplete.attempt.result is None
    assert not incomplete.attempt.successful_report
    assert incomplete.attempt.model_dump_json() == before
    public = result.model_dump_json()
    assert all(
        private not in public
        for private in (
            "owner_user_id",
            "attempt_id",
            "request_sha256",
            "authorization_reference",
        )
    )


@pytest.mark.parametrize("failure", [None, "failure", "queue", "denied"])
@pytest.mark.parametrize("comparison", [False, True])
def test_saved_source_disposition_does_not_depend_on_model_success(
    monkeypatch: pytest.MonkeyPatch, failure: str | None, comparison: bool
) -> None:
    raw, stored = capture(monkeypatch, comparison=comparison, failure=failure)
    result = read(raw, stored)
    assert all(slot.state == "saved" for slot in result.phases)
    target = result.phases[0].material.subjects[0]
    assert target.state == (
        "available"
        if failure is None
        else "failed"
        if failure == "failure"
        else "not_collected"
    )
    assert not stored.attempt.successful_report


def test_no_saved_phase_is_explicitly_unknown_not_success_or_proven_absence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, stored = capture(monkeypatch)
    empty = replace(
        stored,
        phases=tuple(
            StoredCommercialReadPhase(s.phase, None, None) for s in stored.phases
        ),
        comparison=None,
    )
    result = read(raw, empty)
    assert [s.state for s in result.phases] == ["not_saved", "not_saved"]
    assert all(s.material is None for s in result.phases)
    with pytest.raises(ValueError, match="every planned phase"):
        read(raw, replace(empty, phases=()))


@pytest.mark.parametrize(
    "field", ["run_id", "binding_sha256", "bundle_sha256", "collected_at"]
)
def test_independent_comparison_custody_mismatch_is_rejected(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    raw, stored = capture(monkeypatch)
    assert stored.comparison is not None
    changed: Any = (
        UUID(int=909)
        if field == "run_id"
        else NOW + timedelta(seconds=31)
        if field == "collected_at"
        else "f" * 64
    )
    with pytest.raises(ValueError, match="saved B custody"):
        read(
            raw,
            replace(stored, comparison=replace(stored.comparison, **{field: changed})),
        )


@pytest.mark.parametrize(
    "kind", ["owner", "report", "plan", "phase", "missing_seal", "order"]
)
def test_changed_owner_original_plan_or_phase_never_falls_back_to_missing(
    monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    raw, stored = capture(monkeypatch)
    if kind == "owner":
        stored = replace(stored, owner=UUID(int=909))
    elif kind == "report":
        stored = replace(stored, report_id="report-ffffffffffff")
    elif kind == "plan":
        stored = replace(stored, execution_content=stored.execution_content + b" ")
    elif kind == "phase":
        first = stored.phases[0]
        assert first.content is not None
        stored = replace(
            stored,
            phases=(replace(first, content=first.content + b" "), stored.phases[1]),
        )
    elif kind == "missing_seal":
        stored = replace(
            stored, phases=(replace(stored.phases[0], content=None), stored.phases[1])
        )
    else:
        stored = replace(stored, phases=tuple(reversed(stored.phases)))
    with pytest.raises(ValueError):
        read(raw, stored)


def test_current_access_rechecked_and_no_model_channel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, stored = capture(monkeypatch, comparison=False)
    denied = Mock(side_effect=ResearchCostUnavailable())
    with pytest.raises(ResearchCostUnavailable):
        stored.present(raw, channel="web", now=NOW + timedelta(days=400), check=denied)
    denied.assert_called_once()
    gate = Mock(side_effect=[None, None, None, None, None, ResearchCostUnavailable()])
    with pytest.raises(ResearchCostUnavailable):
        stored.present(raw, channel="web", now=NOW + timedelta(days=400), check=gate)
    assert gate.call_count == 6
    with pytest.raises(ValueError, match="envelope"):
        read(raw, stored, cast(Any, "model"))
