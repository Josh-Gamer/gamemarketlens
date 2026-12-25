"""Resolve the precommitted fresh lane only against its actual price and review.

The second target has no historical capture time or price mapping. The Operator
must approve the exact target, cutoff, rights and candidate evidence before any
comparison is opened. A changed plan cannot reuse that decision.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry as SourceMark,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

from .experiment_directory import Assessment, Directory, Entry, Rules, Screening, screen
from .experiment_native import require_history
from .experiment_native_replay import FreshLane
from .experiment_native_request import Route, Selection
from .experiment_native_root import TargetTerms
from .experiment_native_strategy import Reference
from .experiment_source_review import Proposal, Witness

if TYPE_CHECKING:
    from .experiment_cited_sources import Comparisons
    from .experiment_linked_supervisor import Plan


class HistoryRights(Frozen):
    """A single target's approved rolling history policy, before its quote."""

    authorization_reference: str = Field(min_length=1, max_length=160)
    expires_at: datetime
    retention_until: datetime | None
    collection: StrictBool
    storage: StrictBool
    model_metrics: StrictBool
    display: StrictBool
    export: StrictBool
    synthetic: StrictBool

    def resolve(
        self, request: HistoryRequest, now: datetime, end: datetime
    ) -> HistoryUse:
        use = HistoryUse.model_validate(
            {
                **self.model_dump(),
                "version": "strategic-itad-history-use-v2"
                if self.retention_until is None
                else "strategic-itad-history-use-v1",
                "request_sha256": request.sha256,
            }
        )
        require_history(request, use, now, end, self.synthetic)
        return use


class ScreeningBasis(Frozen):
    """Stable official features with an explicit interval of applicability."""

    method: Hash
    permission: Hash
    criteria: Hash
    target_features: tuple[Hash, ...] = Field(min_length=1, max_length=12)
    captured: datetime
    entries: tuple[Entry, ...] = Field(min_length=1, max_length=10)
    facts: tuple[Assessment, ...] = Field(min_length=1, max_length=10)
    through: datetime

    def resolve(self, lane: FreshLane, reviewed: datetime) -> Selection:
        data = lane.data
        plan = lane.sources.live[len(lane.previous)].plan
        at = data.generated
        for stamp in (self.captured, self.through, reviewed, at):
            require_utc(stamp)
        for fact in self.facts:
            require_utc(fact.as_of)
            require_utc(fact.expires)
        citation = lane.registration.citation
        if (
            len({f.evidence for f in self.facts}) != len(self.facts)
            or not plan.opens <= self.captured <= reviewed < plan.closes
            or not at <= reviewed
            or (citation is None and self.captured > at)
            or (citation is not None and at != citation.cutoff)
            or at > self.through
            or any(
                f.as_of > at or f.evidence == "0" * 64 or f.expires <= reviewed
                for f in self.facts
            )
        ):
            raise PermissionError("Uncovered candidate evidence or cutoff.")
        rules = Rules(
            version="comparison-index-v1",
            plan=plan.key,
            origin="project",
            method=self.method,
            permission=self.permission,
            criteria=self.criteria,
            cutoff=at,
            target_features=self.target_features,
            opens=plan.opens,
            until=plan.closes,
        )
        directory = Directory(
            rules=rules.key, captured=self.captured, entries=self.entries
        )
        # Preserve each original observation inside the evidence digest. A
        # fresh as-of judgment is valid only for the endorsed capture.
        collection = data.key
        observations = self.facts
        prior = lane.sources.order.lanes[len(lane.previous)].retained
        if prior is not None:
            if (
                lane.registration.dispatch_retry is None
                or prior.collection is None
                or prior.report.rules.cutoff != at
            ):
                raise PermissionError("Unbound predecessor screening.")
            collection = prior.collection
            # Verify the old signed observation on its original clock. A new
            # term applies only to the current assessment and its own review.
            observations = tuple(
                f.model_copy(update={"expires": old.expires})
                for f, old in zip(
                    self.facts, prior.report.review.assessments, strict=True
                )
            )
        assessment = tuple(
            f.model_copy(
                update={
                    "as_of": at,
                    "evidence": digest(
                        [
                            observed.model_dump(mode="json"),
                            self.through.isoformat(),
                            collection,
                        ]
                    ),
                }
            )
            for f, observed in zip(self.facts, observations, strict=True)
        )
        if prior is not None and tuple(a.evidence for a in assessment) != tuple(
            a.evidence for a in prior.report.review.assessments
        ):
            raise PermissionError("Different original comparison evidence.")
        review = Screening(
            directory=directory.key,
            cutoff=at,
            reviewed=reviewed,
            assessments=assessment,
        )
        return Selection(rules, directory, review, rules.key, rules.key, review.key)


