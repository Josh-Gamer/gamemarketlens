"""Replay a fresh Steam lane following an independently closed cited sample.

The source reader and reviewer supply approved originals. Store only their
references in the two source marks. This reducer never grants a source call,
a model turn, an inventory approval or authority to enter another lane.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as scoring,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_frozen_match import (
    original_inputs,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    after_root,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
    replay,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

from .experiment_comparison_prefix import PaidComparison
from .experiment_native import REQUIRED, _scope
from .experiment_native_capacity import Report, before_strategy, binding, prior_lanes
from .experiment_native_strategy import Result, _reports
from .experiment_prefix_decision import SourceReview
from .experiment_projection_citation import original
from .experiment_supplement import steam_receipts


def _ordered(trace: Trace) -> bool:
    rows = trace.receipts
    return all(
        first.observed is not None and first.observed <= later.issued
        for first, later in zip(rows, rows[1:], strict=False)
    )


def bind(
    reg: Registration,
    previous: tuple[Hash, ...],
    earlier: tuple[Report, ...],
    sources: SourceReview,
    at: datetime,
) -> Hash:
    """Bind the independently verified terminal heads and prior source reports."""
    require_utc(at)
    n = len(previous)
    link = reg.continuation
    if (
        link is None
        or not 1 <= n < len(reg.targets)
        or len(set(previous)) != n
        or any(not re.fullmatch("[0-9a-f]{64}", h) or h == "0" * 64 for h in previous)
        or not reg.order.opens <= at < link.until
    ):
        raise PermissionError("Missing earlier delivery or expired scope.")
    sources.bind(reg)
    prior_lanes(
        sources.order,
        sources.live,
        earlier,
        lane=n + 1,
        approved=link.allocation,
        ledger=sources.ledger,
        at=at,
    )
    return digest(
        [
            "native-fresh-lane-v1",
            reg.seal,
            previous,
            _reports(earlier),
            sources.live[n].plan.key,
            at.isoformat(),
        ]
    )


@dataclass(frozen=True, repr=False)
class FreshLane:
    registration: Registration
    previous: tuple[Hash, ...]
    earlier: tuple[Report, ...]
    sources: SourceReview
    data: Collection
    trace: Trace
    # Only a replay from the three sealed documents supplies this commitment.
    # The old mark covers their former grants, not the reissued purpose.
    rebound: Hash | None = None
    prefix: PaidComparison | None = None
    # Only the handoff from the signed inventory to the projected inputs.
    frozen_inputs: Inputs | None = None

    def root(self, ticket: Ticket, at: datetime, *, synthetic: bool) -> Checkpoint:
        """Verify the independently assembled target and exact ordered permits."""
        require_utc(at)
        reg, data, trace = self.registration, self.data, self.trace
        ticket.schedule(reg.order)
        if (
            ticket.lane != len(self.previous) + 1
            or ticket.references(reg) != reg.second_prefix
            or (reg.third is not None) != bool(self.prefix and self.prefix.third)
            or (self.prefix.pin if self.prefix else None) != reg.comparison
            or ticket.binding
            != bind(reg, self.previous, self.earlier, self.sources, ticket.opens)
            or not ticket.opens <= at < ticket.deadline
            or data.generated > at
            or (reg.citation is None and data.generated < ticket.opens)
        ):
            raise PermissionError("Wrong target lane or clock.")
        i = ticket.lane - 1
        state = self.sources.live[i]
        lane = self.sources.order.lanes[i]
        plan = state.plan
        target = plan.target
        calls = tuple(c for c in lane.calls() if not c.group and c.stage != "history")
        receipts = trace.receipts
        if (
            state.generated != data.generated
            or (data.owner, data.study, data.sample, data.run)
            != (plan.owner, plan.study, target.sample, plan.run)
            or (
                reg.citation is None
                and (trace.owner, trace.study, trace.sample, trace.approval)
                != (plan.owner, plan.study, target.sample, plan.approval)
            )
            or _scope(data.descriptor.scope, REQUIRED, plan.closes) != str(target.steam)
            or data.descriptor.scope.research_object.title != target.title
            or tuple(r.call for r in receipts) != calls
            or not _ordered(trace)
            or not all(r.received for r in receipts)
        ):
            raise PermissionError("Different collection or source clock.")
        item = reg.citation
        if item is not None:
            original(reg, ticket, trace, state.permits, retained=lane.retained)
            if (
                lane.reused_at != data.generated
                or item.cutoff != data.generated
                or self.rebound != data.key
            ):
                raise PermissionError("Different retained collection or price cutoff.")
        else:
            if self.rebound is not None or at - receipts[0].issued >= timedelta(
                seconds=reg.acquisition_seconds
            ):
                raise PermissionError("Expired collection.")
            seen = {p for s in self.sources.live for p in s.permits}
            for report in self.earlier:
                seen.update(r.permit for r in report.trace.receipts)
            trace.compare(
                calls,
                expected=trace.key,
                seen=seen,
                start=ticket.opens,
                end=data.generated,
                bindings=tuple(
                    binding(self.sources.order, lane, target.steam, c, None)
                    for c in calls
                ),
            )
        rows = data.resolve(
            expected=data.key, deadline=plan.closes, synthetic=synthetic
        )
        if tuple(r.source.stream for r in rows) != REQUIRED:
            raise PermissionError("Missing substantive target sources.")
        store, reviews, prices = rows
        steam_receipts(store, reviews, receipts[:5])
        quote = prices.prices
        if (
            not quote
            or not isinstance(quote.binding, NativePriceBinding)
            or quote.binding.native_identity != "steam"
            or quote.binding.steam_app_id != target.steam
            or quote.binding.selection_revision != 1
            or quote.binding.itad_id != data.descriptor.scope.bindings[-1].provider_id
            or not any(f.model_eligible for f in prices.facts)
            or (
                state.mapping is not None
                and digest(quote.binding.model_dump(mode="json")) != state.mapping
            )
        ):
            raise PermissionError("Missing target pricing.")
        proof = (
            item.proof
            if item is not None
            else digest(
                [
                    "native-root-mark-v1",
                    str(ticket.ticket),
                    ticket.binding,
                    data.key,
                    trace.key,
                ]
            )
        )
        return Checkpoint("collection", ticket.binding, proof, proof.encode("ascii"))

    def original(
        self, journal: Journal, policy: ResearchCostPolicy, answers: list[Answer]
    ) -> Action | JointReportExport:
        data = self.data
        if self.prefix is not None:
            if (
                answers
                or journal.ticket.lane != 2
                or journal.references != self.registration.second_prefix
                or journal.ticket.references(self.registration) != journal.references
            ):
                raise PermissionError("Wrong paid control prefix.")
            result = self.prefix.replay(
                self.registration, data, synthetic=policy.synthetic
            )
            answers.extend(self.prefix.answers)
            return result
        if journal.references or self.registration.comparison is not None:
            raise PermissionError("Missing paid control prefix.")
        return replay(
            journal,
            data.sample,
            data.root(
                expected=data.key,
                deadline=self.registration.order.closes,
                synthetic=policy.synthetic,
            ),
            policy,
            1,
            2,
            answers,
        )

    def decide(
        self,
        journal: Journal,
        policy: ResearchCostPolicy,
        *,
        root: Hash,
        result: Result | None = None,
        strategy: Hash | None = None,
        inventory: Hash | None = None,
    ) -> Action | Need | Checkpoint | Case:
        """Return only the next deterministic step after independent source checks."""
        reg, data = self.registration, self.data
        marks, ticket = journal.checkpoints, journal.ticket
        if (
            not marks
            or journal.references != ticket.references(reg)
            or marks[0].evidence != root
            or marks[0].content != root.encode("ascii")
            or self.root(ticket, marks[0].recorded, synthetic=policy.synthetic).proof
            != root
            or (len(marks) > 2) != (inventory is not None)
            or (self.frozen_inputs is not None)
            != (ticket.lane == 2 and reg.frozen is not None and len(marks) == 3)
            or (result is None) != (strategy is None)
        ):
            raise PermissionError("Unreviewed native target or inventory.")
        answers: list[Answer] = []
        original = self.original(journal, policy, answers)
        if isinstance(original, Action):
            if result is not None or len(marks) != 1:
                raise PermissionError("Premature strategy.")
            return original
        if result is None:
            if len(marks) != 1 or journal.position != 2:
                raise PermissionError("Missing strategy approval.")
            return Need("strategy", journal.head, original)

        link = reg.continuation
        prior = journal.head if len(marks) == 1 else marks[1].prior
        pin = reg.third
        if pin is not None:
            if (
                not result.reports
                or len(marks) < 2
                or marks[0].evidence != pin.root
                or result.strategy.at != pin.checked
                or result.report.checked != marks[1].recorded
                or result.report.receipt != pin.receipt
            ):
                raise PermissionError("Changed third-answer strategy.")
            expected = pin.strategy_proof
        else:
            expected = result.attestation(
                reg.seal, ticket.ticket, prior, data, original
            )
        finished = (
            self.prefix.pin.completed if self.prefix else journal.steps[1].completed
        )
        reports, custody = result.reports, result.strategy
        checked = result.report.checked if pin is not None else custody.at
        if (
            link is None
            or expected != strategy
            or not reports
            or reports[:-1] != self.earlier
            or custody.target_kind != "fresh"
            or finished is None
            or custody.collection != data.key
            or not ticket.opens <= checked < ticket.deadline
            or result.report.inherited != (self.prefix.trace if self.prefix else None)
            or not _ordered(result.report.trace)
        ):
            raise PermissionError("Different comparison authority.")
        before_strategy(
            self.sources.order,
            self.sources.live,
            reports,
            lane=ticket.lane,
            approved=link.allocation,
            ledger=self.sources.ledger,
            at=checked,
        )
        trace = result.report.evidence
        current = () if reg.citation is not None else self.trace.receipts
        n = len(current)
        history = custody.captured.histories
        if len(trace) <= n:
            raise PermissionError("Missing history receipt.")
        observed = trace[n].observed
        lane = self.sources.order.lanes[ticket.lane - 1]
        started = (
            result.report.checked
            if lane.retained is not None
            else result.report.trace.receipts[n].issued
        )
        if (
            trace[:n] != current
            or len(history) != 1
            or not finished <= trace[n].issued <= history[0].snapshot.retrieved_at
            or observed is None
            or history[0].snapshot.retrieved_at > observed
            or history[0].snapshot.response_bytes != trace[n].received
            or history[0].snapshot.request.window_end != data.generated
            or checked - started >= timedelta(seconds=reg.acquisition_seconds)
        ):
            raise PermissionError("Changed root or history.")
        result.verify_acquisitions(
            self.sources.live[ticket.lane - 1].plan,
            reg,
            lane.retained,
            synthetic=policy.synthetic,
        )
        custody.validate_original(
            original,
            expected=custody.key,
            deadline=reg.order.closes,
            synthetic=policy.synthetic,
        )
        if len(marks) == 1:
            if journal.position != 2:
                raise PermissionError("Late strategy.")
            return Checkpoint("strategy", prior, expected, expected.encode("ascii"))
        saved = marks[1]
        if (
            saved.evidence != expected
            or saved.content != expected.encode("ascii")
            or not checked <= saved.recorded < ticket.deadline
            or saved.recorded - started
            >= timedelta(seconds=reg.comparison_seal_seconds)
        ):
            raise PermissionError("Unconfirmed comparison.")
        frozen = reg.frozen if ticket.lane == 2 else None
        if inventory is not None:
            scoring.verify_seal(
                marks[2],
                expected=inventory,
                batch=reg.scope,
                rights=reg.order.selections[ticket.lane - 1].evidence_rights,
                collection=frozen.collection if frozen else data.key,
                strategy=frozen.strategy if frozen else custody.key,
            )
        controls = self.frozen_inputs
        if frozen is not None and len(marks) >= 4:
            controls = original_inputs(reg, journal)
        return after_root(
            reg,
            journal,
            data,
            custody.frozen_input(frozen) if frozen else custody,
            (answers[0], answers[1]),
            policy,
            synthetic=policy.synthetic,
            settled_comparison=self.prefix.third if self.prefix else None,
            frozen_inputs=controls,
        )
