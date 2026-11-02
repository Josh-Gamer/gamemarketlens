"""Detached commercial/C graphs and the real semantic generation/reader boundary.

Provider responses and phase journals are synthetic. These tests do not prove
SQL seal capture, full automatic admission or source/model dispatch authority.
"""

from __future__ import annotations

import json
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid5

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
    semantic_input,
)
from game_market_intel.research_reports.strategy_semantic_presentation import (
    present_semantic,
)
from game_market_intel.research_reports.strategy_semantic_units import DraftSynthesis
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_gamalytic_presentation import saved
    from test_saved_news import fixture
    from test_strategy_core import NOW
    from test_strategy_news_bundle import compose
    from test_strategy_semantic_generation import SemanticResponses
    from test_strategy_semantic_units import draft, word
else:
    from tests.unit.test_gamalytic_presentation import saved
    from tests.unit.test_saved_news import fixture
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_news_bundle import compose
    from tests.unit.test_strategy_semantic_generation import SemanticResponses
    from tests.unit.test_strategy_semantic_units import draft, word


def commercial_bundle(
    monkeypatch: pytest.MonkeyPatch,
    *,
    competition: bool = False,
    failure: str | None = None,
    permission: dict[str, Any] | None = None,
    news_absent: bool = False,
) -> NewsStrategyBundle:
    with monkeypatch.context() as local:
        # Give the independent B/commercial/C fixtures nonoverlapping phase clocks.
        local.setattr("tests.unit.test_saved_news.READY", NOW + timedelta(seconds=40))
        local.setattr(
            "tests.unit.test_saved_news.FINISHED", NOW + timedelta(seconds=43)
        )
        local.setattr(
            "tests.unit.test_news_collection_completion.FINISHED",
            NOW + timedelta(seconds=43),
        )
        case = fixture(
            "empty" if news_absent else "reviewed", source_failure=competition
        )
    existing = compose(case)
    base = existing.base
    if isinstance(base, CompetitionBundle):
        base = CompetitionBundle.model_validate(
            {**base.model_dump(), "collected_at": NOW + timedelta(seconds=21)}
        )
    phases: list[GamalyticPhaseResult] = []
    for kind in ("target", "comparisons") if competition else ("target",):
        original = saved(cast(Any, kind))
        data = original.binding.model_dump()
        context = case.value.context
        digest = case.value.binding.execution_sha256
        phase_name = data["preview"]["phase"]["phase"]
        operation = uuid5(context.attempt_id, f"gamalytic:{phase_name}:" + digest)
        data.update(
            owner_user_id=context.owner_user_id,
            attempt_id=context.attempt_id,
            request_sha256=context.request_sha256,
            execution_sha256=digest,
            policy_sha256="a" * 64,
        )
        preview = data["preview"]
        preview.update(execution_sha256=digest, operation_id=operation)
        if kind == "target":
            preview["phase"]["started_at"] = NOW - timedelta(seconds=5)
            preview["phase"]["deadline_at"] = NOW + timedelta(seconds=145)
            calls = [preview["collection"]]
        else:
            assert isinstance(base, CompetitionBundle)
            preview.update(
                original_sha256=case.value.original.content_sha256,
                collection_binding_sha256=case.value.binding.collection_binding_sha256,
                bundle_sha256=base.sha256,
            )
            calls = [row["collection"] for row in preview["subjects"]]
        for call in calls:
            assert call is not None
            call.update(
                owner_user_id=context.owner_user_id,
                attempt_id=context.attempt_id,
                request_sha256=context.request_sha256,
                parent_execution_sha256=digest,
                policy_sha256="a" * 64,
                operation_id=operation
                if kind == "target"
                else uuid5(operation, call["request"]["subject_id"]),
            )
            if kind == "target":
                call.update(
                    created_at=preview["phase"]["started_at"],
                    deadline_at=preview["phase"]["deadline_at"] - timedelta(seconds=30),
                )
        binding = GamalyticPhaseBinding.model_validate(data)
        count = len(binding.calls)
        states = (
            tuple(failure if index == 0 else "projection" for index in range(count))
            if failure is not None
            else ()
        )
        with monkeypatch.context() as local:
            local.setattr(
                "tests.unit.test_gamalytic_presentation.phase", lambda _: binding
            )
            value = saved(
                cast(Any, kind),
                permission={"retention_until": None, **(permission or {})},
                states=states,
            )
        phases.append(value)
    return NewsStrategyBundle(
        schema_version="strategy_evidence_v5",
        base=base,
        news=case.value,
        commercial=CommercialStrategySources(phases=tuple(phases)),
    )


