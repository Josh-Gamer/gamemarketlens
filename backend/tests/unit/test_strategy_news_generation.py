"""Synthetic C-to-strategy roles preserve independent evidence after source loss."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_figures import figures
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
)
from game_market_intel.research_reports.strategy_versions import original_bundle

if TYPE_CHECKING:
    from test_saved_news import Fixture, fixture
    from test_saved_news_projection import absence_case
    from test_strategy_core import bundle as old_bundle
    from test_strategy_news_bundle import compose
    from test_strategy_news_numeric import dated_case
    from test_strategy_semantic_units import word
else:
    from tests.unit.test_saved_news import Fixture, fixture
    from tests.unit.test_saved_news_projection import absence_case
    from tests.unit.test_strategy_core import bundle as old_bundle
    from tests.unit.test_strategy_news_bundle import compose
    from tests.unit.test_strategy_news_numeric import dated_case
    from tests.unit.test_strategy_semantic_units import word


class Responses:
    def __init__(self, *, invalid_news: bool = False) -> None:
        self.invalid_news = invalid_news
        self.inputs: list[dict[str, Any]] = []

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        data = json.loads(kwargs["input"])
        self.inputs.append(data)
        if kwargs["text_format"] is DraftSynthesis:
            catalog = data["numeric_catalog"]["facts"]
            evidence = data["evidence"]
            news = next(
                (row for row in catalog if row["meaning"] == "news_planned_date"),
                next(
                    (
                        row
                        for row in catalog
                        if row["meaning"] == "news_publication_time"
                    ),
                    None,
                ),
            )
            # The independent base finding never depends on C being available.
            news_ids = {row["evidence_id"] for row in data["news"]["publication_dates"]}
            base = next(row for row in evidence if row["evidence_id"] not in news_ids)
            pairs = [
                (base["evidence_id"], base["subject_id"], "Retained source evidence.")
            ]
            if news is not None:
                pairs.append(
                    (
                        news["evidence_id"],
                        news["subject_id"],
                        "Invented 999" if self.invalid_news else news["marker"],
                    )
                )
            findings = [
                {
                    "finding_id": f"finding-{index}",
                    "section": "recent_developments"
                    if index
                    else "product_positioning",
                    "kind": "analysis_judgement",
                    "text": word(text),
                    "rationale": word(
                        "The retained source supports this narrow claim."
                    ),
                    "subject_ids": (subject,),
                    "supports": (evidence_id,),
                    "counterevidence": (),
                    "confidence": "limited",
                    "limitations": word("Source coverage is bounded."),
                    "condition": None,
                    "validation_metric": None,
                    "stop_condition": None,
                    "priority": None,
                }
                for index, (evidence_id, subject, text) in enumerate(pairs)
            ]
            return SimpleNamespace(
                output_parsed=DraftSynthesis.model_validate(
                    {
                        "findings": tuple(findings),
                        "executive_finding_ids": tuple(
                            row["finding_id"] for row in findings
                        ),
                    }
                )
            )
        assert kwargs["text_format"] is DraftReview
        return SimpleNamespace(
            output_parsed=DraftReview.model_validate(
                {
                    "decisions": tuple(
                        {
                            "finding_id": row["finding_id"],
                            "status": "limited",
                            "reason": word(
                                "The cited source supports only this claim."
                            ),
                            "checked_evidence_ids": tuple(row["supports"]),
                        }
                        for row in data["draft"]["findings"]
                    ),
                    "limitations": word("Retained evidence only."),
                }
            )
        )


def generate(
    case: Fixture,
    *,
    invalid_news: bool = False,
    check: Callable[[], None] = lambda: None,
) -> tuple[SavedSemanticResearch, Responses]:
    responses = Responses(invalid_news=invalid_news)
    saved = generate_strategy(
        compose(case),
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=43001),
        clock=lambda: case.value.completed_at,
        check=check,
        semantic=True,
    )
    return saved, responses


@pytest.mark.parametrize("source_failure", [False, True])
def test_two_strategy_roles_keep_base_and_surviving_news(source_failure: bool) -> None:
    case = fixture(source_failure=source_failure)
    saved, responses = generate(case)
    assert len(responses.inputs) == 2
    assert saved.schema_version == "saved_strategic_research_v4"
    assert saved.artifact.schema_version == "strategic_research_v4"
    assert saved.language_version == "strategy-presentation-v4"
    assert isinstance(saved.artifact.bundle, NewsStrategyBundle)
    assert len(saved.artifact.accepted) == 2 and not saved.artifact.partial
    assert saved.figures == figures(saved.artifact.bundle.base)
    base = saved.artifact.bundle.base
    assert original_bundle(saved) == (
        base.base if isinstance(base, CompetitionBundle) else base
    )
    for payload in responses.inputs:
        assert payload["news"]["collection_coverage"] == (
            "limited" if source_failure else "complete_for_planned_requests"
        )
        assert payload["news"]["events"]
        assert any(
            fact["meaning"] == "price" for fact in payload["numeric_catalog"]["facts"]
        )
    assert SavedSemanticResearch.model_validate_json(saved.model_dump_json()) == saved
    saved.require_readable(case.value.completed_at + timedelta(days=365))
    # Reopening uses saved artifacts, not another source/model request.
    assert len(responses.inputs) == 2


@pytest.mark.parametrize("kind", ["empty", "identity"])
def test_no_usable_news_still_analyzes_independent_base(
    kind: Literal["empty", "identity"],
) -> None:
    case = fixture(kind)
    saved, responses = generate(case)
    assert len(saved.artifact.accepted) == 1
    assert len(responses.inputs) == 2
    assert responses.inputs[0]["news"]["events"] == []
    assert responses.inputs[0]["news"]["review_coverage"] == "no_substantive_news"
    assert not any(
        row["meaning"].startswith("news_")
        for row in responses.inputs[0]["numeric_catalog"]["facts"]
    )
    assert case.evidence.model_completion is None
    assert SavedSemanticResearch.model_validate_json(saved.model_dump_json()) == saved


@pytest.mark.parametrize("reason", ["news_timeout", "source_wait_expired"])
def test_exhausted_news_wait_still_reaches_strategy_and_readable_saved_result(
    reason: str,
) -> None:
    case = fixture("empty", source_failure=True)
    rows = []
    for row in case.value.collection:
        if reason == "news_timeout":
            assert row.observation is not None
            row = row.model_copy(
                update={
                    "observation": row.observation.model_copy(
                        update={"status_code": 504, "body_complete": False}
                    ),
                    "outcome": None,
                }
            )
            rows.append(row.fail("news_timeout", row.updated_at))
        else:
            row = row.model_copy(
                update={
                    "state": "reserved",
                    "observation": None,
                    "spent_usd_nano": None,
                    "outcome": None,
                }
            )
            rows.append(row.release("source_wait_expired", row.updated_at))
    case = absence_case(case, tuple(rows), ())
    saved, responses = generate(case)
    assert len(saved.artifact.accepted) == 1
    assert len(responses.inputs) == 2
    assert case.evidence.model_completion is None
    assert all(row.state == "no_evidence" for row in case.evidence.after.stages[2:4])
    assert case.evidence.after.stages[4:] == case.evidence.before.stages[4:]
    assert all(
        row["outcome"]["reason"] == reason
        for row in responses.inputs[0]["news"]["source_outcomes"]
    )
    saved.require_readable(case.value.completed_at)
    assert SavedSemanticResearch.model_validate_json(saved.model_dump_json()) == saved


def test_local_news_wording_failure_preserves_base_without_correction_call() -> None:
    saved, responses = generate(fixture(), invalid_news=True)
    assert saved.artifact.partial
    assert [row.finding_id for row in saved.artifact.accepted] == ["finding-0"]
    assert [row.unit_id for row in saved.artifact.synthesis.excluded] == ["finding-1"]
    assert len(responses.inputs) == 2
    assert [row["finding_id"] for row in responses.inputs[1]["draft"]["findings"]] == [
        "finding-0"
    ]
    assert SavedSemanticResearch.model_validate_json(saved.model_dump_json()) == saved


def test_reviewed_calendar_is_used_by_both_roles_and_saved_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saved, responses = generate(dated_case(monkeypatch))
    finding = saved.artifact.accepted[-1]
    assert finding.text.numeric_facts.facts[0].meaning == "news_planned_date"
    assert "2030-02" in finding.text.en and "2030-02-01" not in finding.text.en
    assert responses.inputs[1]["draft"]["findings"][-1]["text"]["en"] == finding.text.en
    for changes in (
        {"schema_version": "saved_strategic_research_v3"},
        {"language_version": "strategy-presentation-v3"},
        {
            "artifact": {
                **saved.artifact.model_dump(),
                "schema_version": "strategic_research_v3",
            }
        },
    ):
        with pytest.raises(ValueError, match="version"):
            SavedSemanticResearch.model_validate({**saved.model_dump(), **changes})


@pytest.mark.parametrize("boundary", [1, 2, 3, 4, 5])
def test_revocation_remains_a_hard_stop(boundary: int) -> None:
    calls = 0

    def check() -> None:
        nonlocal calls
        calls += 1
        if calls == boundary:
            raise PermissionError("synthetic revocation")

    with pytest.raises(PermissionError, match="synthetic revocation"):
        generate(fixture(), check=check)
    assert calls == boundary


def test_empty_evidence_never_dispatches_strategy() -> None:
    source = old_bundle().model_copy(update={"evidence": (), "metrics": ()})
    responses = Responses()
    with pytest.raises(ValueError, match="No model-permitted evidence"):
        generate_strategy(
            source,
            client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
            model="synthetic-model",
            run_id=UUID(int=43002),
            clock=lambda: source.scope.as_of,
            check=lambda: None,
            semantic=True,
        )
    assert responses.inputs == []
