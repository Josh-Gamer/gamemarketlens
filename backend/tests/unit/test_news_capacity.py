"""Opted-in news bytes keep exact inventory, fees, authority and saved reading.

Replies and usage are synthetic. This is not a tokenizer or live quality test.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.news_capacity import news_input_limits
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.research_reports.strategy_capacity import (
    C_REVIEW_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    import test_automatic_official_web_search as search
    from test_automatic_official_web_planning import web_policy
    from test_automatic_research_planning import compile
    from test_event_payload_capacity import large_input
    from test_event_payload_metering import setup
    from test_saved_events import fixture
    from test_strategy_capacity_automatic import expanded_policy
else:
    from tests.unit import test_automatic_official_web_search as search
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_automatic_research_planning import compile
    from tests.unit.test_event_payload_capacity import large_input
    from tests.unit.test_event_payload_metering import setup
    from tests.unit.test_saved_events import fixture
    from tests.unit.test_strategy_capacity_automatic import expanded_policy


def extend(policy: UniformResearchPolicy) -> UniformResearchPolicy:
    value = policy.model_dump()
    for cost in (value["strategy_cost"], value["news"]["cost"]):
        cost.update(version=C_SYNTHETIC_COST_VERSION, request_bytes=C_WIRE_BYTES)
    return UniformResearchPolicy.model_validate(value)


@pytest.mark.parametrize("web", [False, True])
@pytest.mark.parametrize("owner", [1, 2, 100001])
def test_expanded_news_preserves_complete_request_budget(web: bool, owner: int) -> None:
    prior = web_policy() if web else expanded_policy()
    policy = extend(prior)
    before, after = compile(prior, owner=owner), compile(policy, owner=owner)
    assert policy.news is not None and prior.news is not None
    assert news_input_limits(prior.news.cost) == (262144, 524288)
    assert news_input_limits(policy.news.cost) == (C_SYNTHESIS_BYTES, C_REVIEW_BYTES)
    assert after.model_calls == before.model_calls
    assert after.reserved_usd_nano == before.reserved_usd_nano
    assert after.deadline_at == before.deadline_at
    assert after.owner_user_id == before.owner_user_id
    assert after.attempt_id == before.attempt_id
    assert after.request_sha256 == before.request_sha256
    assert policy.maximum_source_calls == prior.maximum_source_calls
    assert policy.news.cost.model_dump(
        exclude={"version", "request_bytes"}
    ) == prior.news.cost.model_dump(exclude={"version", "request_bytes"})
    assert [(s.stage, s.reserved_units, s.state) for s in after.stages] == [
        (s.stage, s.reserved_units, s.state) for s in before.stages
    ]
    assert after.sha256 != before.sha256
    assert AutomaticResearchPlan.model_validate_json(after.model_dump_json()) == after


def test_same_large_review_passes_only_the_explicit_extended_policy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    case = setup(monkeypatch, fault="review_bytes", expanded=True)
    original = case.sample.value.to_bytes()
    artifact = case.run()
    sizes = [len(row["input"].encode()) for row in case.transport.requests]
    assert len(case.transport.requests) == 2
    assert 524288 < sizes[1] <= C_REVIEW_BYTES
    assert artifact.records == case.sample.value.artifact.records
    assert len(artifact.records) == 23
    assert len(artifact.draft.events) == len(artifact.review.decisions) == 20
    assert case.ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert case.ledger.spent == 122_840_000
    for index, request in enumerate(case.transport.requests):
        assert (
            fingerprint(json.loads(request["input"]))
            == artifact.roles[index].input_sha256
        )
        assert request["truncation"] == "disabled"
        assert request["max_output_tokens"] == (4096, 6144)[index]
        assert len(json.dumps(request, ensure_ascii=False).encode()) < C_WIRE_BYTES
    assert original == case.sample.value.to_bytes()
    (tmp_path / "expanded-metering.json").write_text(
        json.dumps({"input_bytes": sizes, "synthetic_spend": case.ledger.spent}),
        encoding="utf-8",
    )


def test_expanded_large_result_keeps_creation_seal_and_owned_reopen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original_policy = web_policy

    def selected(**kwargs: Any) -> UniformResearchPolicy:
        return extend(original_policy(**kwargs))

    monkeypatch.setattr(search, "web_policy", selected)
    metrics: dict[str, Any] = {}
    large_input(monkeypatch, metrics, summary=1600)
    sample = fixture()
    raw = sample.value.to_bytes()
    path = tmp_path / "expanded-saved-event.json"
    path.write_bytes(raw)
    assert SavedEventOutcome.model_validate_json(path.read_bytes()) == sample.value
    assert metrics["calls"] == 2 and metrics["records"] == 23
    assert metrics["input_bytes"][1] > 524288
    assert sample.read() == sample.value
    before = sample.evidence.completion.attempt.model_dump_json()
    assert sample.value.validate_creation(sample.evidence)
    assert sample.evidence.completion.attempt.model_dump_json() == before
    assert not sample.evidence.completion.attempt.successful_report
    metrics["saved_bytes"] = len(raw)
    metrics["scope"] = (
        "synthetic creation/read; native persistence and live quality separate"
    )
    (tmp_path / "expanded-save.json").write_text(json.dumps(metrics), encoding="utf-8")
