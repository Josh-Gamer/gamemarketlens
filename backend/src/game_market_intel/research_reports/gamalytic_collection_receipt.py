"""Commercial collection receipts; independent evidence survives ordinary failure.

Only the durable owner may accept a transition against the exact previous row,
current execution fence and supplier allowance. These internal values neither
grant dispatch nor settle a product/model reservation. An unacknowledged commit
remains uncertain; it must never be reconstructed as a released or settled call.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    ResponseCollectionState,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.gamalytic_detail import (
    GAMALYTIC_DETAIL_BYTES,
    GamalyticDetailSnapshot,
)
from game_market_intel.sources.itad_projection import Closed

type GamalyticOrdinaryFailure = Literal[
    "gamalytic_timeout",
    "gamalytic_rate_limited",
    "gamalytic_unavailable",
    "gamalytic_upstream",
    "gamalytic_response_invalid",
]
type GamalyticTransportFailure = Literal["gamalytic_timeout", "gamalytic_upstream"]
type GamalyticQueueOmission = Literal["source_queue_busy", "source_wait_expired"]


class GamalyticProjectionOutcome(Closed):
    kind: Literal["projection"] = "projection"
    snapshot_sha256: Hash
    model_text_available: bool
    model_metric_count: int = Field(ge=0, le=4)
    model_country_count: int | None = Field(
        default=None, ge=0, le=10, exclude_if=lambda value: value is None
    )


class GamalyticFailureOutcome(Closed):
    kind: Literal["ordinary_failure"] = "ordinary_failure"
    reason: GamalyticOrdinaryFailure


class GamalyticTransportOutcome(Closed):
    kind: Literal["transport_failure"] = "transport_failure"
    reason: GamalyticTransportFailure
    provider_acceptance: Literal["unknown"] = "unknown"


class GamalyticQueueOutcome(Closed):
    kind: Literal["queue_omission"] = "queue_omission"
    reason: GamalyticQueueOmission


class GamalyticAllowanceOutcome(Closed):
    kind: Literal["allowance_omission"] = "allowance_omission"
    reason: Literal["supplier_allowance_exhausted"] = "supplier_allowance_exhausted"


type GamalyticOutcome = (
    GamalyticProjectionOutcome
    | GamalyticFailureOutcome
    | GamalyticTransportOutcome
    | GamalyticQueueOutcome
    | GamalyticAllowanceOutcome
)


class GamalyticCollectionReceipt(Closed):
    """Local quota accounting, never a claim about provider billing counters.

    A dispatched unit stays unavailable even with no response. Included-source
    USD settlement requires independently confirmed pricing in the exact binding.
    Properties below are derived from persisted state, not stored JSON fields.
    """

    binding_sha256: Hash
    state: ResponseCollectionState
    updated_at: datetime
    observation: CollectionObservation | None = None
    spent_usd_nano: Literal[0] | None = None
    outcome: GamalyticOutcome | None = None
    _utc = field_validator("updated_at")(utc)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        transport = isinstance(self.outcome, GamalyticTransportOutcome)
        if (
            (self.state in {"returned", "settled"} and not transport)
            != (self.observation is not None)
            or (transport and self.state != "settled")
            or (self.state == "settled") != (self.spent_usd_nano is not None)
            or (self.state == "released")
            != isinstance(
                self.outcome, (GamalyticQueueOutcome, GamalyticAllowanceOutcome)
            )
            or (self.state in {"settled", "released"}) != (self.outcome is not None)
            or (
                self.observation is not None
                and self.observation.received_bytes > GAMALYTIC_DETAIL_BYTES + 8192
            )
        ):
            raise ValueError("Gamalytic receipt accounting or byte bounds differ.")
        if isinstance(self.outcome, GamalyticProjectionOutcome) and (
            self.observation is None
            or self.observation.status_code != 200
            or not self.observation.body_complete
            or not 0 < self.observation.received_bytes <= GAMALYTIC_DETAIL_BYTES
        ):
            raise ValueError("A Gamalytic projection requires a complete response.")
        if isinstance(self.outcome, GamalyticFailureOutcome) and (
            self.observation is None
            or not _ordinary_response(self.outcome.reason, self.observation.status_code)
        ):
            raise ValueError("A hard source rejection cannot become a coverage gap.")
        return self

    @property
    def unavailable_request_units(self) -> int:
        return int(self.state != "released")

    @property
    def dispatched_request_units(self) -> int:
        return int(self.state in {"dispatched", "returned", "settled"})

    def dispatch(self, binding: GamalyticCollectionBinding, now: datetime) -> Self:
        self._bound(binding, now, active=True)
        if self.state != "reserved":
            raise ValueError("Gamalytic dispatch cannot be repeated.")
        return self._changed(now, state="dispatched")

    def observe(self, observation: CollectionObservation, now: datetime) -> Self:
        # Completion accounting may outlive authority; it never grants new work.
        if self.state != "dispatched":
            raise ValueError("A response requires one acknowledged dispatch.")
        return self._changed(now, state="returned", observation=observation)

    def project(
        self,
        binding: GamalyticCollectionBinding,
        snapshot: GamalyticDetailSnapshot,
        now: datetime,
    ) -> Self:
        self._bound(binding, now, active=True)
        observation = self.observation
        if (
            self.state != "returned"
            or snapshot.request != binding.request
            or not binding.created_at <= snapshot.retrieved_at <= now
            or observation is None
            or observation.received_bytes != snapshot.response_bytes
        ):
            raise ValueError("Gamalytic evidence differs from its bound response.")
        return self._changed(
            now,
            state="settled",
            spent_usd_nano=0,
            outcome=GamalyticProjectionOutcome(
                snapshot_sha256=fingerprint(snapshot.model_dump(mode="json")),
                model_text_available=(
                    binding.permission.model_text and snapshot.description is not None
                ),
                model_metric_count=sum(
                    binding.permission.model_metrics and row.qualified_unit is not None
                    for row in snapshot.estimates
                ),
                model_country_count=(
                    len(snapshot.countries.rows)
                    if binding.permission.model_metrics
                    else 0
                )
                if snapshot.countries is not None
                else None,
            ),
        )

    def fail(
        self,
        binding: GamalyticCollectionBinding,
        reason: GamalyticOrdinaryFailure,
        now: datetime,
    ) -> Self:
        self._bound(binding, now, active=False)
        if self.state != "returned":
            raise ValueError(
                "Ordinary failure requires acknowledged response metadata."
            )
        return self._changed(
            now,
            state="settled",
            spent_usd_nano=0,
            outcome=GamalyticFailureOutcome(reason=reason),
        )

    def transport_failed(
        self,
        binding: GamalyticCollectionBinding,
        reason: GamalyticTransportFailure,
        now: datetime,
    ) -> Self:
        self._bound(binding, now, active=False)
        if self.state != "dispatched":
            raise ValueError("No-response closure requires an acknowledged dispatch.")
        return self._changed(
            now,
            state="settled",
            spent_usd_nano=0,
            outcome=GamalyticTransportOutcome(reason=reason),
        )

    def release(
        self,
        binding: GamalyticCollectionBinding,
        reason: GamalyticQueueOmission,
        now: datetime,
    ) -> Self:
        self._bound(binding, now, active=False)
        if self.state != "reserved":
            raise ValueError("Only an undispatched Gamalytic request may be released.")
        return self._changed(
            now, state="released", outcome=GamalyticQueueOutcome(reason=reason)
        )

    def _bound(
        self, binding: GamalyticCollectionBinding, now: datetime, *, active: bool
    ) -> None:
        utc(now)
        if (
            self.binding_sha256 != binding.sha256
            or self.updated_at < binding.created_at
            or now < self.updated_at
            or (active and not binding.created_at <= now < binding.deadline_at)
        ):
            raise ValueError("Gamalytic receipt differs from its execution binding.")

    def _changed(self, now: datetime, **values: object) -> Self:
        utc(now)
        if now < self.updated_at:
            raise ValueError("Gamalytic journal time cannot move backwards.")
        return self.model_validate({**self.model_dump(), **values, "updated_at": now})


def _ordinary_response(reason: GamalyticOrdinaryFailure, status: int) -> bool:
    if status in {400, 401, 403}:
        return False
    if reason == "gamalytic_rate_limited":
        return status == 429
    if reason == "gamalytic_unavailable":
        return status == 404
    if reason == "gamalytic_upstream":
        return status >= 500
    return reason in {"gamalytic_timeout", "gamalytic_response_invalid"}
