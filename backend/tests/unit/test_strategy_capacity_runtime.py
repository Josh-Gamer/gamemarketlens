"""C envelopes through actual request construction with entirely synthetic I/O.

The large semantic output deliberately stresses retained proofs. Synthetic usage
is not a tokenizer measurement, a real model quality result or SQL acceptance.
"""

from __future__ import annotations

import json
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import (
    LUNA_MAX_INPUT,
    LUNA_MODEL,
    LUNA_PRICING,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_REVIEW_BYTES,
    C_SAVED_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
    LEGACY_SAVED_BYTES,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.research_reports.strategy_semantic_units import DraftSynthesis
from game_market_intel.research_reports.strategy_versions import (
    parse_saved,
    validate_saved_protocol,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_strategy_capacity_candidates import material, proposed_draft
    from test_strategy_core import NOW, bundle
    from test_strategy_provider import OWNER, Ledger, Transport, plan
    from test_strategy_semantic_generation import SemanticResponses
else:
    from tests.unit.test_strategy_capacity_candidates import material, proposed_draft
    from tests.unit.test_strategy_core import NOW, bundle
    from tests.unit.test_strategy_provider import OWNER, Ledger, Transport, plan
    from tests.unit.test_strategy_semantic_generation import SemanticResponses


def expanded_plan() -> StrategyPlan:
    original = plan().model_dump()
    original.update(
        version="strategic-plan-v4",
        deadline_seconds=270,
        synthesis_input_bytes=C_SYNTHESIS_BYTES,
        review_input_bytes=C_REVIEW_BYTES,
    )
    original["cost"].update(
        version=C_SYNTHETIC_COST_VERSION, request_bytes=C_WIRE_BYTES
    )
    return StrategyPlan.model_validate(original)


class LargeResponses(SemanticResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        if kwargs["text_format"] is DraftSynthesis:
            self.calls.append(kwargs)
            return SimpleNamespace(
                output_parsed=proposed_draft(
                    json.loads(kwargs["input"]), mode="numeric"
                )
            )
        return super().parse(**kwargs)


def bounded(
    policy: StrategyPlan,
) -> tuple[StrategyCostClient, Transport, Ledger]:
    ledger = Ledger()
    transport = Transport(ledger)
    transport.fake = LargeResponses()
    client = StrategyCostClient(
        cast(OpenAIClient, transport),
        ledger,
        ResearchCostOperation(UUID(int=559), OWNER, policy.cost),
        policy,
        check=lambda: policy.require_current(OWNER, NOW),
    )
    return client, transport, ledger


def test_large_c_generation_reopens_all_proofs_with_two_metered_calls(
    monkeypatch: pytest.MonkeyPatch, record_property: Any
) -> None:
    source = material(monkeypatch, 6)
    policy = expanded_plan()
    client, transport, ledger = bounded(policy)
    saved = generate_strategy(
        source,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=559),
        clock=lambda: source.scope.as_of,
        check=lambda: None,
        semantic=True,
        plan=policy,
    )
    payload = saved.model_dump_json().encode()
    assert LEGACY_SAVED_BYTES < len(payload) < C_SAVED_BYTES
    assert len(saved.artifact.accepted) == 16 and not saved.artifact.partial
    assert parse_saved(payload) == saved
    captured = StoredStrategyPayload.capture(payload)
    assert captured.commercial and captured.competition
    assert captured.selected == UUID(int=559)
    captured.require_sources(source, source.news, source.commercial)
    validate_saved_protocol(saved, policy)
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert ledger.events == [
        "dispatch:extraction",
        "create:extraction",
        "settle:extraction",
        "dispatch:synthesis",
        "create:synthesis",
        "settle:synthesis",
    ]
    sizes = [
        len(json.dumps(request, ensure_ascii=True).encode())
        for request in transport.requests
    ]
    assert all(LEGACY_SAVED_BYTES < size < C_WIRE_BYTES for size in sizes)
    for request in transport.requests:
        assert request["truncation"] == "disabled"
        assert request["max_output_tokens"] == 512
        assert request["tools"] == [] and request["tool_choice"] == "none"
    record_property(
        "c_capacity_generated",
        json.dumps(
            {
                "request_bytes": sizes,
                "saved_bytes": len(payload),
                "validated_findings": len(saved.artifact.accepted),
                "synthetic_calls": len(transport.requests),
                "synthetic_spent": ledger.spent,
            }
        ),
    )
    corrupted = json.loads(payload)
    corrupted["analysis_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        parse_saved(json.dumps(corrupted).encode())
    with pytest.raises(ResearchCostUnavailable):
        captured.require_sources(source, source.news, None)
    old = StrategyPlan.model_validate(
        {
            **plan().model_dump(),
            "version": "strategic-plan-v3",
            "deadline_seconds": 270,
        }
    )
    old_client, old_transport, old_ledger = bounded(old)
    with pytest.raises(ValueError, match="input exceeds"):
        generate_strategy(
            source,
            client=old_client,
            model=old.cost.model,
            run_id=UUID(int=559),
            clock=lambda: source.scope.as_of,
            check=lambda: None,
            semantic=True,
            plan=old,
        )
    assert old_transport.requests == [] and old_ledger.spent == 0
    # The facade also rejects the full wire before dispatch, independently of
    # the generator's UTF-8 input bound. Remove correlation only in this double.
    oversized = {
        key: value for key, value in transport.requests[0].items() if key != "metadata"
    }
    oversized["input"] = "x" * C_WIRE_BYTES
    with pytest.raises(ResearchCostUnavailable):
        policy.cost.check_request("extraction", oversized)


@pytest.mark.parametrize(
    "version",
    [
        "saved_strategic_research_v1",
        "saved_strategic_research_v2",
        "saved_strategic_research_v3",
        "saved_strategic_research_v4",
        "unknown",
    ],
)
def test_legacy_and_unknown_saved_versions_keep_their_limit(version: str) -> None:
    payload = json.dumps(
        {
            "schema_version": version,
            "padding": "x" * LEGACY_SAVED_BYTES,
        }
    ).encode()
    with pytest.raises(ValueError, match="saved byte boundary"):
        parse_saved(payload)
    with pytest.raises(ResearchCostUnavailable):
        StoredStrategyPayload.capture(payload)


def test_global_saved_bound_precedes_json_decoding() -> None:
    payload = b"x" * (C_SAVED_BYTES + 1)
    with pytest.raises(ValueError, match="outside the byte boundary"):
        parse_saved(payload)
    with pytest.raises(ResearchCostUnavailable):
        StoredStrategyPayload.capture(payload)


@pytest.mark.parametrize(
    "change",
    [
        {"version": "strategic-plan-v3"},
        {"synthesis_input_bytes": 262144},
        {"review_input_bytes": 524288},
        {"deadline_seconds": 120},
    ],
)
def test_mixed_plan_envelopes_are_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        StrategyPlan.model_validate({**expanded_plan().model_dump(), **change})


@pytest.mark.parametrize(
    "change",
    [
        {"version": "strategic-core-synthetic-v1"},
        {"request_bytes": C_WIRE_BYTES - 1},
    ],
)
def test_cost_version_and_full_wire_must_match(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        ResearchCostPolicy.model_validate(
            {
                **expanded_plan().cost.model_dump(),
                **change,
            }
        )


def test_real_cost_reservation_and_call_count_are_unchanged() -> None:
    data = expanded_plan().model_dump()
    data["cost"].update(
        version=C_COST_VERSION,
        model=LUNA_MODEL,
        synthetic=False,
        bound_method="responses-max-input-v1",
        input_ceiling=LUNA_MAX_INPUT,
        settlement=LUNA_PRICING,
        input_rate=250,
        cached_input_rate=20,
        output_rate=750,
        extraction_output=16384,
        synthesis_output=8192,
    )
    for grant in data["source_grants"]:
        grant["synthetic"] = False
    current = StrategyPlan.model_validate(data)
    data.update(
        version="strategic-plan-v3",
        synthesis_input_bytes=262144,
        review_input_bytes=524288,
    )
    data["cost"].update(version="strategic-core-gpt6-v2", request_bytes=1048576)
    old = StrategyPlan.model_validate(data)
    assert current.reservation_usd_nano == old.reservation_usd_nano == 479_432_000
    assert current.cost.stages == old.cost.stages == ("extraction", "synthesis")
    assert current.model_calls == old.model_calls == 2


@pytest.mark.parametrize(
    "failure", ["wrong_graph", "wrong_model", "wrong_protocol", "expired"]
)
def test_plan_guards_fail_before_model_dispatch(failure: str) -> None:
    policy = expanded_plan()
    client, transport, ledger = bounded(policy)
    with pytest.raises(ValueError):
        generate_strategy(
            bundle(),
            client=client,
            model="different" if failure == "wrong_model" else policy.cost.model,
            run_id=UUID(int=559),
            clock=lambda: NOW + timedelta(hours=2) if failure == "expired" else NOW,
            check=lambda: None,
            semantic=failure != "wrong_protocol",
            plan=policy,
        )
    assert transport.requests == [] and ledger.events == [] and ledger.spent == 0
