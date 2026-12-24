"""Plan and reconcile screened Steam/ITAD requests without a new token cycle.

The restricted host supplies independent ledger, plan, mapping, citation and
screening pins. It must verify custody and permissions separately. Neither
a quote nor a matched transport trace can authorize a call or reuse content.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_capacity import (
    combine,
    cost,
    within,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    Route,
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_recovery import (
    Contacts,
    Count,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Attempt,
    Call,
    Trace,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_capabilities import Plan
from .experiment_directory import Directory, Rules, Screening, screen
from .experiment_handover import ROOT
from .experiment_permissions import License

# A completed prefix covers the entire four-stream root and an unresolved
# token application. The latter costs one full cycle but has one permit.
_PREFIX = cost(ROOT)
_EMPTY = "0" * 64
_STORE = tuple(item for item in CALLS if item.provider == "steam")
_PRICES = tuple(c for c in CALLS if c.provider == "itad")


class Requests(Frozen):
    store: Count
    reviews: Count
    itad: Count

    @property
    def contacts(self) -> Contacts:
        n = self.store + self.reviews + self.itad
        return Contacts(groups=0, business=n, verification=0, total=n)

    def covers(self, other: Requests) -> bool:
        return (
            other.store <= self.store
            and other.reviews <= self.reviews
            and other.itad <= self.itad
        )


class Lane(Frozen):
    plan: Hash
    # A completed prefix pays for its root once. A verified native mapping
    # skips only lookup. Neither can remove history or a reference.
    completed: Hash | None
    mapping: Hash | None
    references: int = Field(strict=True, ge=1, le=3)
    prior: Contacts
    issued: Count
    inventory_key: Hash
    original_cutoff: datetime | None
    # Normal business only. The shared reserve needs a fresh allocation
    # before it can be assigned to any individual sample.
    normal_ceiling: Count
    retained: SealedSources | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    # Only an explicitly reviewed second-lane citation may omit physical
    # root requests. Its source time is never the clock for a new grant.
    reused_at: datetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    # A closed history and one comparison store projection. Never reissue
    # these permits or count them as contacts in the replacement window.
    comparison_receipt: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    def remaining(self) -> tuple[Call, ...]:
        if self.comparison_receipt is not None:
            if self.reused_at is None or self.references != 1:
                raise ValueError("Wrong comparison prefix.")
            # A signed review set closes the four calls after the paid prefix.
            return () if self.retained is not None else contacts(self.path[-4:])
        if self.retained is not None:
            return ()
        if self.reused_at is not None:
            return tuple(c for c in self.calls() if c.group or c.stage == "history")
        return self.calls()

    @property
    def path(self) -> Route:
        return route(
            completed=self.completed is not None,
            mapped=self.mapping is not None,
            references=self.references,
        )

    def calls(self) -> tuple[Call, ...]:
        if self.completed is not None and self.mapping is None:
            root = tuple(c for c in _PRICES if c.stage == "history")
        else:
            root = _STORE + tuple(
                c for c in _PRICES if self.mapping is None or c.stage != "lookup"
            )
        expected = root + tuple(
            c.model_copy(update={"group": group})
            for group in range(1, self.references + 1)
            for c in _STORE
        )
        if contacts(self.path) != expected:
            raise ValueError("Lane and database sources differ.")
        return expected


class Allocation(Frozen):
    version: Literal["native-source-allocation-v1"]
    batch: Hash
    previous: Contacts
    ledger: Hash
    prior_permits: Hash
    rationale: Hash
    lanes: tuple[Lane, ...] = Field(min_length=1, max_length=64)
    normal: Requests
    reserve: Requests
    maximum: Contacts

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Snapshot:
    """Current restricted read. Missing or revoked pins cannot remove a request."""

    plan: Plan
    prior: Contacts
    completed: Hash | None
    mapping: Hash | None
    permits: frozenset[UUID]
    # Original collection generation, known after fresh target collection
    # or supplied with a verified completed reference.
    generated: datetime | None


def inventory(permits: frozenset[UUID]) -> Hash:
    if type(permits) is not frozenset or any(
        type(p) is not UUID or not p.int for p in permits
    ):
        raise ValueError("Unverified permit keys.")
    return digest(sorted(map(str, permits)))


def _history(lane: Lane, state: Snapshot) -> None:
    prior = lane.prior
    if (
        inventory(state.permits) != lane.inventory_key
        or len(state.permits) != lane.issued
        or not prior.business <= lane.issued <= prior.total - prior.verification
    ):
        raise ValueError("Different historical permit count.")
    if state.generated is not None:
        require_utc(state.generated)
    if lane.completed is None:
        if lane.original_cutoff is not None:
            raise ValueError("Unexpected historical cutoff.")
        return
    if lane.original_cutoff is not None:
        require_utc(lane.original_cutoff)
    if (
        state.generated is None
        or lane.original_cutoff != state.generated
        or state.generated > state.plan.opens
        or prior.groups <= _PREFIX.groups
        or prior.business - prior.groups < _PREFIX.business - _PREFIX.groups
        or lane.issued < prior.business + 3 * _PREFIX.groups
        or lane.issued > prior.total - prior.verification - 3
    ):
        raise ValueError("Missing completed root or prior unresolved cycle.")


def amounts(calls: tuple[Call, ...]) -> Requests:
    return Requests(
        store=sum(c.stage == "store" for c in calls),
        reviews=sum(c.provider == "steam" and c.stage != "store" for c in calls),
        itad=sum(c.provider == "itad" for c in calls),
    )


def budget(
    order: Allocation,
    live: tuple[Snapshot, ...],
    *,
    approved: Hash,
    ledger: Hash,
) -> Contacts:
    """Before acquisition, reserve all reference slots plus shared recovery once."""
    if (
        order.key != approved
        or order.ledger != ledger
        or _EMPTY in (ledger, order.rationale, order.prior_permits)
        or Allocation.model_validate_json(order.model_dump_json()) != order
        or len(live) != len(order.lanes)
    ):
        raise PermissionError("Changed allocation or incomplete source inventory.")
    owner = live[0].plan.owner
    subjects: set[int] = set()
    identifiers = {owner, live[0].plan.study}
    pins = {_EMPTY}
    permits: set[UUID] = set()
    for lane, state in zip(order.lanes, live, strict=True):
        plan = state.plan
        plan.check(lane.plan)
        _history(lane, state)
        reused = lane.reused_at
        if reused is not None:
            require_utc(reused)
            if (
                len(subjects) != 1
                or lane.completed is not None
                or lane.mapping is not None
                or lane.references != 1
                or reused >= plan.opens
                or state.generated not in (None, reused)
            ):
                raise ValueError("Wrong scope for previously collected evidence.")
        if lane.retained is not None:
            if reused is None:
                if subjects or lane.completed is None:
                    raise ValueError("Only a completed first lane can cite a strategy.")
            elif lane.comparison_receipt is None:
                raise ValueError("Missing second-lane comparison prefix.")
            lane.retained.verify(lane, state)
        if permits.intersection(state.permits):
            raise ValueError("Permit reused across prior lanes.")
        permits.update(state.permits)
        if not plan.target.notice:
            raise ValueError("Missing prior release evidence.")
        pin = lane.mapping if lane.completed is None else lane.completed
        if (
            plan.version != "steam-originals-v1"
            or plan.batch != order.batch
            or plan.owner != owner
            or plan.study != live[0].plan.study
            or plan.target.steam in subjects
            or plan.target.sample in identifiers
            or plan.run in identifiers
            or state.prior != lane.prior
            or state.completed != lane.completed
            or state.mapping != lane.mapping
            or pin in pins
            or (lane.completed is not None and lane.mapping is not None)
            or lane.prior.verification < plan.target.notice.verification_count
            or lane.prior.business + len(lane.remaining()) > lane.normal_ceiling
        ):
            raise ValueError("Unbound source history or incomplete lane allowance.")
        subjects.add(plan.target.steam)
        identifiers.update((plan.target.sample, plan.run))
        if pin is not None:
            pins.add(pin)

    used = combine(*(lane.prior for lane in order.lanes))
    required = amounts(tuple(c for lane in order.lanes for c in lane.remaining()))
    total = combine(used, required.contacts, order.reserve.contacts)
    if (
        inventory(frozenset(permits)) != order.prior_permits
        or not within(used, order.previous)
        or not order.normal.covers(required)
        or order.maximum.groups != used.groups
        or order.maximum.verification != used.verification
        or not order.reserve.store
        or order.reserve.reviews < len(_STORE) - 1
        or not order.reserve.itad
        or not within(total, order.maximum)
    ):
        raise ValueError("Incomplete provider path or recovery margin.")
    return total


@dataclass(frozen=True, repr=False)
class Report:
    """A closed transport inventory with an independently read screening decision."""

    rules: Rules
    directory: Directory
    review: Screening
    approved_method: Hash
    current_method: Hash
    reviewed: Hash
    checked: datetime
    trace: Trace
    receipt: Hash
    inherited: Annotated[Trace | None, Field(exclude_if=lambda v: v is None)] = None

    @property
    def evidence(self) -> tuple[Attempt, ...]:
        """Evidence order includes originals. Only trace is a current charge."""
        prior = self.inherited.receipts if self.inherited is not None else ()
        return prior + self.trace.receipts

    def selected(self, plan: Plan, at: datetime) -> tuple[int, ...]:
        choices = screen(
            plan,
            self.rules,
            self.directory,
            self.review,
            approved=self.approved_method,
            current=self.current_method,
            reviewed=self.reviewed,
            at=at,
        )
        return tuple(c.steam for c in choices if c.reason == "keep")


class SealedSources(Frozen):
    """Physical calls stay on their original allocation and clock, once only."""

    allocation: Hash
    plan: Plan
    report: Report = Field(repr=False)
    sealed: datetime
    # Both identities are pinned by their own order and the new allocation.
    # Earlier transport-only inventories remain readable, never a use grant.
    licenses: tuple[License, License] | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    # SC155 pins the predecessor strategy proposal's target collection.
    collection: Hash | None = Field(default=None, exclude_if=lambda v: v is None)

    def verify(self, lane: Lane, state: Snapshot) -> None:
        r, plan = self.report, self.plan
        current = state.plan
        plan.check(r.rules.plan)
        require_utc(self.sealed)
        permits = frozenset(row.permit for row in r.trace.receipts)
        # Match the physical calls against the predecessor route. Its own
        # permits are spent, even before the new root has been reconstructed.
        historical = lane.model_copy(update={"retained": None})
        if (
            self.allocation == _EMPTY
            or (self.collection is None) != (lane.reused_at is None)
            or self.collection == _EMPTY
            or plan.version != current.version
            or plan.batch != current.batch
            or plan.owner != current.owner
            or plan.study == current.study
            or plan.approval == current.approval
            or plan.run == current.run
            or plan.target.sample == current.target.sample
            or plan.target.title != current.target.title
            or plan.target.steam != current.target.steam
            or not plan.opens <= r.checked <= self.sealed < plan.closes
            or self.sealed >= current.opens
            or not permits.issubset(state.permits)
            or len(permits) != len(historical.remaining())
            or r.rules.cutoff != (lane.reused_at or state.generated)
            or r.trace.study != plan.study
            or r.trace.sample != plan.target.sample
            or r.trace.owner != plan.owner
            or r.trace.approval != plan.approval
            or r.receipt != r.trace.key
            or any(s.expires <= self.sealed for s in plan.sources)
            or any(s.expires < current.closes for s in current.sources)
        ):
            raise PermissionError("Different original strategy or source custody.")
        picked = r.selected(plan, r.checked)
        if len(picked) != lane.references:
            raise ValueError("Changed original comparison count.")
        _physical(
            self.allocation,
            historical,
            plan,
            r,
            picked,
            state.permits.difference(permits),
        )

    def confirm(self, current: Report, picks: tuple[int, ...]) -> None:
        old = self.report
        assessments = current.review.assessments
        if (
            current.trace != old.trace
            or current.inherited != old.inherited
            or current.receipt != old.receipt
            or current.directory.entries != old.directory.entries
            or current.rules.method != old.rules.method
            or current.rules.criteria != old.rules.criteria
            or current.rules.origin != old.rules.origin
            or current.rules.target_features != old.rules.target_features
            or current.rules.cutoff != old.rules.cutoff
            or picks != old.selected(self.plan, old.checked)
            or tuple(a.model_dump(exclude={"expires"}) for a in assessments)
            != tuple(a.model_dump(exclude={"expires"}) for a in old.review.assessments)
        ):
            raise PermissionError("Changed screening, evidence or prior trace.")


def binding(
    order: Allocation,
    lane: Lane,
    subject: int,
    call: Call,
    reviewed: Hash | None,
    *,
    cutoff: datetime | None = None,
) -> Hash:
    if lane.retained is not None:
        raise PermissionError("A retained comparison cannot issue permits.")
    return _binding(order.key, lane, lane.plan, subject, call, reviewed, cutoff)


def _binding(
    allocation: Hash,
    lane: Lane,
    plan: Hash,
    subject: int,
    call: Call,
    reviewed: Hash | None,
    cutoff: datetime | None,
) -> Hash:
    """Only history needs generation time. References bind the later screen."""
    if (call.stage == "history") != (cutoff is not None):
        raise ValueError("Missing or extraneous history cutoff.")
    if cutoff is not None:
        require_utc(cutoff)
    # One turn owns one checkpoint. Its scope commits to every physical
    # request in order, while each stage retains a distinct permit and cap.
    path = lane.path
    position = path[lane.calls().index(call)]
    lo, hi = next((a, b) for a, b, _ in TURNS if a <= position <= b)
    members = tuple(range(lo, hi + 1))
    return digest(
        [
            "native-source-turn-v1",
            allocation,
            plan,
            subject,
            reviewed,
            cutoff.isoformat() if cutoff else None,
            members,
            [item.model_dump(mode="json") for item in contacts(members)],
        ]
    )


def reconcile(
    order: Allocation,
    live: tuple[Snapshot, ...],
    reports: tuple[Report, ...],
    *,
    approved: Hash,
    ledger: Hash,
    at: datetime,
) -> Requests:
    """Final readback always requires every lane, including the review inputs."""
    if len(reports) != len(order.lanes):
        raise ValueError("Incomplete final source inventory.")
    return _match(order, live, reports, approved=approved, ledger=ledger, at=at)


def before_strategy(
    order: Allocation,
    live: tuple[Snapshot, ...],
    reports: tuple[Report, ...],
    *,
    lane: int,
    approved: Hash,
    ledger: Hash,
    at: datetime,
) -> Requests:
    """Read back the full executed prefix without collecting a later sample.

    The entire allocation and old account history remain mandatory. This
    cannot serve as a closure receipt or authorize an external request.
    """
    require_utc(at)
    if (
        type(lane) is not int
        or not 1 <= lane == len(reports) <= len(live)
        or len(live) != len(order.lanes)
        or any(s.generated is not None and not s.completed for s in live[lane:])
    ):
        raise PermissionError("Missing, premature or out-of-order lane.")
    plan = live[lane - 1].plan
    last = reports[-1]
    if not plan.opens <= last.checked <= at < plan.closes or any(
        source.expires <= at for source in plan.sources
    ):
        raise PermissionError("Inactive lane or terms.")
    last.selected(plan, at)
    return _match(order, live, reports, approved=approved, ledger=ledger, at=at)


def prior_lanes(
    order: Allocation,
    live: tuple[Snapshot, ...],
    reports: tuple[Report, ...],
    *,
    lane: int,
    approved: Hash,
    ledger: Hash,
    at: datetime,
) -> None:
    """Reconcile the already sealed lanes before spending the next history call."""
    if type(lane) is not int or not 1 <= lane == len(reports) + 1 <= len(live):
        raise PermissionError("Missing preceding collection or wrong lane.")
    _match(order, live, reports, approved=approved, ledger=ledger, at=at)


def _match(
    order: Allocation,
    live: tuple[Snapshot, ...],
    reports: tuple[Report, ...],
    *,
    approved: Hash,
    ledger: Hash,
    at: datetime,
) -> Requests:
    """Match one physical permit per stage, including all prior permits."""
    budget(order, live, approved=approved, ledger=ledger)
    require_utc(at)
    seen = {p for state in live for p in state.permits}
    actual: list[Call] = []
    n = len(reports)
    for lane, state, report in zip(order.lanes[:n], live[:n], reports, strict=True):
        plan, trace = state.plan, report.trace
        picks = report.selected(plan, report.checked)
        if (
            # A frozen path includes exactly the selected comparisons. Do not
            # silently exchange an incomplete route for a shorter protocol.
            len(picks) != lane.references
            or state.generated is None
            or state.generated != report.rules.cutoff
            or (
                lane.completed is None
                and state.generated < plan.opens
                and state.generated != lane.reused_at
            )
            or Trace.model_validate_json(trace.model_dump_json()) != trace
            or not trace.receipts
            or trace.owner != plan.owner
            or (
                lane.retained is None
                and (
                    trace.study != plan.study
                    or trace.sample != plan.target.sample
                    or trace.approval != plan.approval
                )
            )
            or not plan.opens <= report.checked < plan.closes
            or report.checked > at
            or any(s.expires <= report.checked for s in plan.sources)
        ):
            raise PermissionError("Wrong subject, permission, window or comparison.")
        if lane.retained is not None:
            lane.retained.confirm(report, picks)
            continue
        _physical(order.key, lane, plan, report, picks, seen)
        seen.update(r.permit for r in trace.receipts)
        actual.extend(lane.remaining())
    return amounts(tuple(actual))


def _physical(
    allocation: Hash,
    lane: Lane,
    plan: Plan,
    report: Report,
    picks: tuple[int, ...],
    seen: set[UUID] | frozenset[UUID],
) -> None:
    trace = report.trace
    calls = lane.remaining() if lane.reused_at is not None else lane.calls()
    bound = (plan.target.steam, *picks)
    old = report.inherited
    if (old is None) != (lane.comparison_receipt is None):
        raise ValueError("Missing or unexpected inherited source calls.")
    if old is not None:
        if (
            old.key != lane.comparison_receipt
            or old.owner != plan.owner
            or old.study == plan.study
            or old.sample == plan.target.sample
            or tuple(r.call for r in old.receipts) != contacts(lane.path[-6:-4])
            or not {r.permit for r in old.receipts} <= seen
            or any(
                not r.confirmed
                or not r.received
                or r.observed is None
                or not report.rules.cutoff <= r.issued <= r.observed < plan.opens
                for r in old.receipts
            )
        ):
            raise ValueError("Unrelated or unverified comparison history.")
    if tuple(item.call for item in trace.receipts) != calls:
        raise ValueError("Source permit order differs from the approved route.")
    trace.compare(
        calls=calls,
        expected=report.receipt,
        bindings=tuple(
            _binding(
                allocation,
                lane,
                plan.key,
                bound[c.group],
                c,
                report.reviewed if c.group else None,
                report.rules.cutoff if c.stage == "history" else None,
            )
            for c in calls
        ),
        seen=set(seen),
        start=plan.opens,
        end=report.checked,
    )
    for row in trace.receipts:
        if row.call.group:
            if row.issued < report.review.reviewed:
                raise ValueError("Reference opened before screening.")
        elif row.call.stage == "history":
            if row.issued < report.rules.cutoff:
                raise ValueError("History opened before collection.")
        elif row.observed is None or row.observed > report.rules.cutoff:
            raise ValueError("Target collected before all root responses.")
