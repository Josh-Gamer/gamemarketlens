"""Complete original-source fixture through both accounted structured roles."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast
from uuid import UUID

from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.research_reports.strategy_presentation import present_strategy
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.strategy_fixtures import originals, request_for
from tools.verification.strategy_wire import Wire

if TYPE_CHECKING:
    from test_strategy_inputs import grants
    from test_strategy_provider import OWNER, Ledger, plan
else:
    from tests.unit.test_strategy_inputs import grants
    from tests.unit.test_strategy_provider import OWNER, Ledger, plan


def test_complete_source_fixture_wire_and_review() -> None:
    now = datetime(2026, 10, 5, 23, tzinfo=UTC)
    raw = originals(now)
    request = request_for(raw, now)
    bundle = build_bundle(
        request,
        {row.report_id: content for row, content in zip(request.selections, raw)},
        grants(),
        now=now,
    )
    policy, ledger, wire = plan(), Ledger(), Wire()
    bounded = StrategyCostClient(
        cast(OpenAIClient, wire),
        ledger,
        ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
        policy,
        check=lambda: None,
    )
    saved = generate_strategy(
        bundle,
        client=bounded,
        model=policy.cost.model,
        run_id=UUID(int=152),
        clock=lambda: now,
        check=lambda: None,
    )
    reader = present_strategy(saved)
    assert len(reader.findings) == 2 and reader.excluded_findings == 1
    assert reader.findings[1].finding.kind == "recommendation"
    assert reader.findings[1].finding.stop_condition is not None
    assert len(reader.figures) == 2
    assert ledger.spent == 880 and len(wire.requests) == 2
    assert "unsupported" not in reader.executive_finding_ids
