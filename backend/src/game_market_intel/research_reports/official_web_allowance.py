"""Verified supplier-window allocation, separate from money and request rights.

No default tariff, billing calendar or free quota is inferred. The operator must
establish the supplier window and an application allocation after external usage.
A revised policy never erases earlier calls or unresolved credit reservations.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed


class WebAllowancePolicy(Closed):
    version: Literal["official-web-allowance-v1"] = "official-web-allowance-v1"
    revision: int = Field(ge=1, le=2_147_483_647)
    enabled: bool
    account_sha256: Hash
    authority_sha256: Hash
    # These are evidenced supplier quota dates, not an internal policy lifetime.
    period_starts_at: datetime
    period_ends_at: datetime
    verified_at: datetime
    allocated_credits: Decimal = Field(
        ge=0, le=1_000_000_000, max_digits=16, decimal_places=6, allow_inf_nan=False
    )
    request_limit: int = Field(ge=1, le=1_000_000_000)
    _utc = field_validator("period_starts_at", "period_ends_at", "verified_at")(utc)

    @model_validator(mode="after")
    def chronology(self) -> Self:
        if not self.period_starts_at <= self.verified_at < self.period_ends_at:
            raise ValueError(
                "Web allowance verification is outside its supplier period."
            )
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


@dataclass(frozen=True, slots=True)
class WebAllowanceUsage:
    requests: int
    spent_credits: Decimal
    held_credits: Decimal
    exceeded_quote: bool


def allowance_usage(
    policy: WebAllowancePolicy,
    records: Iterable[OfficialWebCollectionRecord],
    *,
    now: datetime,
) -> WebAllowanceUsage:
    """Aggregate all accounts sharing this supplier identity, across revisions.

    Unknown credits occupy the original maximum even after the supplier period
    changes. Known finished usage counts in its original dispatch period only.
    A released unsent call consumes neither requests nor credits.
    """
    utc(now)
    requests = 0
    spent = held = Decimal(0)
    overage = False
    seen = set()
    for raw in records:
        row = OfficialWebCollectionRecord.model_validate_json(raw.model_dump_json())
        if row.binding.operation_id in seen or row.updated_at > now:
            raise ValueError(
                "Web allowance inventory is duplicated or from the future."
            )
        seen.add(row.binding.operation_id)
        quote = row.binding.supplier_quote
        if quote.account_sha256 != policy.account_sha256 or row.state == "released":
            continue
        sent = row.dispatched_at
        in_period = (
            sent is not None and policy.period_starts_at <= sent < policy.period_ends_at
        )
        if row.credits is None:
            requests += 1
            held += quote.maximum_credits
        else:
            overage |= row.credits.charged_credits > quote.maximum_credits
            if in_period:
                requests += 1
                spent += row.credits.charged_credits
    return WebAllowanceUsage(requests, spent, held, overage)


def require_allowance(
    policy: WebAllowancePolicy,
    candidate: OfficialWebCollectionRecord,
    records: tuple[OfficialWebCollectionRecord, ...],
    *,
    dispatch: bool,
    now: datetime,
) -> WebAllowanceUsage:
    """Check a new reservation or the same reserved call immediately before send."""
    policy = WebAllowancePolicy.model_validate_json(policy.model_dump_json())
    candidate = OfficialWebCollectionRecord.model_validate_json(
        candidate.model_dump_json()
    )
    quote = candidate.binding.supplier_quote
    if (
        not policy.enabled
        or not policy.period_starts_at <= utc(now) < policy.period_ends_at
        or policy.verified_at > now
        or quote.account_sha256 != policy.account_sha256
        or quote.allowance_sha256 != policy.sha256
        or candidate.state != "reserved"
        or not candidate.binding.created_at <= now < candidate.binding.deadline_at
    ):
        raise ValueError("Web supplier allowance is unavailable.")
    own = tuple(
        row
        for row in records
        if row.binding.operation_id == candidate.binding.operation_id
    )
    if (dispatch and own != (candidate,)) or (not dispatch and own):
        raise ValueError("Web allowance operation does not match its dispatch state.")
    usage = allowance_usage(
        policy,
        tuple(
            row
            for row in records
            if row.binding.operation_id != candidate.binding.operation_id
        ),
        now=now,
    )
    if (
        usage.exceeded_quote
        or usage.requests + quote.maximum_requests > policy.request_limit
        or usage.spent_credits + usage.held_credits + quote.maximum_credits
        > policy.allocated_credits
    ):
        raise ValueError("Web supplier allocation is exhausted or needs review.")
    return usage
