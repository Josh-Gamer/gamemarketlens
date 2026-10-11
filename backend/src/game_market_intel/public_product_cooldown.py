"""Personal cooldown projection from distinct, actually dispatched products.

The caller supplies an explicitly adopted rule and owner-bound durable journal.
Reading this result changes neither the journal, the execution queue nor money.
It is separate from short execution quarantine and platform exposure protection.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    StrictRecord,
    require_utc,
)
from game_market_intel.product_policy import AccountProductPolicy


class PublicCooldownRule(StrictRecord):
    version: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")
    window_seconds: int = Field(ge=1, le=10800)
    distinct_products: int = Field(ge=2, le=100)
    duration_seconds: Literal[10800]


class ProductCooldown(StrictRecord):
    owner_user_id: UUID = Field(repr=False)
    policy_version: str
    triggered_at: datetime
    recovers_at: datetime
    trigger_product_id: UUID
    qualifying_products: int = Field(ge=2)
    contributing_product_ids: tuple[UUID, ...] = Field(repr=False)


def product_cooldown(
    account: AccountProductPolicy,
    attempts: Iterable[ProductAttempt],
    rule: PublicCooldownRule,
    *,
    now: datetime,
) -> ProductCooldown | None:
    """Use immutable closure time, not observation time or repeated status reads.

    A product contributes once while at least one dispatched stage has unverified
    fees. A registration with unknown dispatch is retained as financial risk but
    cannot be asserted as a paid failure. Verified settlement removes that stage
    from the personal trigger; it does not remove any other stage's exposure.
    Distinct later products may trigger a later finite window. Reobserving an old
    product, its internal stages or its late evidence cannot move its closure.
    """
    require_utc(now)
    # Designated membership is supplied by the trusted account repository.
    if account.designated_test_account:
        return None
    duration = timedelta(seconds=rule.duration_seconds)
    window = timedelta(seconds=rule.window_seconds)
    seen: dict[UUID, ProductAttempt] = {}
    candidates: list[ProductAttempt] = []
    for attempt in attempts:
        if attempt.owner_user_id != account.owner_user_id:
            raise ValueError("Cooldown journal contains another owner.")
        prior = seen.get(attempt.attempt_id)
        if prior is not None:
            if prior != attempt:
                raise ValueError("Cooldown journal has conflicting revisions.")
            continue
        seen[attempt.attempt_id] = attempt
        stamps = (
            stamp
            for stage in attempt.stages
            for stamp in (
                stage.claimed_at,
                stage.dispatched_at,
                stage.settled_at,
                stage.reconciled_at,
                stage.late_invocation_observed_at,
            )
            if stamp is not None
        )
        if (
            attempt.created_at > now
            or (attempt.closed_at is not None and attempt.closed_at > now)
            or any(stamp > now for stamp in stamps)
        ):
            raise ValueError("Cooldown journal contains future work.")
        if attempt.closed_at is None or not now - duration - window < attempt.closed_at:
            continue
        if any(
            stage.state == "uncertain"
            and (
                stage.dispatched_at is not None
                or stage.late_invocation_observed_at is not None
            )
            for stage in attempt.stages
        ):
            candidates.append(attempt)
    ordered = sorted(
        (item.closed_at, item.attempt_id)
        for item in candidates
        if item.closed_at is not None
    )
    # Sliding indices avoid rescanning all prior products for every candidate.
    # Equal closure timestamps form one group, independent of input/UUID order.
    start, stop = 0, 0
    latest: tuple[datetime, UUID, int, int] | None = None
    while stop < len(ordered):
        closed_at = ordered[stop][0]
        end = stop + 1
        while end < len(ordered) and ordered[end][0] == closed_at:
            end += 1
        while start < end and ordered[start][0] <= closed_at - window:
            start += 1
        if closed_at + duration > now and end - start >= rule.distinct_products:
            latest = closed_at, ordered[end - 1][1], start, end
        stop = end
    if latest is None:
        return None
    stamp, trigger_id, start, end = latest
    return ProductCooldown(
        owner_user_id=account.owner_user_id,
        policy_version=rule.version,
        triggered_at=stamp,
        recovers_at=stamp + duration,
        trigger_product_id=trigger_id,
        qualifying_products=end - start,
        contributing_product_ids=tuple(
            item[1] for item in ordered[end - rule.distinct_products : end]
        ),
    )
