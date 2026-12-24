"""Dispatch bindings for the approved Steam and price source route.

The host verifies current custody, eligibility and the independent screening
decision. Recheck the sealed route and exact request here before using the
collector, including on recovery. No response or secret enters these objects.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import JointScope, Stream
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_history_contract import HistoryRequest
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

from .experiment_directory import Directory, Rules, Screening, screen
from .experiment_native import STEAM, _scope
from .experiment_native_capacity import Allocation, Snapshot, binding, budget

if TYPE_CHECKING:
    from .experiment_bridge import Worker


@dataclass(frozen=True, repr=False)
class Selection:
    rules: Rules
    directory: Directory
    review: Screening
    approved_method: Hash
    current_method: Hash
    reviewed: Hash


@dataclass(frozen=True, repr=False)
class Route:
    allocation: Allocation
    inventory: tuple[Snapshot, ...]
    ledger: Hash
    registration: Hash
    ticket: UUID
    selection: Selection | None = None
    mapping: NativePriceBinding | None = None
    history_request: Hash | None = None
    quote: ItadBinding | NativePriceBinding | None = None

    def subject(self, w: Worker, first: int) -> tuple[Snapshot, int, str]:
        """Resolve the permitted subject from the approved physical step."""
        packet = w.bridge.registration
        signed = packet.continuation
        i = w.ticket.lane - 1
        at = w.bridge.clock()
        require_utc(at)
        if (
            signed is None
            or self.registration != packet.seal
            or self.ticket != w.ticket.ticket
            or not 0 <= i < len(self.inventory)
            or type(first) is not int
            or w.ticket.stopped is not None
            or not w.ticket.opens
            <= at
            < min(w.ticket.deadline, w.lease.until, signed.until)
            or tuple(lane.path for lane in self.allocation.lanes) != signed.paths
        ):
            raise PermissionError("Wrong or expired continuation grant.")
        turn(signed.paths[i], first)
        budget(
            self.allocation,
            self.inventory,
            approved=signed.allocation,
            ledger=self.ledger,
        )
        snap = self.inventory[i]
        plan = snap.plan
        order = packet.order
        if i == 1:
            lane = self.allocation.lanes[i]
            if (lane.retained is None) != (packet.dispatch_retry is None) or (
                lane.retained is not None
                and (
                    packet.comparison is None
                    or packet.comparison.receipt != lane.comparison_receipt
                    or packet.effective_path(2)
                )
            ):
                raise PermissionError("Unbound retained comparison route.")
        if (
            plan.target != packet.targets[i]
            or plan.owner != order.owner
            or plan.study != order.rules.study
            or plan.approval != order.approval
            or (plan.opens, plan.closes) != (order.opens, order.closes)
            or not plan.opens <= at < plan.closes
            or any(s.expires < plan.closes for s in plan.sources)
        ):
            raise PermissionError("Changed plan or grant.")
        group = contacts((first,))[0].group
        if not group:
            return snap, plan.target.steam, plan.target.title
        decision = self.selection
        if decision is None or decision.rules.cutoff != snap.generated:
            raise PermissionError("Missing selection or cutoff.")
        chosen = tuple(
            c.steam
            for c in screen(
                plan,
                decision.rules,
                decision.directory,
                decision.review,
                approved=decision.approved_method,
                current=decision.current_method,
                reviewed=decision.reviewed,
                at=at,
            )
            if c.reason == "keep"
        )
        if (
            len(chosen) != self.allocation.lanes[i].references
            or not plan.opens <= decision.review.reviewed <= at
        ):
            raise PermissionError("Unapproved comparison set.")
        subject = chosen[group - 1]
        name = next(e.name for e in decision.directory.entries if e.steam == subject)
        return snap, subject, name

    def _mapped(self, snap: Snapshot, app: int) -> bool:
        if self.mapping is None:
            return snap.mapping is None
        return (
            self.mapping.native_identity == "steam"
            and self.mapping.steam_app_id == app
            and self.mapping.selection_revision == 1
            and digest(self.mapping.model_dump(mode="json")) == snap.mapping
        )

    def proof(
        self,
        w: Worker,
        first: int,
        stream: Stream,
        *,
        scope: JointScope | None = None,
        steam: int | None = None,
        history: HistoryRequest | None = None,
    ) -> Hash:
        app, cutoff = self.validate_target(
            w, first, stream, scope=scope, steam=steam, history=history
        )
        call = contacts((first,))[0]
        return binding(
            self.allocation,
            self.allocation.lanes[w.ticket.lane - 1],
            app,
            call,
            self.selection.reviewed if call.group and self.selection else None,
            cutoff=cutoff,
        )

    def validate_target(
        self,
        w: Worker,
        first: int,
        stream: Stream,
        *,
        scope: JointScope | None = None,
        steam: int | None = None,
        history: HistoryRequest | None = None,
    ) -> tuple[int, datetime | None]:
        """Verify identity and rights without granting a new source permit."""
        snap, app, name = self.subject(w, first)
        call = contacts((first,))[0]
        cutoff: datetime | None = None
        if call.provider == "steam":
            if (
                steam is not None
                or history is not None
                or scope is None
                or stream
                != ("steam_store" if call.stage == "store" else "steam_reviews")
                or _scope(scope, STEAM, snap.plan.closes) != str(app)
                or not all(u.model_text for u in scope.use_versions)
                or scope.research_object.title != name
                or scope.purchase_selection is not None
            ):
                raise PermissionError("Different store, title or review scope.")
        elif stream != "itad" or scope is not None:
            raise PermissionError("Unexpected source.")
        elif first == HISTORY:
            cutoff = snap.generated
            if (
                steam is not None
                or cutoff is None
                or history is None
                or self.history_request != history.sha256
                or history.binding.steam_app_id != app
                or history.binding != self.quote
                or history.binding.selection_revision != 1
                or (snap.completed is None)
                != isinstance(history.binding, NativePriceBinding)
                or not self._mapped(snap, app)
                or (self.mapping is not None and self.mapping != history.binding)
                or history.window_end != cutoff
                or history.window_start != cutoff - timedelta(days=365)
                or history.baseline_lookback_days > 30
            ):
                raise PermissionError("Different history target or cutoff.")
        elif (
            history is not None
            or type(steam) is not int
            or steam != app
            or not self._mapped(snap, app)
        ):
            raise PermissionError("Different price mapping.")
        return app, cutoff
