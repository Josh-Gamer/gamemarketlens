"""Single review transport for a verified saved draft and a new paid operation."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol

from pydantic import BaseModel

from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    CostStage,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ModelCostAdmission,
    ProductCostAdmission,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
    ProductModelExecutionRecorder,
    bound_observation,
)
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.news_review import NewsSemanticReview
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
)
from game_market_intel.research_reports.saved_event_review_input import (
    SavedEventReviewGrant,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


def review_output_sha256(raw: dict[str, object]) -> str | None:
    """A malformed output still has a billable receipt, but cannot be published."""
    if raw.get("status") != "completed":
        return None
    output = raw.get("output")
    if not isinstance(output, list):
        return None
    messages = [v for v in output if isinstance(v, dict) and v.get("type") == "message"]
    if (
        len(messages) != 1
        or messages[0].get("role") != "assistant"
        or messages[0].get("status") != "completed"
    ):
        return None
    parts = messages[0].get("content")
    if not isinstance(parts, list) or len(parts) != 1 or not isinstance(parts[0], dict):
        return None
    value = parts[0].get("text")
    if parts[0].get("type") != "output_text" or not isinstance(value, str):
        return None
    try:
        return fingerprint(json.loads(value))
    except (ValueError, RecursionError, UnicodeError):
        return None


class SavedEventReviewAdmission(ProductCostAdmission, ModelCostAdmission, Protocol):
    def settle_review(
        self,
        operation: ResearchCostOperation,
        receipt: ModelExecutionObservation,
        billing: dict[str, object],
        output_sha256: str | None,
        amount: int,
    ) -> None: ...


class SavedEventReviewClient(CostBoundOpenAIClient):
    """Meter the granted semantic review and retain its own usage receipt."""

    def __init__(
        self,
        client: OpenAIClient,
        admission: SavedEventReviewAdmission,
        operation: ResearchCostOperation,
        prior: NewsModelBinding,
        grant: SavedEventReviewGrant,
        *,
        check: Callable[[], None],
        deadline: float,
        retrieved: tuple[ModelRequestBinding, dict[str, Any]] | None = None,
    ) -> None:
        policy = operation.policy
        if (
            not isinstance(admission, ProductCostAdmission)
            or not isinstance(operation.execution, ProductModelExecutionRecorder)
            or operation.owner != grant.owner_user_id
            or operation.operation_id != grant.operation_id
            or operation.product is None
            or operation.product.attempt_id == prior.attempt_id
            or operation.product.request_sha256 != grant.review_manifest_sha256
            or prior.owner_user_id != grant.owner_user_id
            or prior.attempt_id != grant.source_request_id
            or prior.operation_id == grant.operation_id
            or prior.sha256 != grant.prior_binding_sha256
            or prior.version != "news-model-binding-v3"
            or policy.model != LUNA_MODEL
            or policy.synthesis_output != 16_384
            or policy.reserve("synthesis") != 242_788_000
            or policy.model_dump(exclude={"synthesis_output"})
            != prior.cost.model_dump(exclude={"synthesis_output"})
        ):
            raise ResearchCostUnavailable()
        self._review_admission = admission
        self._prompt_sha256 = prior.review_prompt_sha256
        self._grant = grant
        self._check = check
        self._retrieved = retrieved
        self._used: bool = False
        super().__init__(client, admission, operation, execution_deadline=deadline)

    def _settle_response(self, stage: CostStage, amount: int, raw: object) -> None:
        operation = self._operation
        binding = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage=stage,
            model=operation.policy.model,
            request_sha256=self._grant.expected_request_sha256,
        )
        receipt = bound_observation(binding, raw)
        if receipt is None or not receipt.terminal or not isinstance(raw, dict):
            raise ResearchCostUnavailable()
        billing = {key: raw[key] for key in ("model", "service_tier", "usage")}
        self._review_admission.settle_review(
            operation, receipt, billing, review_output_sha256(raw), amount
        )

    def _stage(self, text_format: type[BaseModel]) -> CostStage:
        if text_format is not NewsSemanticReview:
            raise ResearchCostUnavailable()
        return "synthesis"

    def _check_observation(self) -> None:
        self._check()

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
        if (
            self._used
            or text_format is not NewsSemanticReview
            or hashlib.sha256(instructions.encode()).hexdigest() != self._prompt_sha256
            or hashlib.sha256(input.encode()).hexdigest()
            != self._grant.review_text_sha256
        ):
            raise ResearchCostUnavailable()
        # Consume the in-process permit before entering the durable dispatch guard.
        self._used = True
        retrieved = self._retrieved
        if retrieved is not None:
            binding, raw = retrieved
            observation = bound_observation(binding, raw)
            if (
                store is not False
                or model != self._operation.policy.model
                or binding.operation_id != self._grant.operation_id
                or binding.request_sha256 != self._grant.expected_request_sha256
                or binding.stage != "synthesis"
                or observation is None
                or not observation.terminal
            ):
                raise ResearchCostUnavailable()
            amount = self._operation.policy.usage_cost("synthesis", raw)
            if amount is None:
                raise ResearchCostUnavailable()
            self._settle_response("synthesis", amount, raw)
            if observation.status != "completed":
                raise ResearchCostUnavailable()
            return self._parse_settled_result(raw, text_format)
        return super().parse(
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
