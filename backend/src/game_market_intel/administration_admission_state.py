"""Passive admission facts; this snapshot never grants a new dispatch."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_allowance import AllowanceValues
from game_market_intel.administration_incidents import NonzeroId, Units
from game_market_intel.administration_operation_state import SnapshotRecord
from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    DailyUsage,
    DailyWindow,
)


class BudgetSnapshot(AdministrationRecord):
    limit_units: Units | None
    spent_units: Units
    held_units: Units
    assessed_units: Units | None = Field(default=None, exclude_if=lambda v: v is None)
    active: int = Field(ge=0, le=16)
    max_active: int = Field(ge=1, le=16)

    @model_validator(mode="after")
    def check_budget(self) -> Self:
        if self.active > self.max_active or (
            self.limit_units is not None
            and self.spent_units + self.held_units + (self.assessed_units or 0)
            > self.limit_units
        ):
            raise ValueError("Budget snapshot is inconsistent.")
        return self


class OwnerBudgetSnapshot(BudgetSnapshot):
    eligible: bool
    max_active: int = Field(ge=1, le=4)


class PlatformBudgetSnapshot(BudgetSnapshot):
    enabled: bool


class RiskSnapshot(AdministrationRecord):
    enabled: bool
    max_active: int = Field(ge=1, le=4)
    max_unresolved: int = Field(ge=1, le=12)
    max_held_units: Units = Field(gt=0)
    recent_unresolved: int = Field(ge=0)

    @model_validator(mode="after")
    def check_capacity(self) -> Self:
        if self.max_unresolved < self.max_active:
            raise ValueError("Risk capacity is inconsistent.")
        return self


class QueueCounts(AdministrationRecord):
    waiting: int = Field(ge=0)
    ready: int = Field(ge=0)
    running: int = Field(ge=0)
    recovering: int = Field(ge=0)


class DailyAllowanceSnapshot(AdministrationRecord):
    revision: int = Field(ge=1, le=2_147_483_647)
    values: AllowanceValues


class DailyAdmissionSnapshot(AdministrationRecord):
    window: DailyWindow
    policy: DailyProductLimits | None
    # No stored daily row is absence, not a fabricated zero-valued receipt.
    usage: DailyUsage | None
    assessed_units: Units | None = Field(default=None, exclude_if=lambda v: v is None)
    allowance: DailyAllowanceSnapshot | None

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if (self.policy is None and self.allowance is not None) or (
            self.usage is not None and self.usage.window != self.window
        ):
            raise ValueError("Daily snapshot binding is inconsistent.")
        return self


class CooldownSnapshot(SnapshotRecord):
    short_isolation_until: datetime | None
    personal_until: datetime | None
    personal_basis: Literal["legacy_operation_isolations", "public_product_failures"]


class IncidentAdmissionState(SnapshotRecord):
    incident_id: NonzeroId
    owner_user_id: NonzeroId
    observed_at: datetime
    basis: Literal["current_admission_records"]
    budget_accounting_version: Literal["separate-assessed-v1"] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    # Sources, session, request size and fresh capacity must still be checked.
    dispatch_authorized: Literal[False]
    account_active: bool
    long_term_exempt: bool
    owner_budget: OwnerBudgetSnapshot | None
    platform_budget: PlatformBudgetSnapshot | None
    risk: RiskSnapshot | None
    queue: QueueCounts
    daily: DailyAdmissionSnapshot
    cooldown: CooldownSnapshot

    @model_validator(mode="after")
    def check_binding(self) -> Self:
        assessed = self.budget_accounting_version is not None
        for budget in (self.owner_budget, self.platform_budget):
            if budget is not None and (budget.assessed_units is not None) != assessed:
                raise ValueError("Budget accounting version or amount is missing.")
        if assessed and self.daily.usage is not None:
            if self.daily.assessed_units != self.daily.usage.assessed_units:
                raise ValueError("Daily assessed spending differs or is missing.")
        elif self.daily.assessed_units is not None or (
            self.daily.usage is not None and self.daily.usage.assessed_units != 0
        ):
            raise ValueError("Daily assessed spending lacks its accounting version.")
        if self.daily.window != DailyWindow.containing(self.observed_at) or (
            self.daily.usage is not None
            and self.daily.usage.owner_user_id != self.owner_user_id
        ):
            raise ValueError("Admission snapshot owner or day differs.")
        if self.long_term_exempt and self.cooldown.personal_until is not None:
            raise ValueError("Exempt account has a personal cooldown.")
        for until, bound in (
            (self.cooldown.short_isolation_until, timedelta(seconds=60)),
            (self.cooldown.personal_until, timedelta(hours=3)),
        ):
            if until is not None and not self.observed_at < until <= (
                self.observed_at + bound
            ):
                raise ValueError("Cooldown is outside its finite window.")
        public = (
            self.daily.policy is not None
            and self.daily.policy.version == "public-five-stage-2026-10-10-v1"
        )
        if public != (self.cooldown.personal_basis == "public_product_failures"):
            raise ValueError("Cooldown policy basis differs.")
        return self