@pytest.mark.parametrize("competition", [False, True])
@pytest.mark.parametrize("news_absent", [False, True])
def test_all_saved_material_enters_one_source_bound_input(
    monkeypatch: pytest.MonkeyPatch, competition: bool, news_absent: bool
) -> None:
    bundle = commercial_bundle(
        monkeypatch, competition=competition, news_absent=news_absent
    )
    before = bundle.model_dump_json()
    catalog = build_numeric_catalog(bundle, now=bundle.scope.as_of)
    visible = semantic_input(bundle, now=bundle.scope.as_of)
    assert catalog.version == "semantic-numeric-catalog-v3"
    estimates = [
        fact for fact in catalog.facts if fact.meaning.startswith("estimated_")
    ]
    assert len(estimates) == (16 if competition else 4)
    assert {fact.subject_id for fact in estimates} == {
        row.subject_id for row in bundle.scope.subjects
    }
    assert {fact.evidence_id for fact in estimates} <= {
        row.evidence_id for row in bundle.evidence
    }
    assert len(cast(list[object], visible["commercial"])) == (2 if competition else 1)
    assert bundle.model_dump_json() == before
    assert NewsStrategyBundle.model_validate_json(before) == bundle
    encoded = json.dumps(visible)
    assert "policy_sha256" not in encoded and "supplier_allowance_sha256" not in encoded
    assert (
        "USD 1234" not in encoded
        and "Gamalytic values are supplier estimates" in encoded
    )
    assert bundle.base.evidence == bundle.evidence[: len(bundle.base.evidence)]


@pytest.mark.parametrize("failure", ["failure", "transport", "queue", "denied"])
@pytest.mark.parametrize("competition", [False, True])
def test_source_loss_preserves_independent_evidence_and_exact_gap(
    monkeypatch: pytest.MonkeyPatch, failure: str, competition: bool
) -> None:
    value = commercial_bundle(monkeypatch, failure=failure, competition=competition)
    output = cast(Any, value.model_input(now=value.scope.as_of, check=lambda: None))
    assert output["commercial"][0]["subjects"][0]["state"] in {
        "failed",
        "not_collected",
    }
    assert output["commercial"][0]["subjects"][0]["reason"]
    assert value.base.evidence == value.evidence[: len(value.base.evidence)]
    estimates = [
        fact
        for fact in build_numeric_catalog(value, now=value.scope.as_of).facts
        if fact.meaning.startswith("estimated_")
    ]
    assert len(estimates) == (8 if competition else 0)
    assert not any(fact.subject_id == "subject-0" for fact in estimates)


