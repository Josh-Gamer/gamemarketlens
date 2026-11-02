"""Explicit supplier-window or continuing PAYGO allocation, separate from USD.

No default tariff, billing calendar or free quota is inferred. The operator must
establish the applicable basis and application cap after external account usage.
A revised policy never erases earlier calls or unresolved credit reservations.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import Field, TypeAdapter, field_validator, model_validator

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


class ContinuingWebAllowancePolicy(Closed):
    """Explicit PAYGO application cap; neither a free quota nor a billing period.

    A new operator authorization is required to adopt this version. It does not
    extend a v1 grant, its source rights, or an already-bound request deadline.
    """

    version: Literal["official-web-allowance-v2"] = "official-web-allowance-v2"
    billing_basis: Literal["pay_as_you_go"] = "pay_as_you_go"
    revision: int = Field(ge=1, le=2_147_483_647)
    enabled: bool
    account_sha256: Hash
    authority_sha256: Hash
    starts_at: datetime
    verified_at: datetime
    window_seconds: Literal[86_400] = 86_400
    allocated_credits: Decimal = Field(
        ge=0, le=1_000_000_000, max_digits=16, decimal_places=6, allow_inf_nan=False
    )
    request_limit: int = Field(ge=1, le=1_000_000_000)
    _utc = field_validator("starts_at", "verified_at")(utc)

    @model_validator(mode="after")
    def chronology(self) -> Self:
        if self.verified_at < self.starts_at:
            raise ValueError("Continuing Web allowance precedes its authorization.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


type WebAllowance = Annotated[
    WebAllowancePolicy | ContinuingWebAllowancePolicy, Field(discriminator="version")
]
_ALLOWANCE: TypeAdapter[WebAllowance] = TypeAdapter(WebAllowance)


def parse_allowance(content: str | bytes) -> WebAllowance:
    """Read the explicit version without silently upgrading finite policies."""
    return _ALLOWANCE.validate_json(content)


def _current(policy: WebAllowance, now: datetime) -> bool:
    if isinstance(policy, WebAllowancePolicy):
        return policy.period_starts_at <= now < policy.period_ends_at
    return policy.starts_at <= now


def _count_known(
    policy: WebAllowance, row: OfficialWebCollectionRecord, now: datetime
) -> bool:
    if isinstance(policy, WebAllowancePolicy):
        return (
            row.dispatched_at is not None
            and policy.period_starts_at <= row.dispatched_at < policy.period_ends_at
        )
    # A known credit receipt does not end an in-flight operation. Only a terminal
    # known record ages, from its latest completion/credit-verification evidence.
    if row.state != "finished":
        return True
    if row.completed_at is None or row.credits is None:
        raise ValueError("Finished Web credit evidence is incomplete.")
    return max(row.completed_at, row.credits.verified_at) > now - timedelta(
        seconds=policy.window_seconds
    )


@dataclass(frozen=True, slots=True)
class WebAllowanceUsage:
    requests: int
    spent_credits: Decimal
    held_credits: Decimal
    exceeded_quote: bool


def allowance_usage(
    policy: WebAllowance,
    records: Iterable[OfficialWebCollectionRecord],
    *,
    now: datetime,
) -> WebAllowanceUsage:
    """Aggregate all accounts sharing this supplier identity, across revisions.

    Unknown credits occupy the original maximum across revisions and windows.
    Finite-v1 usage follows dispatch dates; continuing-v2 usage ages only after
    terminal content and independent credit verification. USD risk is separate.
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
        if row.credits is None:
            requests += 1
            held += quote.maximum_credits
        else:
            overage |= row.credits.charged_credits > quote.maximum_credits
            if _count_known(policy, row, now):
                requests += 1
                spent += row.credits.charged_credits
    return WebAllowanceUsage(requests, spent, held, overage)


def require_allowance(
    policy: WebAllowance,
    candidate: OfficialWebCollectionRecord,
    records: tuple[OfficialWebCollectionRecord, ...],
    *,
    dispatch: bool,
    now: datetime,
) -> WebAllowanceUsage:
    """Check a new reservation or the same reserved call immediately before send."""
    policy = parse_allowance(policy.model_dump_json())
    candidate = OfficialWebCollectionRecord.model_validate_json(
        candidate.model_dump_json()
    )
    quote = candidate.binding.supplier_quote
    if (
        not policy.enabled
        or not _current(policy, utc(now))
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
