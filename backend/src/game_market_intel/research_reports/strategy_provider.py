"""Strategic roles use the existing no-retry, settle-before-parse transport."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ModelCostAdmission,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
)
from game_market_intel.research_reports.strategy_contract import (
    StrategyReviewContent,
    StrategySynthesisContent,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class StrategyResultInvalid(ResearchCostUnavailable):
    """Completed strategic output was rejected after its usage was settled."""


class StrategyCostClient(CostBoundOpenAIClient):
    """New plan and ledger own permission; legacy stage names index cost math.

    extraction -> strategy_synthesizer; synthesis -> evidence_reviewer.
    No legacy research operation grants strategic authority. The strategic
    service supplies its own durable admission bound to the complete new plan.
    """

    def __init__(
        self,
        client: OpenAIClient,
        admission: ModelCostAdmission,
        operation: ResearchCostOperation,
        plan: StrategyPlan,
        *,
        check: Callable[[], None],
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        execution_deadline: float | None = None,
    ) -> None:
        if operation.owner != plan.owner_user_id or operation.policy != plan.cost:
            raise ResearchCostUnavailable()
        self.plan, self._check = plan, check
        self._next_role = 0
        deadline = time.monotonic() + plan.deadline_seconds
        super().__init__(
            client,
            admission,
            operation,
            on_response=on_response,
            execution_deadline=min(deadline, execution_deadline)
            if execution_deadline is not None
            else deadline,
        )

    def _parse_settled_result(
        self, raw: dict[str, Any], text_format: type[BaseModel]
    ) -> OpenAIParsedResponse:
        try:
            parsed = super()._parse_settled_result(raw, text_format)
        except ResearchCostUncertain:
            # Only the completed/settled parsing boundary is reclassified.
            # Transport, usage, settlement and incomplete status stay uncertain.
            raise StrategyResultInvalid() from None
        if not isinstance(parsed.output_parsed, text_format):
            raise StrategyResultInvalid()
        return parsed

    @property
    def _formats(self) -> tuple[type[BaseModel], type[BaseModel]]:
        if self.plan.version == "strategic-plan-v3":
            return DraftSynthesis, DraftReview
        return StrategySynthesisContent, StrategyReviewContent

    def _stage(self, text_format: type[BaseModel]) -> CostStage:
        if text_format is self._formats[0]:
            return "extraction"
        if text_format is self._formats[1]:
            return "synthesis"
        raise ResearchCostUnavailable()

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse:
        self._check()
        if self._next_role >= 2:
            raise ResearchCostUnavailable()
        expected = self._formats[self._next_role]
        maximum = (
            self.plan.synthesis_input_bytes,
            self.plan.review_input_bytes,
        )[self._next_role]
        if text_format is not expected or len(input.encode("utf-8")) > maximum:
            raise ResearchCostUnavailable()
        self._next_role += 1
        return super().parse(
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
