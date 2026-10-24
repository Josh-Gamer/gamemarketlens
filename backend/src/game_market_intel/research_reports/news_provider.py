"""Request-bound C role transport; durable C admission remains a product owner."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal, Protocol, Self, runtime_checkable
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import (
    MODEL_OPERATION_SECONDS,
    CostBoundOpenAIClient,
    ModelCostAdmission,
    ProductCostAdmission,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.news_agents import (
    NEWS_EVENT_INPUT_BYTES,
    NEWS_REVIEW_INPUT_BYTES,
)
from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsEventReview,
    event_review_input,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
    _load_prompt,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS

if TYPE_CHECKING:
    from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class NewsModelBinding(Closed):
    """Frozen request/fee/evidence identity, not a credential or live approval.

    A production C admission owner must persist this complete digest before any
    dispatch and verify it in its product transaction. Existing A/B admission
    cannot substitute for that owner. Cost-policy fields describe fee arithmetic,
    not permission to use a news source or add stages to a daily request.
    """

    version: Literal["news-model-binding-v1"] = "news-model-binding-v1"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    operation_id: UUID
    execution_sha256: Hash
    authorization_reference: str = Field(min_length=1, max_length=160)
    created_at: datetime
    deadline_at: datetime
    records_sha256: Hash
    research_prompt_sha256: Hash
    review_prompt_sha256: Hash
    cost: ResearchCostPolicy
    _utc = field_validator("created_at", "deadline_at")(utc)

    @model_validator(mode="after")
    def finite_binding(self) -> Self:
        self.context
        seconds = (self.deadline_at - self.created_at).total_seconds()
        if (
            not self.operation_id.int
            or not 0 < seconds <= MODEL_OPERATION_SECONDS
            or self.cost.translation_output is not None
        ):
            raise ValueError("News model binding has an invalid finite scope.")
        self.cost.check_execution()
        return self

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.owner_user_id, self.attempt_id, self.request_sha256
        )

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def reservation_usd_nano(self) -> int:
        return self.cost.reserve("extraction") + self.cost.reserve("synthesis")


@runtime_checkable
class NewsCostAdmission(ModelCostAdmission, ProductCostAdmission, Protocol):
    def require_news(self, binding: NewsModelBinding) -> None:
        """Verify the exact durable C binding and current authority; no fallback."""
        ...


class NewsResultInvalid(ResearchCostUnavailable):
    """Completed news output was rejected after its known usage was settled."""


class NewsCostClient(CostBoundOpenAIClient):
    """Reuse no-retry accounting, with exact inputs and separate C admission.

    Legacy extraction/synthesis names only index the two fee amounts. The C
    admission transaction must bind their logical news roles to this operation,
    the same product request and its daily reservation. No runtime constructs
    this adapter yet; unit ledgers are not durable admission evidence.
    """

    def __init__(
        self,
        client: OpenAIClient,
        admission: NewsCostAdmission,
        operation: ResearchCostOperation,
        binding: NewsModelBinding,
        records: tuple[RetainedNewsExcerpt, ...],
        *,
        clock: Callable[[], datetime],
        check: Callable[[], None],
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        execution_deadline: float | None = None,
    ) -> None:
        binding = NewsModelBinding.model_validate_json(binding.model_dump_json())
        if (
            operation.owner != binding.owner_user_id
            or operation.operation_id != binding.operation_id
            or operation.product != binding.context
            or operation.policy != binding.cost
            or not isinstance(operation.execution, ProductModelExecutionRecorder)
            or not isinstance(admission, NewsCostAdmission)
            or not 1 <= len(records) <= NEWS_ITEMS
            or len({row.sha256 for row in records}) != len(records)
        ):
            raise ResearchCostUnavailable()
        self.binding, self._news_admission = binding, admission
        self._clock, self._check = clock, check
        self._records = tuple(
            sorted(
                (
                    RetainedNewsExcerpt.model_validate_json(row.model_dump_json())
                    for row in records
                ),
                key=lambda row: row.sha256,
            )
        )
        self._instructions = (
            _load_prompt("news_events_v1.txt"),
            _load_prompt("news_review_v1.txt"),
        )
        records_sha = fingerprint(
            [row.model_dump(mode="json") for row in self._records]
        )
        prompt_shas = tuple(
            hashlib.sha256(text.encode()).hexdigest() for text in self._instructions
        )
        if records_sha != binding.records_sha256 or prompt_shas != (
            binding.research_prompt_sha256,
            binding.review_prompt_sha256,
        ):
            raise ResearchCostUnavailable()
        self._draft: NewsEventDraft | None = None
        self._next_role = 0
        self._current()
        remaining = (binding.deadline_at - clock()).total_seconds()
        deadline = time.monotonic() + remaining
        super().__init__(
            client,
            admission,
            operation,
            on_response=on_response,
            execution_deadline=min(deadline, execution_deadline)
            if execution_deadline is not None
            else deadline,
        )

    def _current(self) -> None:
        self._check()
        now = utc(self._clock())
        if not self.binding.created_at <= now < self.binding.deadline_at:
            raise ResearchCostUnavailable()
        for row in self._records:
            row.require_retained(str(self.binding.owner_user_id), now)
        self._news_admission.require_news(self.binding)

    def _input(self) -> dict[str, object]:
        if self._next_role == 0:
            value = build_event_input(
                self._records,
                owner_user_id=str(self.binding.owner_user_id),
                product_request_id=str(self.binding.attempt_id),
                synthetic=self.binding.cost.synthetic,
                now=self._clock(),
            )
            if not value["records"]:
                raise ResearchCostUnavailable()
            return value
        if self._draft is None:
            raise ResearchCostUnavailable()
        return event_review_input(
            self._records,
            self._draft,
            owner_user_id=str(self.binding.owner_user_id),
            product_request_id=str(self.binding.attempt_id),
            synthetic=self.binding.cost.synthetic,
            now=self._clock(),
        )

    def _parse_settled_result(
        self, raw: dict[str, Any], text_format: type[BaseModel]
    ) -> OpenAIParsedResponse:
        try:
            parsed = super()._parse_settled_result(raw, text_format)
        except ResearchCostUncertain:
            raise NewsResultInvalid() from None
        if not isinstance(parsed.output_parsed, text_format):
            raise NewsResultInvalid()
        return parsed

    def _stage(self, text_format: type[BaseModel]) -> CostStage:
        if text_format is NewsEventDraft:
            return "extraction"
        if text_format is NewsEventReview:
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
        self._current()
        if self.failure is not None or self._next_role >= 2:
            raise ResearchCostUnavailable()
        index = self._next_role
        expected = (NewsEventDraft, NewsEventReview)[index]
        maximum = (NEWS_EVENT_INPUT_BYTES, NEWS_REVIEW_INPUT_BYTES)[index]
        if (
            text_format is not expected
            or instructions != self._instructions[index]
            or len(input.encode("utf-8")) > maximum
            or input
            != json.dumps(self._input(), ensure_ascii=False, separators=(",", ":"))
        ):
            raise ResearchCostUnavailable()
        # Consume this local permit before transport. Failure never replays it.
        self._next_role += 1
        parsed = super().parse(
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
        self._current()
        if index == 0:
            if not isinstance(parsed.output_parsed, NewsEventDraft):
                raise NewsResultInvalid()
            self._draft = parsed.output_parsed
        return parsed
