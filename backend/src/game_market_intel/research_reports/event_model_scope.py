"""Fixed C model clock and custody seals, never a dispatch permission.

The durable admission owner must reconstruct this scope from the original
checkpoint and owned source journals. A caller-built hash cannot admit a model,
renew a phase, settle a supplier charge or replace account/session checks.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.cost_provider import MODEL_OPERATION_SECONDS
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed


class EventModelScope(Closed):
    """Keep model queue/processing within the already budgeted mixed C phase."""

    version: Literal["event-model-scope-v1"] = "event-model-scope-v1"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    parent_execution_sha256: Hash
    checkpoint_sha256: Hash
    news_binding_sha256: Hash
    news_collection_sha256: Hash
    web_collection_sha256: tuple[Hash, ...] = Field(max_length=2)
    phase_started_at: datetime
    phase_deadline_at: datetime
    _utc = field_validator("phase_started_at", "phase_deadline_at")(utc)

    @model_validator(mode="after")
    def finite_scope(self) -> Self:
        self.context
        if (
            self.phase_started_at >= self.phase_deadline_at
            or tuple(sorted(set(self.web_collection_sha256)))
            != self.web_collection_sha256
        ):
            raise ValueError("Event model scope has an invalid clock or custody.")
        return self

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.owner_user_id, self.attempt_id, self.request_sha256
        )

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    def require_model_wait(self, now: datetime) -> None:
        """Check queue headroom without acquiring a model permit."""
        # The budget module consumes daily accounting, which embeds this scope.
        from game_market_intel.research_reports.execution_wait_budget import (
            COMPLETION_SECONDS,
            QUEUE_WAIT_SECONDS,
        )

        utc(now)
        required = QUEUE_WAIT_SECONDS + MODEL_OPERATION_SECONDS + COMPLETION_SECONDS
        if (
            now < self.phase_started_at
            or (self.phase_deadline_at - now).total_seconds() < required
        ):
            raise ValueError("Insufficient event queue, model and completion budget.")

    def require_model_interval(
        self, created_at: datetime, deadline_at: datetime
    ) -> None:
        """Check the bound model interval and original completion headroom."""
        from game_market_intel.research_reports.execution_wait_budget import (
            COMPLETION_SECONDS,
        )

        utc(created_at)
        utc(deadline_at)
        if (
            created_at < self.phase_started_at
            or not 0
            < (deadline_at - created_at).total_seconds()
            <= MODEL_OPERATION_SECONDS
            or deadline_at + timedelta(seconds=COMPLETION_SECONDS)
            > self.phase_deadline_at
        ):
            raise ValueError("Event model interval exceeds the original C phase.")
