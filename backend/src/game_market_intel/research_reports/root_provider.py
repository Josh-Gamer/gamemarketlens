"""Root roles share the original running permit clock; usage settles first."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel

from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.cost_provider import (
    MODEL_DISPATCH_MINIMUM_SECONDS,
    MODEL_POLL_SECONDS,
    CostBoundOpenAIClient,
    ModelCostAdmission,
    ModelResponseWaitLimits,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.joint_synthesis import (
    JointExtractionContent,
    JointSynthesisContent,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
)
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_AFTER_SYNTHESIS_SECONDS,
    ROOT_EXTRACTION_SECONDS,
    ROOT_OPERATION_SECONDS,
    ROOT_SYNTHESIS_HEADROOM_SECONDS,
    ROOT_SYNTHESIS_SECONDS,
    RootExecutionWindow,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class RootCostClient(CostBoundOpenAIClient):
    """Only a verified reservation may select longer root waits.

    The service binds its existing cancellation guard once, before any model
    work. Recreating an adapter never renews the original running permit clock.
    """

    def __init__(
        self,
        client: OpenAIClient,
        admission: ModelCostAdmission,
        operation: ResearchCostOperation,
        *,
        on_settlement: Callable[[CostStage, dict[str, Any], int], None] | None = None,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> None:
        if operation.root_window is None:
            raise ResearchCostUnavailable()
        self.window = operation.root_window
        self._check: Callable[[], None] | None = None
        self._next_role = 0
        self.last_boundary = "before_extraction"
        now = datetime.now(UTC)
        if now < self.window.started_at:
            raise ResearchCostUnavailable()
        remaining = (self.window.deadline_at - now).total_seconds()
        super().__init__(
            client,
            admission,
            operation,
            on_settlement=on_settlement,
            on_response=on_response,
            execution_deadline=time.monotonic() + remaining,
        )

    def bind_execution(
        self, window: RootExecutionWindow, check: Callable[[], None]
    ) -> None:
        if window != self.window or self._check is not None or not callable(check):
            raise ResearchCostUnavailable()
        self._check = check
        self._check_observation()

    @property
    def _operation_seconds(self) -> float:
        return ROOT_OPERATION_SECONDS

    def _response_wait_limits(self, stage: CostStage) -> ModelResponseWaitLimits:
        if stage == "extraction":
            observation = ROOT_EXTRACTION_SECONDS
            protected = ROOT_SYNTHESIS_HEADROOM_SECONDS
            minimum = MODEL_DISPATCH_MINIMUM_SECONDS + protected
        elif stage == "synthesis":
            observation = ROOT_SYNTHESIS_SECONDS
            protected = ROOT_AFTER_SYNTHESIS_SECONDS
            minimum = observation + protected
        else:
            raise ResearchCostUnavailable()
        return ModelResponseWaitLimits(
            observation_seconds=observation,
            protected_after_seconds=protected,
            minimum_dispatch_seconds=minimum,
            maximum_polls=int(observation / MODEL_POLL_SECONDS) + 15,
        )

    def _check_observation(self) -> None:
        if self._check is None or time.monotonic() >= self._deadline:
            raise ResearchCostUnavailable()
        self._check()

    def _parse_settled_result(
        self, raw: dict[str, Any], text_format: type[BaseModel]
    ) -> OpenAIParsedResponse:
        # Cancellation must not erase usage already returned by the provider.
        self._check_observation()
        role = self._stage(text_format)
        self.last_boundary = f"{role}_schema_validation"
        result = super()._parse_settled_result(raw, text_format)
        self.last_boundary = f"{role}_schema_accepted"
        return result

    def _parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse:
        self._check_observation()
        formats = (JointExtractionContent, JointSynthesisContent)
        if self._next_role >= len(formats) or not issubclass(
            text_format, formats[self._next_role]
        ):
            raise ResearchCostUnavailable()
        self._next_role += 1
        self.last_boundary = f"{self._stage(text_format)}_requested"
        return super()._parse(
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
