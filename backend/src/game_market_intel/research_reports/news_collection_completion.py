"""Known C collection outcomes; no runtime authority or automatic fee recovery.

The durable owner must compare the complete persisted journal and current source
identity/permission before atomically accepting a receipt. These internal values
are never browser input. Missing or ambiguous dispatches cannot prove absence.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import ProductAttempt, VerifiedNewsAbsence
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
)
from game_market_intel.research_reports.collection_receipt import (
    ResponseCollectionState as CollectionState,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS, SteamNewsSnapshot

type OrdinaryNewsFailure = Literal[
    "news_timeout",
    "news_rate_limited",
    "news_unavailable",
    "news_upstream",
    "news_response_invalid",
]
type NewsTransportFailure = Literal["news_timeout", "news_upstream"]
type NewsQueueOmission = Literal["source_queue_busy", "source_wait_expired"]


class NewsProjectionOutcome(Closed):
    kind: Literal["projection"] = "projection"
    snapshot_sha256: Hash
    permitted_items: int = Field(ge=0, le=NEWS_ITEMS)


class NewsFailureOutcome(Closed):
    kind: Literal["ordinary_failure"] = "ordinary_failure"
    reason: OrdinaryNewsFailure


class NewsTransportOutcome(Closed):
    """No response received; the planned included price is independently known."""

    kind: Literal["transport_failure"] = "transport_failure"
    reason: NewsTransportFailure


class NewsQueueOutcome(Closed):
    kind: Literal["queue_omission"] = "queue_omission"
    reason: NewsQueueOmission


type NewsOutcome = (
    NewsProjectionOutcome | NewsFailureOutcome | NewsTransportOutcome | NewsQueueOutcome
)


class NewsCollectionReceipt(Closed):
    """Safe journal projection. Settlement alone does not prove evidence absence."""

    source_sha256: Hash
    state: CollectionState = "reserved"
    updated_at: datetime
    observation: CollectionObservation | None = None
    spent_usd_nano: Literal[0] | None = None
    outcome: NewsOutcome | None = None
    _utc = field_validator("updated_at")(utc)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        unobserved = isinstance(self.outcome, NewsTransportOutcome)
        if (
            (self.state in {"returned", "settled"} and not unobserved)
            != (self.observation is not None)
            or (unobserved and self.state != "settled")
            or (self.state == "settled") != (self.spent_usd_nano is not None)
            or (self.state == "released") != isinstance(self.outcome, NewsQueueOutcome)
            or (self.outcome is not None and self.state not in {"settled", "released"})
        ):
            raise ValueError("News accounting and completion states differ.")
        if isinstance(self.outcome, NewsProjectionOutcome) and (
            self.observation is None
            or self.observation.status_code != 200
            or not self.observation.body_complete
        ):
            raise ValueError(
                "A news projection requires a complete successful response."
            )
        if isinstance(self.outcome, NewsFailureOutcome):
            if self.observation is None or not _ordinary_response(
                self.outcome.reason, self.observation.status_code
            ):
                raise ValueError(
                    "A permission or request failure cannot become coverage loss."
                )
        return self

    def advance(
        self,
        state: CollectionState,
        now: datetime,
        *,
        observation: CollectionObservation | None = None,
    ) -> Self:
        allowed: dict[CollectionState, set[CollectionState]] = {
            "reserved": {"dispatched"},
            "dispatched": {"returned"},
            "returned": {"settled"},
            "settled": set(),
            "released": set(),
        }
        if state not in allowed[self.state] or (
            (state == "returned") != (observation is not None)
        ):
            raise ValueError("News transition is unavailable; no retry is implied.")
        return self._changed(
            now,
            state=state,
            observation=observation if state == "returned" else self.observation,
            spent_usd_nano=0 if state == "settled" else None,
        )

    def project(
        self,
        source: PlannedNewsSource,
        snapshot: SteamNewsSnapshot,
        now: datetime,
    ) -> Self:
        """Count every permitted projected item, never a caller-selected subset."""
        self._require_unclassified()
        observation = self.observation
        if (
            self.source_sha256 != fingerprint(source.model_dump(mode="json"))
            or snapshot.request != source.request
            or not source.request.window_end <= snapshot.retrieved_at <= now
            or observation is None
            or observation.status_code != 200
            or not observation.body_complete
            or observation.received_bytes != snapshot.response_bytes
        ):
            raise ValueError("News projection differs from its observed source call.")
        return self._changed(
            now,
            outcome=NewsProjectionOutcome(
                snapshot_sha256=fingerprint(snapshot.model_dump(mode="json")),
                permitted_items=sum(
                    source.permission.model_text and row.feed_name in source.feed_names
                    for row in snapshot.items
                ),
            ),
        )

    def fail(self, reason: OrdinaryNewsFailure, now: datetime) -> Self:
        self._require_unclassified()
        return self._changed(now, outcome=NewsFailureOutcome(reason=reason))

    def transport_failed(self, reason: NewsTransportFailure, now: datetime) -> Self:
        """Only the durable owner may acknowledge a known included-source charge.

        This consumes the dispatch; it does not invent a response, prove provider
        acceptance or refund the request. Unknown transaction commits never enter
        this transition. The owner must independently check the planned price.
        """
        if self.state != "dispatched" or self.outcome is not None:
            raise ValueError("Transport failure needs one acknowledged dispatch.")
        return self._changed(
            now,
            state="settled",
            spent_usd_nano=0,
            outcome=NewsTransportOutcome(reason=reason),
        )

    def release(self, reason: NewsQueueOmission, now: datetime) -> Self:
        if self.state != "reserved":
            raise ValueError("Only an undispatched news source can leave the queue.")
        return self._changed(
            now, state="released", outcome=NewsQueueOutcome(reason=reason)
        )

    def _require_unclassified(self) -> None:
        if self.state != "settled" or self.outcome is not None:
            raise ValueError(
                "News classification needs settled, unclassified accounting."
            )

    def _changed(self, now: datetime, **values: object) -> Self:
        utc(now)
        if now < self.updated_at:
            raise ValueError("News journal time cannot move backwards.")
        return self.model_validate({**self.model_dump(), **values, "updated_at": now})


def _ordinary_response(reason: OrdinaryNewsFailure, status: int) -> bool:
    if status in {400, 401, 403}:
        return False
    if reason == "news_rate_limited":
        return status == 429
    if reason == "news_unavailable":
        return status == 404
    if reason == "news_upstream":
        return status >= 500
    return reason in {"news_timeout", "news_response_invalid"}


def verify_news_absence(
    parent: AutomaticResearchPlan,
    plan: NewsExecutionPlan,
    attempt: ProductAttempt,
    receipts: tuple[NewsCollectionReceipt, ...],
    *,
    now: datetime,
) -> VerifiedNewsAbsence:
    """Bind a complete known inventory to untouched C reservations and a saved root.

    Zero planned subjects need an independently derived identity disposition;
    an absent plan or missing receipt is not accepted by this path. A later
    durable adapter must recheck its journal under the same transaction lock.
    """
    utc(now)
    policy = parent.policy.news
    if (
        policy is None
        or parent.owner_user_id != plan.owner_user_id
        or parent.attempt_id != plan.attempt_id
        or parent.request_sha256 != plan.request_sha256
        or parent.sha256 != plan.parent_execution_sha256
        or parent.policy.sha256 != plan.policy_sha256
        or plan.authorization_reference != parent.policy.authorization_reference
        or plan.cost != policy.cost
        or plan.product_deadline_at != parent.deadline_at
        or not parent.created_at <= plan.created_at <= now < plan.deadline_at
        or plan.source_calls > policy.maximum_subjects
        or sum(row.request.count for row in plan.sources) > policy.maximum_items
        or attempt.owner_user_id != parent.owner_user_id
        or attempt.attempt_id != parent.attempt_id
        or attempt.request_sha256 != parent.request_sha256
        or attempt.created_at != parent.created_at
        or attempt.execution_budget != parent.budget
        or attempt.original is None
        or attempt.original.bound_at > plan.created_at
        or attempt.closed_at is not None
        or tuple((s.stage, s.reserved_units, s.cost_policy) for s in attempt.stages)
        != tuple((s.stage, s.reserved_units, s.cost_policy) for s in parent.stages)
        or len(receipts) != len(plan.sources)
    ):
        raise ValueError("News completion differs from the owned automatic plan.")
    permission = (
        policy.permission.for_execution(parent.deadline_at)
        if parent.policy.continuing
        else policy.permission
    )
    for source, receipt in zip(plan.sources, receipts, strict=True):
        if (
            source.permission != permission
            or source.feed_names != policy.feed_names
            or source.source_charge != policy.source_charge
            or source.request.window_end - source.request.window_start
            != timedelta(days=policy.lookback_days)
            or receipt.source_sha256 != fingerprint(source.model_dump(mode="json"))
            or not plan.created_at <= receipt.updated_at <= now
            or receipt.state not in {"settled", "released"}
            or receipt.outcome is None
            or (
                isinstance(receipt.outcome, NewsProjectionOutcome)
                and receipt.outcome.permitted_items != 0
            )
        ):
            raise ValueError("News absence lacks a complete, known source inventory.")
    proof = VerifiedNewsAbsence(
        owner_user_id=parent.owner_user_id,
        attempt_id=parent.attempt_id,
        request_sha256=parent.request_sha256,
        execution_sha256=parent.sha256,
        news_plan_sha256=plan.sha256,
        collection_sha256=fingerprint(
            [row.model_dump(mode="json") for row in receipts]
        ),
        original=attempt.original,
        verified_at=now,
    )
    attempt.accept_news_absence(proof)
    return proof
