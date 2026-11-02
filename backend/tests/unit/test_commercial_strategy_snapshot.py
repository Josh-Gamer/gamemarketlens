"""Detached v6 commercial custody across generation and saved reopening.

Synthetic provider/source journals only. SQL authorization and catalog adoption
require the separate isolated proof; no live calls are made here.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid5

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_planning import gamalytic_policy
    from test_automatic_news_binding import saved as root_saved
    from test_gamalytic_presentation import saved as commercial_saved
    from test_news_strategy_snapshot import saved_case
    from test_saved_news import Fixture
    from test_strategy_core import NOW
    from test_strategy_news_bundle import base_for, compose
else:
    from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
    from tests.unit.test_automatic_news_binding import saved as root_saved
    from tests.unit.test_gamalytic_presentation import saved as commercial_saved
    from tests.unit.test_news_strategy_snapshot import saved_case
    from tests.unit.test_saved_news import Fixture
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_news_bundle import base_for, compose


def commercial_case(
    monkeypatch: pytest.MonkeyPatch,
    *,
    competition: bool = False,
    failure: str | None = None,
    invalid_news: bool = False,
) -> Any:
    def policy(**changes: Any) -> Any:
        changes.pop("version", None)
        return gamalytic_policy(comparisons=3 if competition else 0, **changes)

    def original(*args: Any) -> Any:
        value = root_saved(*args)
        data = value.model_dump()
        data["original"]["bound_at"] = NOW + timedelta(seconds=10)
        return type(value).model_validate(data)

    def collected(case: Fixture) -> Any:
        base = base_for(case)
        if isinstance(base, CompetitionBundle):
            base = CompetitionBundle.model_validate(
                {**base.model_dump(), "collected_at": NOW + timedelta(seconds=21)}
            )
        return base

    def augmented(case: Fixture) -> NewsStrategyBundle:
        existing = compose(case)
        plan = case.evidence.execution
        assert plan.version == "automatic-research-plan-v6"
        assert plan.policy.gamalytic is not None
        phases = []
        for kind in ("target", "comparisons") if competition else ("target",):
            data = commercial_saved(cast(Any, kind)).binding.model_dump()
            context = case.value.context
            name = data["preview"]["phase"]["phase"]
            operation = uuid5(context.attempt_id, f"gamalytic:{name}:" + plan.sha256)
            data.update(
                owner_user_id=context.owner_user_id,
                attempt_id=context.attempt_id,
                request_sha256=context.request_sha256,
                execution_sha256=plan.sha256,
                policy_sha256=plan.policy.sha256,
            )
            preview = data["preview"]
            start = NOW + timedelta(seconds=30 if kind == "comparisons" else 0)
            duration = preview["phase"]["deadline_at"] - preview["phase"]["started_at"]
            preview.update(execution_sha256=plan.sha256, operation_id=operation)
            preview["phase"].update(started_at=start, deadline_at=start + duration)
            if kind == "comparisons":
                assert isinstance(existing.base, CompetitionBundle)
                preview.update(
                    original_sha256=case.value.original.content_sha256,
                    collection_binding_sha256=case.value.binding.collection_binding_sha256,
                    bundle_sha256=existing.base.sha256,
                )
                calls = [row["collection"] for row in preview["subjects"]]
            else:
                calls = [preview["collection"]]
            for call in calls:
                assert call is not None
                call.update(
                    owner_user_id=context.owner_user_id,
                    attempt_id=context.attempt_id,
                    request_sha256=context.request_sha256,
                    parent_execution_sha256=plan.sha256,
                    policy_sha256=plan.policy.sha256,
                    operation_id=operation
                    if kind == "target"
                    else uuid5(operation, call["request"]["subject_id"]),
                    permission=cast(
                        Any, plan.collection_permission("gamalytic")
                    ).model_dump(),
                    created_at=start,
                    deadline_at=start + duration - timedelta(seconds=30),
                )
            bound = GamalyticPhaseBinding.model_validate(data)
            with monkeypatch.context() as phase_patch:
                phase_patch.setattr(
                    "tests.unit.test_gamalytic_presentation.phase", lambda _: bound
                )
                phases.append(
                    commercial_saved(
                        cast(Any, kind),
                        states=tuple(failure or "projection" for _ in bound.calls),
                    )
                )
        return NewsStrategyBundle(
            schema_version="strategy_evidence_v5",
            base=existing.base,
            news=existing.news,
            commercial=CommercialStrategySources(phases=tuple(phases)),
        )

    with monkeypatch.context() as local:
        local.setattr("tests.unit.test_news_strategy_snapshot.news_policy", policy)
        local.setattr("tests.unit.test_news_competitor_binding.news_policy", policy)
        local.setattr("tests.unit.test_saved_news.saved", original)
        local.setattr("tests.unit.test_saved_news.READY", NOW + timedelta(seconds=40))
        local.setattr(
            "tests.unit.test_saved_news.FINISHED", NOW + timedelta(seconds=43)
        )
        local.setattr(
            "tests.unit.test_news_collection_completion.FINISHED",
            NOW + timedelta(seconds=43),
        )
        local.setattr("tests.unit.test_strategy_news_bundle.base_for", collected)
        local.setattr("tests.unit.test_strategy_news_generation.compose", augmented)
        case, snapshot, model, saved = saved_case(
            source_failure=competition, invalid_news=invalid_news
        )
    bundle = saved.artifact.bundle
    assert isinstance(bundle, NewsStrategyBundle) and bundle.commercial is not None
    plan = case.evidence.execution
    captured = StoredCommercialStrategySnapshot.capture(
        case.value.context,
        plan.sha256,
        tuple(
            (row.binding.preview.phase.phase, row.model_dump_json().encode())
            for row in bundle.commercial.phases
        ),
    )
    snapshot = replace(
        snapshot, commercial=captured, execution_payload=plan.model_dump_json().encode()
    )
    return case, snapshot, model, saved


@pytest.mark.parametrize("competition", [False, True])
@pytest.mark.parametrize("failure", [None, "failure", "queue", "denied"])
def test_reopen_uses_independent_sources_after_execution_expiry(
    monkeypatch: pytest.MonkeyPatch, competition: bool, failure: str | None
) -> None:
    case, snapshot, receipt, saved = commercial_case(
        monkeypatch, competition=competition, failure=failure
    )
    before = snapshot.news.attempt.model_dump_json(), snapshot.news.payload
    assert (
        snapshot.validate(
            receipt.report_id,
            receipt,
            canonical=case.canonical,
            now=NOW + timedelta(days=200),
        )
        == saved
    )
    assert before == (snapshot.news.attempt.model_dump_json(), snapshot.news.payload)
    assert snapshot.news.attempt.result is None
    assert saved.artifact.bundle.commercial is not None
    assert saved.artifact.bundle.news == case.value


@pytest.mark.parametrize("competition", [False, True])
def test_incomplete_analysis_is_not_reclassified_by_reopening(
    monkeypatch: pytest.MonkeyPatch, competition: bool
) -> None:
    case, snapshot, receipt, saved = commercial_case(
        monkeypatch, competition=competition, invalid_news=True
    )
    reopened = snapshot.validate(
        receipt.report_id,
        receipt,
        canonical=case.canonical,
        now=NOW + timedelta(days=1),
    )
    assert reopened == saved and reopened.artifact.partial
    assert snapshot.news.attempt.result is None


@pytest.mark.parametrize("competition", [False, True])
@pytest.mark.parametrize(
    "changed",
    [
        "absent",
        "missing-phase",
        "wrong-owner",
        "wrong-plan",
        "truncated",
        "embedded-only",
    ],
)
def test_missing_foreign_or_corrupt_custody_never_releases_report(
    monkeypatch: pytest.MonkeyPatch, competition: bool, changed: str
) -> None:
    case, snapshot, receipt, _ = commercial_case(monkeypatch, competition=competition)
    captured = snapshot.commercial
    assert captured is not None
    if changed == "absent":
        snapshot = replace(snapshot, commercial=None)
    elif changed == "missing-phase":
        snapshot = replace(
            snapshot, commercial=replace(captured, phases=captured.phases[:-1])
        )
    elif changed == "wrong-owner":
        context = replace(captured.context, owner_user_id=UUID(int=77))
        snapshot = replace(snapshot, commercial=replace(captured, context=context))
    elif changed == "wrong-plan":
        snapshot = replace(
            snapshot, commercial=replace(captured, execution_sha256="f" * 64)
        )
    elif changed == "truncated":
        name, raw = captured.phases[0]
        snapshot = replace(
            snapshot, commercial=replace(captured, phases=((name, raw[:-1]),))
        )
    else:
        snapshot = replace(snapshot, execution_payload=None)
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        snapshot.validate(
            receipt.report_id,
            receipt,
            canonical=case.canonical,
            now=NOW + timedelta(days=1),
        )


@pytest.mark.parametrize("competition", [False, True])
def test_bypassing_custody_wrapper_with_only_embedded_bytes_is_rejected(
    monkeypatch: pytest.MonkeyPatch, competition: bool
) -> None:
    case, snapshot, receipt, saved = commercial_case(
        monkeypatch, competition=competition
    )
    with pytest.raises(ResearchCostUnavailable):
        if snapshot.competition:
            snapshot.competition.validate(
                receipt.report_id, receipt, now=NOW + timedelta(days=1), news=case.value
            )
        else:
            snapshot.artifact.validate(receipt.report_id, receipt, news=case.value)
    assert saved.artifact.bundle.commercial is not None
