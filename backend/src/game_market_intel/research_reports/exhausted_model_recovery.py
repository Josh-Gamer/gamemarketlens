"""Bound provider operations after ordinary recovery has exhausted its checks."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_CHECK_SECONDS,
    RECOVERY_HTTP_SECONDS,
    RecoveryCheck,
    RecoveryLease,
    ResponseLookup,
    retrieve_stored_response,
    review_stored_response,
)


class FollowupLease(RecoveryLease):
    """Issued only after the committed product job and its executor have ended."""

    action: Literal["inspect", "confirm", "final_read"]
    # The original schedule can expire before it issued a single check.
    attempt: int = Field(ge=0, le=len(RECOVERY_CHECK_SECONDS))
    product_request_id: UUID
    owner_user_id: UUID
    original_units: int = Field(gt=0)
    previously_matched: bool
    financial_conflict: bool


class FollowupResult(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    check: RecoveryCheck
    background_queued: bool = False
    cost_bound: Literal["unknown", "matched", "conflict"] = "unknown"

    @model_validator(mode="after")
    def bound_wire(self) -> FollowupResult:
        observed = self.check.observation
        if self.background_queued and (observed is None or observed.status != "queued"):
            raise ValueError("Cancellation requires a bound queued response.")
        if self.cost_bound == "matched" and observed is None:
            raise ValueError("A positive pricing match requires a bound response.")
        return self


@runtime_checkable
class CancelLookup(ResponseLookup, Protocol):
    """Fixed-origin transport with a bounded, non-retrying cancel operation."""

    def cancel_once(
        self, response_id: str, request_id: str, timeout: float
    ) -> object: ...


def inspect_followup(
    lease: FollowupLease,
    lookup: ResponseLookup,
    *,
    clock: Callable[[], datetime],
) -> FollowupResult:
    raw = retrieve_stored_response(lease, lookup, clock=clock)
    if isinstance(raw, RecoveryCheck):
        return FollowupResult(check=raw)
    check = review_stored_response(lease, raw)
    if check.observation is None or not isinstance(raw, dict):
        return FollowupResult(check=check, cost_bound="conflict")
    # A missing receipt does not establish a tariff. Known, unpriceable usage
    # or a contradictory ceiling must not be absorbed by an automatic assessment.
    tier = raw.get("service_tier")
    cap = raw.get("max_output_tokens")
    if (
        lease.original_units != lease.policy.reserve(lease.binding.stage)
        or (tier is not None and tier != lease.policy.service_tier)
        or (
            cap is not None
            and (
                type(cap) is not int
                or not 0 < cap <= lease.policy.output_limit(lease.binding.stage)
            )
        )
        or (raw.get("usage") is not None and check.evidence is None)
    ):
        bound: Literal["matched", "unknown", "conflict"] = "conflict"
    elif tier == lease.policy.service_tier:
        bound = "matched"
    else:
        bound = "unknown"
    return FollowupResult(
        check=check,
        background_queued=raw.get("background") is True
        and check.observation.status == "queued",
        cost_bound=bound,
    )


def next_disposition(
    lease: FollowupLease, result: FollowupResult
) -> Literal["settle", "manual", "assess", "financial_exception"]:
    """Decide using durable scope and independent lookup evidence."""
    if lease.financial_conflict or result.cost_bound == "conflict":
        return "financial_exception"
    if result.check.result == "terminal_usage":
        return "settle"
    if lease.action != "final_read":
        return "manual"
    if lease.original_units == lease.policy.reserve(lease.binding.stage) and (
        result.cost_bound == "matched" or lease.previously_matched
    ):
        return "assess"
    return "financial_exception"


def cancel_after_claim(
    lease: FollowupLease,
    result: FollowupResult,
    lookup: CancelLookup,
    commit_intent: Callable[[FollowupLease, FollowupResult], bool],
    *,
    clock: Callable[[], datetime],
) -> bool:
    """Only a confirmed, one-time database change permits the provider mutation."""
    if (
        lease.action != "inspect"
        or lease.attempt != len(RECOVERY_CHECK_SECONDS)
        or not result.background_queued
        or lease.financial_conflict
        or result.cost_bound == "conflict"
        or clock() >= min(lease.expires_at, lease.deadline)
        or not commit_intent(lease, result)
    ):
        return False
    remaining = (min(lease.expires_at, lease.deadline) - clock()).total_seconds()
    if remaining > 0:
        try:
            lookup.cancel_once(
                lease.response_id,
                f"gml-cancel-{lease.lease_id}",
                min(float(RECOVERY_HTTP_SECONDS), remaining),
            )
        except Exception:
            # The committed intent still requires a separate status GET.
            # Neither an acknowledgement nor a transport failure settles money.
            pass
    return True
