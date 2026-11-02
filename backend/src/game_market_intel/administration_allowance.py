"""Day-scoped allowance previews; adjustments never rewrite usage or held fees."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    DailyUsage,
    DailyWindow,
    require_utc,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.research_reports.cost_policy import MAX_MONEY

type AllowanceReason = Literal[
    "service_incident", "support_correction", "approved_supplement", "revoke_supplement"
]


class AllowanceValues(AdministrationRecord):
    successful_reports: int = Field(ge=0, le=1_000_000)
    paid_attempts: int = Field(ge=0, le=1_000_000)
    risk_units: int = Field(ge=0, le=MAX_MONEY)

    @classmethod
    def from_limits(cls, limits: DailyProductLimits) -> Self:
        return cls(
            successful_reports=limits.successful_reports,
            paid_attempts=limits.paid_attempts,
            risk_units=limits.risk_units,
        )

    def with_policy(self, policy: DailyProductLimits) -> DailyProductLimits:
        return DailyProductLimits(
            version=policy.version, timezone=policy.timezone, **self.model_dump()
        )


class AllowanceChange(AdministrationRecord):
    request_id: UUID
    target_user_id: UUID = Field(repr=False)
    day: date
    policy_version: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")
    expected_revision: int = Field(ge=0, le=2_147_483_646)
    expected_usage: DailyUsage = Field(repr=False)
    values: AllowanceValues
    reason: AllowanceReason

    @model_validator(mode="after")
    def check_target(self) -> Self:
        if (
            not self.request_id.int
            or not self.target_user_id.int
            or self.expected_usage.owner_user_id != self.target_user_id
            or self.expected_usage.window.day != self.day
        ):
            raise ValueError("Allowance request binding is invalid.")
        return self


class AllowancePreview(AdministrationRecord):
    request_id: UUID
    target_user_id: UUID = Field(repr=False)
    day: date
    policy_version: str
    previous: AllowanceValues
    proposed: AllowanceValues
    committed: AllowanceValues
    remaining: AllowanceValues
    expires_at: datetime
    next_revision: int = Field(ge=1, le=2_147_483_647)
    reason: AllowanceReason

    @model_validator(mode="after")
    def check_receipt(self) -> Self:
        require_utc(self.expires_at)
        if (
            not self.request_id.int
            or not self.target_user_id.int
            or self.expires_at != DailyWindow.containing(self.expires_at).starts_at
            or (self.expires_at - timedelta(days=1)).date() != self.day
            or self.previous == self.proposed
            or any(
                getattr(self.proposed, name)
                != getattr(self.committed, name) + getattr(self.remaining, name)
                for name in ("successful_reports", "paid_attempts", "risk_units")
            )
        ):
            raise ValueError("Allowance receipt is invalid.")
        return self


class AllowanceState(AdministrationRecord):
    target_user_id: UUID = Field(repr=False)
    day: date
    policy: DailyProductLimits
    usage: DailyUsage = Field(repr=False)
    current: AllowanceValues
    revision: int = Field(ge=0, le=2_147_483_647)
    exempt: bool
    observed_at: datetime
    snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)

    @model_validator(mode="after")
    def check_snapshot(self) -> Self:
        require_utc(self.observed_at)
        if (
            not self.target_user_id.int
            or self.target_user_id != self.usage.owner_user_id
            or self.day != self.usage.window.day
            or self.usage.window != DailyWindow.containing(self.observed_at)
        ):
            raise ValueError("Allowance snapshot is invalid.")
        return self

    def preview(self, change: AllowanceChange) -> AllowancePreview:
        return preview_allowance(
            change,
            account=AccountProductPolicy(self.target_user_id, self.exempt),
            policy=self.policy,
            usage=self.usage,
            current=self.current,
            revision=self.revision,
            now=self.observed_at,
        )


def preview_allowance(
    change: AllowanceChange,
    *,
    account: AccountProductPolicy,
    policy: DailyProductLimits,
    usage: DailyUsage,
    current: AllowanceValues,
    revision: int,
    now: datetime,
) -> AllowancePreview:
    """Validate a locked snapshot. Persistence still owns atomic audit/idempotency.

    New submissions must match the original preview's exact usage as well as the
    allowance revision and policy. A stored same-request receipt is replayed by
    the repository before calling this function, never applied to another day.
    """
    require_utc(now)
    if (
        account.owner_user_id != change.target_user_id
        or usage.owner_user_id != change.target_user_id
        or usage != change.expected_usage
        or policy.version != change.policy_version
        or usage.window.day != change.day
        or not usage.window.starts_at <= now < usage.window.resets_at
        or type(revision) is not int
        or revision != change.expected_revision
    ):
        raise ValueError("Allowance preview is stale or mismatched.")
    if account.designated_test_account:
        raise ValueError("Long-term accounts have no personal allowance to adjust.")
    committed = AllowanceValues(
        successful_reports=usage.successful_reports + usage.reserved_reports,
        paid_attempts=usage.paid_attempts + usage.reserved_attempts,
        risk_units=usage.spent_units + usage.held_units + usage.assessed_units,
    )
    if (
        change.values.successful_reports < committed.successful_reports
        or change.values.paid_attempts < committed.paid_attempts
        or change.values.risk_units < committed.risk_units
    ):
        raise ValueError("Allowance cannot remove consumed or reserved capacity.")
    if change.values == current:
        raise ValueError("Allowance change has no effect.")
    remaining = AllowanceValues(
        successful_reports=change.values.successful_reports
        - committed.successful_reports,
        paid_attempts=change.values.paid_attempts - committed.paid_attempts,
        risk_units=change.values.risk_units - committed.risk_units,
    )
    return AllowancePreview(
        request_id=change.request_id,
        target_user_id=change.target_user_id,
        day=change.day,
        policy_version=policy.version,
        previous=current,
        proposed=change.values,
        committed=committed,
        remaining=remaining,
        expires_at=usage.window.resets_at,
        next_revision=revision + 1,
        reason=change.reason,
    )
