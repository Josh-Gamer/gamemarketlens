"""Request-bound C role transport; durable C admission remains a product owner."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import datetime, timedelta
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
from game_market_intel.research_reports.event_evidence import (
    EVENT_EXCERPT,
    MAX_EVENT_RECORDS,
    RetainedEventExcerpt,
    event_prompt_names,
    has_official_pages,
    require_event_inventory,
)
from game_market_intel.research_reports.event_model_scope import EventModelScope
from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.news_capacity import news_input_limits
from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsEventReview,
    NewsSemanticReview,
    event_review_input,
)
from game_market_intel.research_reports.official_web_evidence import (
    RetainedOfficialWebExcerpt,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIParsedResponse,
    _load_prompt,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class NewsModelBinding(Closed):
    """Frozen request/fee/evidence identity, not a credential or live approval.

    A production C admission owner must persist this complete digest before any
    dispatch and verify it in its product transaction. Existing A/B admission
    cannot substitute for that owner. Cost-policy fields describe fee arithmetic,
    not permission to use a news source or add stages to a daily request.
    """

    version: Literal[
        "news-model-binding-v1", "news-model-binding-v2", "news-model-binding-v3"
    ] = "news-model-binding-v1"
    subjects: tuple[EventSubject, ...] = Field(
        default=(), max_length=6, exclude_if=lambda value: not value
    )
    scope: EventModelScope | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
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
            or (self.version == "news-model-binding-v3") != bool(self.subjects)
        ):
            raise ValueError("News model binding has an invalid finite scope.")
        self.cost.check_execution()
        if self.version == "news-model-binding-v1":
            if self.scope is not None:
                raise ValueError("Legacy news binding cannot carry a mixed scope.")
        else:
            if (
                self.scope is None
                or self.scope.context != self.context
                or self.execution_sha256 != self.scope.sha256
            ):
                raise ValueError("Event model binding differs from its fixed scope.")
            self.scope.require_model_interval(self.created_at, self.deadline_at)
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


def bind_event_models(
    scope: EventModelScope,
    records: tuple[RetainedEventExcerpt, ...],
    *,
    operation_id: UUID,
    authorization_reference: str,
    cost: ResearchCostPolicy,
    now: datetime,
    subjects: tuple[EventSubject, ...] = (),
) -> NewsModelBinding:
    """Prepare exact mixed input after queue claim, without admitting dispatch.

    The SQL owner must independently recapture the original checkpoint, journals,
    current permissions and fees. This calculation cannot supply that authority.
    """
    scope = EventModelScope.model_validate_json(scope.model_dump_json())
    deadline = now + timedelta(seconds=MODEL_OPERATION_SECONDS)
    scope.require_model_interval(now, deadline)
    ordered = tuple(
        sorted(
            (EVENT_EXCERPT.validate_json(row.model_dump_json()) for row in records),
            key=lambda row: row.sha256,
        )
    )
    require_event_inventory(ordered)
    if not ordered or any(
        not row.use.model_text
        or (
            isinstance(row, RetainedOfficialWebExcerpt)
            and row.use.collection_sha256 not in scope.web_collection_sha256
        )
        for row in ordered
    ):
        raise ValueError("Event models require exact permitted source custody.")
    value = build_event_input(
        ordered,
        owner_user_id=str(scope.owner_user_id),
        product_request_id=str(scope.attempt_id),
        synthetic=cost.synthetic,
        now=now,
        subjects=subjects,
    )
    source_bytes = len(
        json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    if source_bytes > news_input_limits(cost)[0]:
        raise ValueError("Event model input exceeds its transport budget.")
    prompts = tuple(
        hashlib.sha256(_load_prompt(name).encode()).hexdigest()
        for name in event_prompt_names(ordered, semantic=bool(subjects))
    )
    return NewsModelBinding(
        version="news-model-binding-v3" if subjects else "news-model-binding-v2",
        subjects=subjects,
        scope=scope,
        owner_user_id=scope.owner_user_id,
        attempt_id=scope.attempt_id,
        request_sha256=scope.request_sha256,
        operation_id=operation_id,
        execution_sha256=scope.sha256,
        authorization_reference=authorization_reference,
        created_at=now,
        deadline_at=deadline,
        records_sha256=fingerprint([row.model_dump(mode="json") for row in ordered]),
        research_prompt_sha256=prompts[0],
        review_prompt_sha256=prompts[1],
        cost=cost,
    )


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
    the same product request and its daily reservation. Mixed webpage bindings
    still need the matching SQL admission successor; unit ledgers do not prove
    that gate.
    """

    def __init__(
        self,
        client: OpenAIClient,
        admission: NewsCostAdmission,
        operation: ResearchCostOperation,
        binding: NewsModelBinding,
        records: tuple[RetainedEventExcerpt, ...],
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
            or not 1 <= len(records) <= MAX_EVENT_RECORDS
            or (has_official_pages(records) and binding.scope is None)
            or len({row.sha256 for row in records}) != len(records)
        ):
            raise ResearchCostUnavailable()
        self.binding, self._news_admission = binding, admission
        self._clock, self._check = clock, check
        self._records = tuple(
            sorted(
                (EVENT_EXCERPT.validate_json(row.model_dump_json()) for row in records),
                key=lambda row: row.sha256,
            )
        )
        require_event_inventory(self._records)
        if binding.scope is not None and any(
            isinstance(row, RetainedOfficialWebExcerpt)
            and row.use.collection_sha256 not in binding.scope.web_collection_sha256
            for row in self._records
        ):
            raise ResearchCostUnavailable()
        self._instructions = tuple(
            _load_prompt(name)
            for name in event_prompt_names(
                self._records, semantic=bool(binding.subjects)
            )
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
                subjects=self.binding.subjects,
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
            subjects=self.binding.subjects,
        )

    _records_event_review = True

    def _parse_settled_result(
        self, raw: dict[str, Any], text_format: type[BaseModel]
    ) -> OpenAIParsedResponse:
        # A completed but unusable review is a different terminal outcome.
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
        if text_format in (NewsEventReview, NewsSemanticReview):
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
        review_format = NewsSemanticReview if self.binding.subjects else NewsEventReview
        expected = (NewsEventDraft, review_format)[index]
        maximum = news_input_limits(self.binding.cost)[index]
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
