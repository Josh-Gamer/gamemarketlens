"""Finite C inventory and response binding; not a runtime admission grant.

The unified product owner must derive and persist this plan, reserve its added
stages in the same product request, and verify current identity/permission. This
module cannot extend an existing A/B product lease or authorize a new source.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.cost_provider import MODEL_OPERATION_SECONDS
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    QUEUE_WAIT_SECONDS,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.providers.openai_provider import _load_prompt
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import (
    NEWS_BYTES,
    NEWS_ITEMS,
    SteamNewsRequest,
)
from game_market_intel.sources.steam_news_source import NEWS_SECONDS


class PlannedNewsSource(Closed):
    """Exact request plus independently resolved identity and feed-use scope.

    Feed names scope an already reviewed permission, not proof of authorship or
    first-party status. An API key, provider flag or matching name grants nothing.
    The durable owner must bind identity_sha256 to actual admitted source evidence.
    """

    request: SteamNewsRequest
    identity_sha256: Hash
    permission: CollectionPermission
    feed_names: tuple[str, ...] = Field(min_length=1, max_length=20)
    source_charge: Literal["explicitly-included-no-incremental-charge"]

    @model_validator(mode="after")
    def exact_feeds(self) -> Self:
        if (
            len(set(self.feed_names)) != len(self.feed_names)
            or any(not name.strip() or len(name) > 160 for name in self.feed_names)
            or self.permission.model_metrics
        ):
            raise ValueError("News feed permission is ambiguous or outside text scope.")
        return self


class NewsExecutionPlan(Closed):
    """A request-level maximum inventory, frozen before any C dispatch.

    Two logical news roles share one metered operation and one product attempt.
    Failed or empty source results do not require model dispatch; unused stages
    must be released by the durable owner. No source call is retried/replaced.
    The total twenty-excerpt ceiling matches the current role input contract;
    broadening that contract requires a newly reviewed plan and budget.
    """

    version: Literal["news-execution-plan-v1"] = "news-execution-plan-v1"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    parent_execution_sha256: Hash
    policy_sha256: Hash
    authorization_reference: str = Field(min_length=1, max_length=160)
    created_at: datetime
    product_deadline_at: datetime
    sources: tuple[PlannedNewsSource, ...] = Field(min_length=1, max_length=6)
    cost: ResearchCostPolicy
    _utc = field_validator("created_at", "product_deadline_at")(utc)

    @model_validator(mode="after")
    def exact_inventory(self) -> Self:
        self.context
        self.cost.check_execution()
        if (
            self.cost.translation_output is not None
            or sum(row.request.count for row in self.sources) > NEWS_ITEMS
            or len({row.request.subject_id for row in self.sources})
            != len(self.sources)
            or len({row.request.steam_app_id for row in self.sources})
            != len(self.sources)
            or self.deadline_at > self.product_deadline_at
            or any(
                row.request.window_end != self.created_at
                or row.permission.synthetic != self.cost.synthetic
                or (
                    row.permission.expires_at is not None
                    and row.permission.expires_at < self.deadline_at
                )
                or (
                    row.permission.retention_until is not None
                    and row.permission.retention_until <= self.deadline_at
                )
                for row in self.sources
            )
        ):
            raise ValueError("News inventory exceeds its exact execution scope.")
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
    def source_calls(self) -> int:
        return len(self.sources)

    @property
    def maximum_response_bytes(self) -> int:
        return self.source_calls * NEWS_BYTES

    @property
    def model_calls(self) -> int:
        return 2

    @property
    def reservation_usd_nano(self) -> int:
        return self.cost.reserve("extraction") + self.cost.reserve("synthesis")

    @property
    def collection_seconds(self) -> int:
        # A queued source turn precedes the transport's own eight-second budget.
        # Serial admission is the conservative bound, not measured latency.
        return math.ceil(self.source_calls * (SOURCE_WAIT_SECONDS + NEWS_SECONDS))

    @property
    def model_wait_seconds(self) -> int:
        return math.ceil(
            QUEUE_WAIT_SECONDS + MODEL_OPERATION_SECONDS + COMPLETION_SECONDS
        )

    @property
    def deadline_at(self) -> datetime:
        return self.created_at + timedelta(
            seconds=self.collection_seconds + self.model_wait_seconds
        )

    def require_current(
        self,
        context: ProductExecutionContext,
        *,
        policy_sha256: str,
        parent_execution_sha256: str,
        authorization: BusinessSessionAuthorization | None,
        now: datetime,
    ) -> None:
        utc(now)
        if (
            context != self.context
            or policy_sha256 != self.policy_sha256
            or parent_execution_sha256 != self.parent_execution_sha256
            or not self.created_at <= now < self.deadline_at
        ):
            raise ValueError("News execution differs from current product authority.")
        if (
            authorization is None
            or authorization.owner != self.owner_user_id
            or authorization.admission_deadline < self.deadline_at
        ):
            raise SessionAuthorizationRequired()

    def require_model_wait(self, now: datetime) -> None:
        utc(now)
        if (
            now < self.created_at
            or (self.deadline_at - now).total_seconds() < self.model_wait_seconds
        ):
            raise ValueError("Insufficient news queue, model and completion budget.")

    def model_binding(
        self,
        operation_id: UUID,
        records: tuple[RetainedNewsExcerpt, ...],
        *,
        now: datetime,
    ) -> NewsModelBinding:
        """Freeze exact permitted input after a queue claim, before model dispatch.

        Current account/policy checks and the durable plan/fee transaction are
        separate mandatory runtime duties; this calculation performs neither.
        """
        utc(now)
        if (
            not self.created_at <= now < self.deadline_at
            or (self.deadline_at - now).total_seconds()
            < MODEL_OPERATION_SECONDS + COMPLETION_SECONDS
            or not 1 <= len(records) <= NEWS_ITEMS
            or len({(row.request.subject_id, row.item.gid) for row in records})
            != len(records)
            or not any(row.use.model_text for row in records)
        ):
            raise ValueError(
                "News model input or remaining execution budget is invalid."
            )
        by_subject = {row.request.subject_id: row for row in self.sources}
        counts: dict[str, int] = {}
        responses: dict[str, tuple[str, datetime]] = {}
        for row in records:
            source = by_subject.get(row.request.subject_id)
            row.require_retained(str(self.owner_user_id), now)
            if source is None:
                raise ValueError("News evidence is outside the planned subjects.")
            use, permission = row.use, source.permission
            response = (row.response_sha256, row.retrieved_at)
            expected = responses.setdefault(row.request.subject_id, response)
            counts[row.request.subject_id] = counts.get(row.request.subject_id, 0) + 1
            if (
                row.request != source.request
                or response != expected
                or use.product_request_id != str(self.attempt_id)
                or use.synthetic != self.cost.synthetic
                or use.authorization_reference != permission.authorization_reference
                or use.retention_until != permission.retention_until
                or row.item.feed_name not in source.feed_names
                or not self.created_at <= row.retrieved_at <= now
                or counts[row.request.subject_id] > source.request.count
                or (use.model_text and not permission.model_text)
                or (use.display and not permission.display)
                or (use.export and not permission.export)
            ):
                raise ValueError("News evidence expands the frozen source permission.")
        ordered = sorted(records, key=lambda row: row.sha256)
        return NewsModelBinding(
            owner_user_id=self.owner_user_id,
            attempt_id=self.attempt_id,
            request_sha256=self.request_sha256,
            operation_id=operation_id,
            execution_sha256=self.sha256,
            authorization_reference=self.authorization_reference,
            created_at=now,
            deadline_at=now + timedelta(seconds=MODEL_OPERATION_SECONDS),
            records_sha256=fingerprint(
                [row.model_dump(mode="json") for row in ordered]
            ),
            research_prompt_sha256=hashlib.sha256(
                _load_prompt("news_events_v1.txt").encode()
            ).hexdigest(),
            review_prompt_sha256=hashlib.sha256(
                _load_prompt("news_review_v1.txt").encode()
            ).hexdigest(),
            cost=self.cost,
        )
