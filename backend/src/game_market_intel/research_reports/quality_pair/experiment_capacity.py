"""Reserve complete source paths and a separately controlled recovery allowance."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from pydantic import Field

from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_admission import Registration
from .experiment_recovery import Contacts, Recovery
from .experiment_sources import CALLS, group, schedule


def combine(*amounts: Contacts) -> Contacts:
    return Contacts(
        groups=sum(x.groups for x in amounts),
        business=sum(x.business for x in amounts),
        verification=sum(x.verification for x in amounts),
        total=sum(x.total for x in amounts),
    )


def cost(starts: Iterable[int], verification: int = 0) -> Contacts:
    """Charge every turn including token acquisition, validation and cleanup."""
    groups = business = 0
    seen: set[int] = set()
    for slot in starts:
        if type(slot) is not int or not 1 <= slot <= len(CALLS) or slot in seen:
            raise ValueError("Invalid or duplicate source group.")
        seen.add(slot)
        first, last, _ = group(CALLS[slot - 1])
        if slot != first:
            raise ValueError("Partial source group.")
        tokens = int(CALLS[slot - 1].provider == "igdb")
        groups += tokens
        business += last - first + 1 - 3 * tokens
    return Contacts(
        groups=groups,
        business=business,
        verification=verification,
        total=3 * groups + business + verification,
    )


def within(current: Contacts, limit: Contacts) -> bool:
    return (
        current.groups <= limit.groups
        and current.business <= limit.business
        and current.verification <= limit.verification
        and current.total <= limit.total
    )


class Capacity(Frozen):
    consumed: Contacts
    normal: Contacts
    reused: Contacts
    remaining: Contacts
    active: Contacts
    reserve: Contacts


class Allocation(Frozen):
    """Pinned by custody, with previous limits and justification kept for audit."""

    version: Literal["source-allocation-v1"]
    batch: Hash
    previous: Contacts | None
    rationale: Hash
    reserve: Contacts
    recovery: Recovery = Field(repr=False)

    def budget(
        self,
        reg: Registration,
        *,
        ledger: Hash,
        eligible: dict[Hash, set[int]],
    ) -> Capacity:
        """Count physical operations only. An allowance is never a dispatch ticket."""
        plan = self.recovery
        if (
            type(self).model_validate_json(self.model_dump_json()) != self
            or ledger != plan.ledger
            or plan.ledger != Recovery.inventory(plan.history)
            or plan.seal != reg.seal
            or plan.decision != reg.order.approval
            or set(eligible) != {s.key for s in reg.targets}
            or bool(plan.history) != (self.previous is not None)
            or self.rationale == "0" * 64
            or self.batch == "0" * 64
            or not self.reserve.groups
            or self.reserve.business <= self.reserve.groups
        ):
            raise ValueError("Missing allocation, recovery margin or source history.")
        if plan.history or any(t.notice for t in reg.targets):
            plan.review_history(reg)
        elif plan.verification:
            raise ValueError("Unscheduled verification.")
        path = {group(c)[0] for c in schedule(reg.order.rules.maximum_comparisons)}
        if any(not groups <= path for groups in eligible.values()):
            raise ValueError("Unscheduled recovery.")
        used = combine(*(r.usage for r in plan.history))
        if self.previous and not within(used, self.previous):
            raise ValueError("Historical exposure exceeds the prior allocation.")
        checks = cost((), plan.verification)
        full = combine(*(cost(path) for _ in reg.targets), checks)
        avoided = combine(*(cost(groups) for groups in eligible.values()))
        needed = combine(*(cost(path - groups) for groups in eligible.values()), checks)
        active = combine(used, needed)
        if (
            not within(avoided, used)
            or combine(avoided, needed) != full
            or not within(active, plan.maximum)
        ):
            raise ValueError("Insufficient complete source path.")
        if not within(combine(active, self.reserve), plan.maximum):
            raise ValueError("Insufficient recovery reserve.")
        return Capacity(
            consumed=used,
            normal=full,
            reused=avoided,
            remaining=needed,
            active=active,
            reserve=self.reserve,
        )
