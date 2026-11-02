"""C composition preserves B reader details and source-specific permissions."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    SubjectHistory,
)
from game_market_intel.research_reports.competition_conflicts import price_disagreements
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.saved_news import SavedNewsOutcome
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_presentation import (
    present_discovery,
    present_strategy,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding

if TYPE_CHECKING:
    from test_saved_news import fixture
    from test_strategy_news_bundle import compose
    from test_strategy_news_generation import Responses
else:
    from tests.unit.test_saved_news import fixture
    from tests.unit.test_strategy_news_bundle import compose
    from tests.unit.test_strategy_news_generation import Responses


def generate(source: NewsStrategyBundle) -> tuple[SavedSemanticResearch, Responses]:
    responses = Responses()
    saved = generate_strategy(
        source,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=43003),
        clock=lambda: source.news.completed_at,
        check=lambda: None,
        semantic=True,
    )
    return saved, responses


def source_with_history(*, export: bool = True) -> NewsStrategyBundle:
    source = compose(fixture(source_failure=True))
    base = source.base
    assert isinstance(base, CompetitionBundle)
    quote = next(row for row in base.metrics if row.shop == "itad-shop-61")
    assert quote.value is not None
    assert isinstance(source.news, SavedNewsOutcome)
    plan = source.news.binding.plan
    assert plan is not None
    target = next(row for row in plan.sources if row.request.subject_id == "subject-0")
    request = HistoryRequest(
        binding=ItadBinding(
            igdb_id=int(base.scope.subjects[0].identity.removeprefix("IGDB:")),
            steam_app_id=target.request.steam_app_id,
            itad_id="00000000-0000-4000-8000-000000000061",
            selection_revision=1,
        ),
        window_start=quote.observed_at - timedelta(days=1),
        window_end=quote.observed_at,
    )
    use = HistoryUse(
        version="strategic-itad-history-use-v2",
        request_sha256=request.sha256,
        authorization_reference="synthetic-reader-history",
        expires_at=source.news.completed_at + timedelta(hours=1),
        retention_until=None,
        collection=True,
        storage=True,
        model_metrics=True,
        display=True,
        export=export,
        synthetic=True,
    )
    amount = quote.value + Decimal("10")
    money = {"amount": str(amount), "amountInt": int(amount * 100), "currency": "USD"}
    snapshot = project_history(
        json.dumps(
            [
                {
                    "timestamp": quote.observed_at.isoformat(),
                    "shop": {"id": 61, "name": "Steam"},
                    "deal": {"price": money, "regular": money, "cut": 0},
                }
            ]
        ).encode(),
        request,
        use,
        source.news.completed_at,
    )
    base = CompetitionBundle.model_validate(
        {
            **base.model_dump(),
            "collected_at": source.news.completed_at,
            "histories": (SubjectHistory(subject_id="subject-0", snapshot=snapshot),),
        }
    )
    return NewsStrategyBundle(base=base, news=source.news)


def test_c_reader_keeps_b_content_after_source_loss() -> None:
    source = source_with_history()
    assert isinstance(source.base, CompetitionBundle)
    saved, responses = generate(source)
    before = saved.model_dump_json()
    reader = present_strategy(saved, now=source.news.completed_at + timedelta(hours=2))
    expected = price_disagreements(source.base, "reader")
    assert len(expected) == 1
    assert reader.conflicts == expected
    assert reader.discovery == present_discovery(source.base)
    assert reader.discovery is not None and reader.discovery.assessments
    assert reader.history_figures == saved.history_figures and reader.history_figures
    assert reader.scope == source.scope_for("reader")
    assert set(expected[0].evidence_ids) <= {row.evidence_id for row in reader.evidence}
    assert {row.finding.section for row in reader.findings} == {
        "product_positioning",
        "recent_developments",
    }
    assert not reader.partial
    assert saved.model_dump_json() == before
    assert len(responses.inputs) == 2  # Saved reading never recollects or regenerates.


@pytest.mark.parametrize("field", ["display", "export"])
def test_c_reader_masks_competitor_text_without_reader_permission(
    field: Literal["display", "export"],
) -> None:
    source = compose(fixture(source_failure=True))
    assert isinstance(source.base, CompetitionBundle)
    data = source.base.model_dump()
    profile = data["profiles"][0]
    profile["use"][field] = False
    base = CompetitionBundle.model_validate(data)
    source = NewsStrategyBundle(base=base, news=source.news)
    saved, _ = generate(source)
    reader = present_strategy(saved, now=source.news.completed_at)
    number = base.profiles[0].content.profile.source_game_id
    subject = next(
        row for row in reader.scope.subjects if row.identity == f"IGDB:{number}"
    )
    assert subject.title == subject.identity
    assert reader.scope == source.scope_for("reader")
    assert reader.discovery == present_discovery(base)
    assert not any(
        row.evidence_id.startswith(f"e-profile-igdb-{number}-")
        for row in reader.evidence
    )


def test_c_reader_omits_nonexportable_history_and_its_conflict() -> None:
    source = source_with_history(export=False)
    assert isinstance(source.base, CompetitionBundle)
    assert price_disagreements(source.base, "model")
    saved, _ = generate(source)
    reader = present_strategy(saved, now=source.news.completed_at)
    assert reader.conflicts == () and reader.history_figures == ()
    assert not any(row.evidence_id == "e-history-subject-0" for row in reader.evidence)


@pytest.mark.parametrize("kind", ["empty", "identity"])
def test_c_absence_does_not_hide_the_independent_saved_report(
    kind: Literal["empty", "identity"],
) -> None:
    source = compose(fixture(kind, source_failure=kind == "empty"))
    assert isinstance(source.news, SavedNewsOutcome)
    assert source.news.outcome.kind == "no_evidence"
    saved, responses = generate(source)
    reader = present_strategy(saved, now=source.news.completed_at + timedelta(days=1))
    assert [row.finding.section for row in reader.findings] == ["product_positioning"]
    assert reader.evidence and not reader.partial
    assert reader.scope.model_dump() == source.scope_for("reader").model_dump()
    if isinstance(source.base, CompetitionBundle):
        assert reader.discovery == present_discovery(source.base)
    assert len(responses.inputs) == 2
