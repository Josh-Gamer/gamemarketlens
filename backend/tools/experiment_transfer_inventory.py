"""Distinguish an expired collection from a cited, independently sealed one.

The previous allocation is pinned independently. Use the old transport
receipt only for historical accounting at its own observation time. The new
allocation still needs separate admission, rights, controls and verification.
"""

from dataclasses import replace
from datetime import datetime

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_capacity import combine
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services import experiment_native_capacity as cap
from game_market_intel.services.experiment_capabilities import Plan
from game_market_intel.services.experiment_permissions import License
from game_market_intel.services.experiment_prefix_decision import SourceReview
from tools.database_plan import checksum


def allocation(
    previous: SourceReview,
    report: cap.Report,
    plans: tuple[Plan, ...],
    *,
    approved: Hash,
    closure: Hash,
    permission: Hash,
    sealed: datetime | None = None,
    licenses: tuple[License, License] | None = None,
) -> SourceReview:
    """Recollect only a failed turn. A completed draft has no new source slots."""
    old = previous.order
    if (
        (licenses is not None and sealed is None)
        or len(previous.live) != len(plans)
        or len(plans) != 2
        or not old.lanes[0].completed
        or old.lanes[0].retained is not None
        or previous.live[1].permits
        or any(not checksum(k) for k in (permission, closure))
        or len({permission, closure, approved, old.ledger, "0" * 64}) != 5
    ):
        raise PermissionError("Unconfirmed first acquisition.")
    used = cap.before_strategy(
        old,
        previous.live,
        (report,),
        lane=1,
        approved=approved,
        ledger=previous.ledger,
        at=report.checked,
    )
    if sealed is None and not old.reserve.covers(used):
        raise PermissionError("Insufficient recovery reserve.")
    remaining = old.reserve
    normal = old.normal
    retained = None
    if sealed is None:
        remaining = cap.Requests(
            store=old.reserve.store - used.store,
            reviews=old.reserve.reviews - used.reviews,
            itad=old.reserve.itad - used.itad,
        )
    else:
        retained = cap.SealedSources(
            allocation=approved,
            plan=previous.live[0].plan,
            report=report,
            sealed=sealed,
            licenses=licenses,
        )
        normal = cap.amounts(old.lanes[1].calls())
    charged = frozenset(row.permit for row in report.trace.receipts)
    if len(charged) != used.contacts.total:
        raise PermissionError("Duplicated receipt.")
    ledger = digest(
        [
            "closed-acquisition-v1" if sealed is None else "retained-acquisition-v1",
            old.key,
            old.ledger,
            closure,
            permission,
            report.receipt,
            cap.inventory(charged),
        ]
    )
    live: list[cap.Snapshot] = []
    lanes: list[cap.Lane] = []
    for i, (snap, lane, plan) in enumerate(
        zip(previous.live, old.lanes, plans, strict=True)
    ):
        prior = snap.plan
        if (
            prior.owner != plan.owner
            or prior.study == plan.study
            or prior.approval == plan.approval
            or prior.run == plan.run
            or prior.version != plan.version
            or prior.target.sample == plan.target.sample
            or prior.target.steam != plan.target.steam
            or prior.target.title != plan.target.title
            or plan.opens <= report.checked
        ):
            raise PermissionError("Changed target or stale authorization.")
        state = replace(snap, plan=plan)
        if i == 0:
            state = replace(
                state,
                permits=snap.permits | charged,
                prior=combine(snap.prior, used.contacts),
            )
        live.append(state)
        # All six contacts move to prior usage. Only a failed acquisition
        # needs new capacity and consumes a dedicated recovery allowance.
        lanes.append(
            lane.model_copy(
                update={
                    "plan": plan.key,
                    "prior": state.prior,
                    "issued": len(state.permits),
                    "inventory_key": cap.inventory(state.permits),
                    "normal_ceiling": lane.normal_ceiling
                    + (0 if i or retained is not None else used.contacts.total),
                    "retained": None if i else retained,
                }
            )
        )
    inventory = cap.inventory(frozenset(p for state in live for p in state.permits))
    fresh = old.model_copy(
        update={
            "lanes": tuple(lanes),
            "prior_permits": inventory,
            "reserve": remaining,
            "normal": normal,
            "ledger": ledger,
            "rationale": digest([old.rationale, closure, permission]),
        }
    )
    after = cap.budget(fresh, tuple(live), approved=fresh.key, ledger=ledger)
    before = cap.budget(old, previous.live, approved=approved, ledger=previous.ledger)
    if after != before or fresh.maximum != old.maximum or not old.normal.covers(normal):
        raise PermissionError("Source ceiling changed.")
    return SourceReview(fresh, tuple(live), ledger)