class FreshPlan(Frozen):
    version: Literal["fresh-study-plan-v1"]
    ticket: UUID
    sample: UUID
    root: TargetTerms = Field(repr=False)
    screening: ScreeningBasis = Field(repr=False)
    history: HistoryRights = Field(repr=False)
    scopes: tuple[JointScope, ...] = Field(min_length=1, max_length=3, repr=False)
    grants: tuple[Reference, ...] = Field(min_length=1, max_length=3, repr=False)
    terms: tuple[StrategySourceGrant, ...] = Field(min_length=1, repr=False)
    mapping: NativePriceBinding | None = None
    original_trace: Trace | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    comparison_trace: Trace | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    paid_history_expiry: datetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    # Only the historical report identity. Never a current plan or grant.
    paid_target_run: UUID | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    def proposal(self, lane: FreshLane, ticket: Ticket, at: datetime) -> Proposal:
        data = lane.data
        idx = len(lane.previous)
        if (
            ticket.ticket != self.ticket
            or ticket.lane != idx + 1
            or self.sample != data.sample
            or self.paid_target_run != data.paid_target_run
            or data.descriptor.scope.research_object != self.root.steam.research_object
            or len(self.scopes) != len(self.grants)
            or len(self.grants) != lane.sources.order.lanes[idx].references
        ):
            raise PermissionError("Changed target or scope.")
        self.root.check(lane.sources.live[idx].plan)
        mark = lane.root(ticket, at, synthetic=self.history.synthetic)
        if (citation := lane.registration.citation) is not None:
            if self.original_trace != lane.trace or citation.proof != mark.proof:
                raise PermissionError("Different original source reference.")
            return Proposal.cited(citation, ticket.binding, at)
        return Proposal(
            prior=ticket.binding,
            checked=at,
            scope=data.key,
            receipt=lane.trace.key,
            review=digest(
                [
                    "fresh-terms-v1",
                    lane.registration.seal,
                    str(self.ticket),
                    self.model_dump(mode="json"),
                    data.key,
                    lane.trace.key,
                ]
            ),
            proof=mark.proof,
        )

    def comparisons(
        self, lane: FreshLane, ticket: Ticket, root: Witness | SourceMark, at: datetime
    ) -> Comparisons[Plan]:
        """Recheck current eligibility without changing the sealed price cutoff."""
        from .experiment_cited_sources import Comparisons
        from .experiment_linked_supervisor import Plan

        require_utc(at)
        third = lane.registration.third
        expiry = self.paid_history_expiry
        if expiry is not None:
            require_utc(expiry)
            if third is None or not third.completed < expiry <= self.history.expires_at:
                raise PermissionError("Unbound paid snapshot clock.")
        elif third is not None:
            raise PermissionError("Missing paid snapshot clock.")
        if isinstance(root, SourceMark):
            root.check()
            reviewed = root.recorded
            if (
                third is None
                or root.ticket != ticket.ticket
                or root.prior != ticket.binding
                or (root.kind, root.position, root.seq) != ("collection", 0, 1)
                or not ticket.opens <= reviewed <= at < ticket.deadline
                or root.evidence != third.root
                or root.content != third.root.encode("ascii")
                or self.proposal(lane, ticket, reviewed).proof != third.root
            ):
                raise PermissionError("Unbound historical selection.")
        else:
            if (
                third is not None
                or root.approved is None
                or not root.checked
                <= root.proposed
                <= root.approved
                <= at
                < ticket.deadline
                or self.proposal(lane, ticket, root.checked).values() != root.values()
                or root.prior != ticket.binding
            ):
                raise PermissionError("Unapproved or changed target selection.")
            reviewed = root.approved
        selected = self.screening.resolve(lane, reviewed)
        idx = len(lane.previous)
        inventory = lane.sources.live
        plan = inventory[idx].plan
        picks = screen(
            plan,
            selected.rules,
            selected.directory,
            selected.review,
            approved=selected.approved_method,
            current=selected.current_method,
            reviewed=selected.reviewed,
            at=at,
        )
        if tuple(x.steam for x in picks if x.reason == "keep") != tuple(
            int(s.research_object.canonical_source_id) for s in self.scopes
        ):
            raise PermissionError("Different approved comparisons.")
        data = lane.data
        quote = data.resolve(
            expected=data.key, deadline=plan.closes, synthetic=self.history.synthetic
        )[-1].prices
        if not quote or not isinstance(quote.binding, NativePriceBinding):
            raise PermissionError("No verified native quote.")
        request = HistoryRequest(
            binding=quote.binding,
            window_start=data.generated - timedelta(days=365),
            window_end=data.generated,
        )
        use = self.history.resolve(request, at, plan.closes)
        route = Route(
            lane.sources.order,
            inventory,
            lane.sources.ledger,
            lane.registration.seal,
            self.ticket,
            selected,
            mapping=self.mapping,
            history_request=request.sha256,
            quote=quote.binding,
        )
        return Comparisons(
            Plan(route, request, use, self.scopes),
            self.grants,
            self.terms,
            self.comparison_trace,
            expiry,
        )