@pytest.mark.parametrize(
    "fault",
    [
        "version",
        "missing",
        "owner",
        "request",
        "execution",
        "late",
        "duplicate",
        "order",
    ],
)
def test_changed_custody_cannot_become_an_ordinary_gap(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    value = commercial_bundle(monkeypatch, competition=True)
    data = value.model_dump()
    phases = data["commercial"]["phases"]
    if fault == "version":
        data["schema_version"] = "strategy_evidence_v4"
    elif fault == "missing":
        data["commercial"] = None
    elif fault == "duplicate":
        data["commercial"]["phases"] = (phases[0], phases[0])
    elif fault == "order":
        data["commercial"]["phases"] = tuple(reversed(phases))
    elif fault == "late":
        phases[0]["completed_at"] = value.news.completed_at
    else:
        key = {
            "owner": "owner_user_id",
            "request": "request_sha256",
            "execution": "execution_sha256",
        }[fault]
        phases[0]["binding"][key] = UUID(int=991) if fault == "owner" else "f" * 64
    with pytest.raises(ValueError):
        NewsStrategyBundle.model_validate(data)


@pytest.mark.parametrize(
    "field", ["original_sha256", "collection_binding_sha256", "bundle_sha256"]
)
def test_comparison_has_exact_original_and_b_binding(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    data = commercial_bundle(monkeypatch, competition=True).model_dump()
    data["commercial"]["phases"][1]["binding"]["preview"][field] = "f" * 64
    with pytest.raises(ValueError, match="saved B custody"):
        NewsStrategyBundle.model_validate(data)


class CommercialResponses(SemanticResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        if kwargs["text_format"] is not DraftSynthesis:
            return super().parse(**kwargs)
        self.calls.append(kwargs)
        source = json.loads(kwargs["input"])
        facts = [
            fact
            for fact in source["numeric_catalog"]["facts"]
            if fact["meaning"]
            in {"estimated_copies_sold", "estimated_average_playtime"}
        ]
        data = draft().model_dump()
        for finding, fact in zip(data["findings"], facts[:2], strict=True):
            finding["text"] = word(f"Supplier estimate: {fact['marker']}.")
            finding["supports"] = (fact["evidence_id"],)
            finding["subject_ids"] = (fact["subject_id"],)
        return SimpleNamespace(output_parsed=DraftSynthesis.model_validate(data))


def test_semantic_generation_and_saved_reader_keep_commercial_meaning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = commercial_bundle(monkeypatch)
    responses = CommercialResponses()
    result = generate_strategy(
        bundle,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=551),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert isinstance(result, SavedSemanticResearch)
    assert result.schema_version == "saved_strategic_research_v5"
    assert len(responses.calls) == 2
    assert not result.artifact.partial and len(result.artifact.accepted) == 2
    reopened = parse_saved(result.model_dump_json().encode())
    assert reopened == result
    result.require_readable(bundle.scope.as_of + timedelta(days=200))
    reader = present_semantic(result, now=bundle.scope.as_of + timedelta(days=200))
    text = " ".join(row.finding.text.en for row in reader.findings)
    assert "copies (estimated)" in text and "hours (estimated)" in text
    assert "[[N:" not in reader.model_dump_json()
    for row in reader.findings:
        assert row.numeric_context
        assert all("估" in note.wording.zh_cn for note in row.numeric_context)
    assert len(responses.calls) == 2
    # Routing remains untrusted until independent commercial journals match.
    captured = StoredStrategyPayload.capture(result.model_dump_json().encode())
    assert captured.commercial
    with pytest.raises(ResearchCostUnavailable):
        captured.require_sources(bundle, bundle.news, None)
    for key, changed in (
        ("schema_version", "saved_strategic_research_v4"),
        ("language_version", "strategy-presentation-v4"),
    ):
        data = result.model_dump()
        data[key] = changed
        with pytest.raises(ValueError):
            SavedSemanticResearch.model_validate(data)


def test_current_model_expiry_is_independent_of_saved_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = commercial_bundle(monkeypatch)
    assert value.commercial is not None
    until = value.commercial.phases[0].binding.calls[0].permission.expires_at
    assert until is not None
    value.require_retained(until)
    with pytest.raises(ValueError, match="model-use authority"):
        value.model_input(now=until, check=lambda: None)
    assert NewsStrategyBundle.model_validate_json(value.model_dump_json()) == value


@pytest.mark.parametrize(
    "text_allowed,metrics_allowed,expected",
    [(False, False, 0), (True, False, 1), (False, True, 4)],
)
def test_model_purposes_remain_separate(
    monkeypatch: pytest.MonkeyPatch,
    text_allowed: bool,
    metrics_allowed: bool,
    expected: int,
) -> None:
    value = commercial_bundle(
        monkeypatch,
        permission={"model_text": text_allowed, "model_metrics": metrics_allowed},
    )
    output = cast(Any, semantic_input(value, now=value.scope.as_of))
    rows = [
        row
        for row in output["evidence"]
        if row["evidence_id"].startswith("e-gamalytic-")
    ]
    assert len(rows) == expected
    numeric = [
        fact
        for fact in output["numeric_catalog"]["facts"]
        if fact["meaning"].startswith("estimated_")
    ]
    assert len(numeric) == (4 if metrics_allowed else 0)


def test_actual_external_custody_still_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    until = NOW + timedelta(days=10)
    value = commercial_bundle(monkeypatch, permission={"retention_until": until})
    with pytest.raises(ValueError, match="commercial custody"):
        value.require_retained(until)


@pytest.mark.parametrize("failure", [None, "failure", "denied"])
def test_b_material_survives_a_target_only_commercial_scope(
    monkeypatch: pytest.MonkeyPatch, failure: str | None
) -> None:
    full = commercial_bundle(monkeypatch, competition=True, failure=failure)
    assert full.commercial is not None
    value = NewsStrategyBundle(
        schema_version="strategy_evidence_v5",
        base=full.base,
        news=full.news,
        commercial=CommercialStrategySources(phases=full.commercial.phases[:1]),
    )
    catalog = build_numeric_catalog(value, now=value.scope.as_of)
    estimates = [
        fact for fact in catalog.facts if fact.meaning.startswith("estimated_")
    ]
    assert len(estimates) == (4 if failure is None else 0)
    assert all(fact.subject_id == "subject-0" for fact in estimates)
    assert value.base == full.base and value.news == full.news
    assert value.evidence[: len(value.base.evidence)] == value.base.evidence
    assert NewsStrategyBundle.model_validate_json(value.model_dump_json()) == value


def test_old_c_graph_keeps_legacy_serialized_shape() -> None:
    """Commercial support must leave old serialized fields unchanged."""
    value = compose(fixture())
    assert value.schema_version == "strategy_evidence_v4"
    assert "commercial" not in value.model_dump()
    assert (
        build_numeric_catalog(value, now=value.scope.as_of).version
        == "semantic-numeric-catalog-v2"
    )
