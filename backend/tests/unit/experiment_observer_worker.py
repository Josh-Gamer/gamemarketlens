"""Synthetic SC152 and SC153 data for the isolated source-worker rehearsal.

Prepare before attaching any database sessions or starting observer threads.
No connection string, model client or provider credential is accepted here.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from test_experiment_fresh_run import setup
from test_experiment_lookup_retry import _retry
from test_experiment_native_capacity import contacts
from test_experiment_native_strategy import record, review
from test_experiment_observer_inventory import _acquire, _history
from test_experiment_observer_retry import _observer
from test_experiment_prefix_decision import _case, _target
from test_experiment_review_handoff import _grant
from test_experiment_sealed_carry import Study, _positions, sealed_case

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    LookupRetry,
    ProjectionCitation,
    Registration,
    SealedTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import (
    Budget,
    DailyCeiling,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services import experiment_native_capacity as cap
from game_market_intel.services import experiment_review
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_bridge import Approval
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_fresh_plan import FreshPlan
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_native_reader import Reader
from game_market_intel.services.experiment_native_replay import FreshLane, bind
from game_market_intel.services.experiment_native_root import _extend
from game_market_intel.services.experiment_prefix_decision import Decision, SourceReview
from game_market_intel.services.experiment_projection_citation import original
from game_market_intel.services.experiment_reference_rights import Citation
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_steps import Document, _digest, subset
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.storage.postgresql.evaluation_store import Scope
from tools.experiment_observer_inventory import Projection, _Original
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer


@dataclass(frozen=True, repr=False)
class Scenario:
    packet: Registration
    authority: Evidence
    approval: Approval
    sources: SourceReview
    report: cap.Report
    plan: FreshPlan
    citation: Citation
    study: Study
    permits: tuple[UUID, ...]
    positions: tuple[Record, ...]
    failures: tuple[Record, Record]

    def with_history(
        self,
        *,
        trial: UUID,
        retry: LookupRetry,
        permits: tuple[UUID, ...],
        sealed: SealedTransfer,
        prior: Continuation | None = None,
        spent: int | None = None,
        day: DailyCeiling | None = None,
        transfer: Transfer | None = None,
        original_trace: Trace | None = None,
        previous_case: "Scenario | None" = None,
        comparison_trace: Trace | None = None,
        sealed_reviews: cap.SealedSources | None = None,
        screened_through: datetime | None = None,
    ) -> "Scenario":
        """Bind synthetic predecessor receipts before registration, never in place."""
        current = self.packet.continuation
        history = prior or current
        chain = transfer or self.authority.transfer
        base, report = self.sources, self.report
        retained = self
        paid = retry.comparison
        terms = self.plan
        if paid is not None:
            old = previous_case
            if (
                old is None
                or old.packet.seal != paid.prior_seal
                or old.plan.original_trace != original_trace
                or old.plan.ticket != paid.ticket
                or old.plan.sample != paid.sample
                or old.packet.trial != trial
                or not old.plan.history.synthetic
                or comparison_trace is None
                or comparison_trace.key != paid.receipt
                or comparison_trace.sample != paid.sample
                or paid.until != self.packet.order.closes
                or trial != old.authority.trial
                or chain is None
                or chain.observer_approval != old.authority.approval
            ):
                raise ValueError("Unrelated paid comparison predecessor.")
            retained = old
            base, report = _inherit_first(self, old)
            terms = self.plan.model_copy(
                update={
                    "root": old.plan.root,
                    "history": self.plan.history,
                    "scopes": old.plan.scopes,
                    "comparison_trace": comparison_trace,
                }
            )
        elif previous_case is not None or comparison_trace is not None:
            raise ValueError("Unexpected comparison predecessor.")
        if (
            current is None
            or chain is None
            or history is None
            or not history.draft
            or not history.review
            or not history.recovery
            or not history.recheck
            or history.draft.trace != report.receipt
        ):
            raise ValueError("Unrelated retained history.")
        if (retry.dispatch_retry is None) != (screened_through is None):
            raise ValueError("Missing or unexpected prior screening basis.")
        if screened_through is not None:
            terms = terms.model_copy(
                update={
                    "screening": terms.screening.model_copy(
                        update={"through": screened_through}
                    )
                }
            )
        sources = _interrupted(base, permits, retry, sealed_reviews)
        link = history.model_copy(
            update={
                "ticket": current.ticket,
                "terms": current.terms,
                "allocation": sources.order.key,
                "until": current.until,
                "sealed": sealed,
                "lookup_retry": retry,
            }
        )
        if spent is None:
            rows = (*retained.positions, *retained.failures)
            spent = sum(r.consumed or 0 for r in rows)
            spent += paid.consumed if paid else 0
        if spent < sealed.consumed + (paid.consumed if paid else 0):
            raise ValueError("Missing historical charge.")
        budget = Budget.quoted(
            self.packet.order, daily=day or self.packet.budget.daily
        ).after_research(spent)
        packet = self.packet.model_copy(
            update={"trial": trial, "continuation": link, "budget": budget}
        )
        sources.bind(packet)
        chain = replace(
            chain,
            previous=history.draft.previous,
            review_of=history.review.ticket,
            recovery_of=history.recovery.ticket,
            scoped_of=history.recheck.ticket,
            sealed_of=sealed.ticket,
            sealed_inventory=retry.history,
            sealed_study=packet.order.rules.study,
            lookup_retry=retry,
        )
        authority = _grant(packet, chain, sealed.binding(packet.seal))
        authority.check(packet)
        authority.fields()
        approval = replace(
            self.approval,
            scope=replace(self.approval.scope, seal=packet.seal),
            trial=trial,
            budget=budget.key,
            day=budget.daily.receipt if budget.daily else None,
        )
        approval.check(packet, packet.order.opens, packet.deployment)
        result = replace(
            self,
            packet=packet,
            authority=authority,
            approval=approval,
            sources=sources,
            permits=permits,
            plan=_citation_plan(terms, packet, original_trace),
            report=report,
            citation=retained.citation,
            study=retained.study,
            positions=retained.positions,
            failures=retained.failures,
        )
        if original_trace is not None:
            original(
                packet,
                result.ticket,
                original_trace,
                sources.live[1].permits,
                retained=sources.order.lanes[1].retained,
            )
        return result

    def with_decision(self, pin: Decision, transfer: Transfer) -> "Scenario":
        """Take the independent SQL readback for this exact synthetic packet."""
        authority = Evidence(pin, pin.key, self.packet.trial, transfer)
        authority.check(self.packet)
        authority.fields()
        return replace(self, authority=authority)

    def stopped(self, at: datetime) -> "Scenario":
        """Rebuild the retained first report at its actual committed stop."""
        first = self.sources.live[0]
        selected = review(first.plan, first.generated, at)
        return replace(self, report=record(selected, self.report.trace, at))

    def second(self, opened: datetime) -> Ticket:
        order = self.packet.order
        limit = timedelta(seconds=order.rules.max_seconds)
        deadline = min(order.closes, opened + limit, order.opens + 2 * limit)
        if not self.report.checked <= opened < deadline:
            raise PermissionError("Fresh lane outside the research interval.")
        first = (self.authority.expected.head,)
        return Ticket(
            ticket=self.plan.ticket,
            lane=2,
            opens=opened,
            deadline=deadline,
            binding=bind(self.packet, first, (self.report,), self.sources, opened),
            stopped=None,
        )

    @property
    def ticket(self) -> Ticket:
        return self.second(self.report.checked + timedelta(seconds=2))


def _citation_plan(
    plan: FreshPlan, packet: Registration, trace: Trace | None
) -> FreshPlan:
    item = packet.citation
    if (item is None) != (trace is None) or plan.original_trace is not None:
        raise ValueError("Different original trace or reference.")
    if item is None:
        return plan
    facts = tuple(
        f.model_copy(update={"as_of": item.cutoff}) for f in plan.screening.facts
    )
    return plan.model_copy(
        update={
            "original_trace": trace,
            "screening": plan.screening.model_copy(update={"facts": facts}),
        }
    )


def _terms(base: FreshPlan, packet: Registration) -> FreshPlan:
    start = packet.order.opens
    end = packet.order.closes
    extra = end + timedelta(days=1)

    def extend(scope: JointScope) -> JointScope:
        uses = tuple(
            use.model_copy(update={"retention_until": extra})
            for use in scope.use_versions
        )
        return scope.model_copy(update={"use_versions": uses})

    root = base.root
    terms = replace(
        root,
        steam=extend(root.steam),
        price_use=root.price_use.model_copy(update={"retention_until": extra}),
    )
    facts = tuple(
        value.model_copy(update={"as_of": start, "expires": extra})
        for value in base.screening.facts
    )
    plan = base.model_copy(
        update={
            "ticket": uuid4(),
            "sample": packet.targets[1].sample,
            "root": terms,
            "screening": base.screening.model_copy(
                update={"captured": start, "through": end, "facts": facts}
            ),
            "history": base.history.model_copy(
                update={
                    "expires_at": end + timedelta(minutes=1),
                    "retention_until": None,
                }
            ),
            "scopes": tuple(extend(scope) for scope in base.scopes),
            "terms": tuple(
                term.model_copy(update={"expires_at": extra}) for term in base.terms
            ),
        }
    )
    assert FreshPlan.model_validate_json(plan.model_dump_json()) == plan
    return plan


def _sources(
    run: Run, base: Registration, permits: tuple[UUID, ...]
) -> tuple[SourceReview, cap.Report]:
    order, route = base.order, run.sources.route
    states = []
    lanes = []
    for old, lane, target in zip(
        route.inventory, route.allocation.lanes, base.targets, strict=True
    ):
        plan = old.plan.model_copy(
            update={
                "owner": order.owner,
                "study": order.rules.study,
                "approval": order.approval,
                "target": target,
                "opens": order.opens,
                "closes": order.closes,
                "sources": tuple(
                    src.model_copy(update={"expires": order.closes})
                    for src in old.plan.sources
                ),
            }
        )
        states.append(replace(old, plan=plan))
        lanes.append(lane.model_copy(update={"plan": plan.key}))
    route = replace(
        route,
        allocation=route.allocation.model_copy(update={"lanes": tuple(lanes)}),
        inventory=tuple(states),
    )
    w = run.worker
    steps = Acquisition(w, w.lease.head, run.executor, run.resources, None)
    # The retained first strategy predates both interrupted studies. Build it
    # once so the SC151 and SC152 fixtures share the very same paid prefix.
    first, second = route.inventory
    earlier = first.plan.model_copy(
        update={"opens": order.opens - timedelta(minutes=20)}
    )
    seed = replace(route, inventory=(replace(first, plan=earlier), second))
    reader = Reader(steps, seed, lambda *unused: False)
    source, report = _history(reader, permits[:14])
    live = (replace(source.live[0], plan=first.plan), source.live[1])
    current = record(
        review(first.plan, live[0].generated, order.opens), report.trace, order.opens
    )
    return replace(source, live=live), current


def _inherit_first(case: Scenario, old: Scenario) -> tuple[SourceReview, cap.Report]:
    """Use the original closed trace and permits with this new decision."""
    sources = case.sources
    first, second = sources.live
    prior = replace(old.sources.live[0], plan=first.plan)
    old_lane = old.sources.order.lanes[0].model_copy(update={"plan": first.plan.key})
    order = sources.order.model_copy(
        update={"lanes": (old_lane, sources.order.lanes[1])}
    )
    screen = review(first.plan, prior.generated, first.plan.opens)
    report = record(screen, old.report.trace, first.plan.opens)
    return SourceReview(order, (prior, second), order.ledger), report


def _interrupted(
    source: SourceReview,
    permits: tuple[UUID, ...],
    retry: LookupRetry,
    retained: cap.SealedSources | None = None,
) -> SourceReview:
    paid = retry.comparison
    if (retained is None) != (retry.dispatch_retry is None):
        raise ValueError("Missing or unexpected comparison receipts.")
    count = 28 if retained else 24 if paid else 22
    if (
        not retry.observer
        or len(permits) != count
        or len(set(permits)) != count
        or (paid is not None and permits[22:24] != paid.permits)
        or (
            retained is not None
            and permits[24:] != tuple(r.permit for r in retained.report.trace.receipts)
        )
        or permits[13] != retry.permit
        or cap.inventory(frozenset(permits[:14])) != retry.observer.history
    ):
        raise ValueError("Different interrupted collection or prior lookup.")
    item = retry.observer.citation
    first, second = source.live
    if retained is not None:
        # A new research window has its own run, even with no new contacts.
        second = replace(second, plan=second.plan.model_copy(update={"run": uuid4()}))
    second = replace(second, prior=contacts(0, count, 3), permits=frozenset(permits))
    a, b = source.order.lanes
    b = b.model_copy(
        update={
            "plan": second.plan.key,
            "prior": second.prior,
            "issued": count,
            "comparison_receipt": paid.receipt if paid else None,
            "retained": retained,
            "inventory_key": cap.inventory(second.permits),
            "normal_ceiling": 28 if item else 36,
            "reused_at": item.cutoff if item else None,
        }
    )
    allocation = source.order.model_copy(
        update={
            "lanes": (a, b),
            "prior_permits": cap.inventory(first.permits | second.permits),
            # SC155 moves four calls from remaining to spent. The prior
            # synthetic envelope covered only 59, but both lanes now have
            # 32 + 28 receipts. Keep the same total and recovery reserve.
            "previous": contacts(20, 60, 6) if retained else source.order.previous,
            "maximum": contacts(7, 92 if item else 100, 6),
        }
    )
    return SourceReview(allocation, (first, second), allocation.ledger)


@dataclass(frozen=True, repr=False)
class Archive:
    """Seed data and the exact readback of a separate, unsigned SC151 study."""

    original: _Original
    rows: tuple[Projection, ...]
    permits: tuple[UUID, ...]
    retry: LookupRetry
    until: datetime

    def with_trace(
        self,
        trace: Trace,
        *,
        prior_seal: str | None = None,
        checked: datetime | None = None,
        proposed: datetime | None = None,
        stopped: datetime | None = None,
    ) -> "Archive":
        """Use isolated SQL-issued permits and times before inserting projections."""
        old = self.original
        if (
            not old.plan.history.synthetic
            or trace.model_copy(update={"receipts": ()})
            != old.trace.model_copy(update={"receipts": ()})
            or len(trace.receipts) != 8
            or any(
                not row.confirmed
                or (row.call, row.scope, row.received)
                != (base.call, base.scope, base.received)
                for row, base in zip(trace.receipts, old.trace.receipts, strict=True)
            )
        ):
            raise ValueError("Different synthetic trace or source bytes.")
        archive = replace(
            old,
            trace=trace,
            ticket=old.ticket.model_copy(
                update={"stopped": stopped or old.ticket.stopped}
            ),
        )
        docs = []
        projections = []
        for row in self.rows:
            doc = _document(archive, row)
            raw = doc.pack()
            docs.append(doc)
            projections.append(
                replace(
                    row,
                    ticket=doc.ticket,
                    prior=doc.prior,
                    sample=doc.sample,
                    binding=doc.binding,
                    recorded=doc.captured,
                    checksum=sha256(raw).digest(),
                    content=raw,
                )
            )
        data = archive.rebuild(docs)
        first, last = archive.sources.live
        sources = replace(
            archive.sources, live=(first, replace(last, generated=data.generated))
        )
        lane = FreshLane(
            archive.packet, archive.previous, archive.earlier, sources, data, trace
        )
        offer = archive.plan.proposal(lane, archive.ticket, checked or data.generated)
        manifest = ",".join(f"{r.slot}/{r.checksum.hex()}" for r in projections)
        witness = Witness(
            **offer.model_dump(),
            inventory=sha256(manifest.encode()).hexdigest(),
            proposed=proposed or offer.checked,
            approved=None,
        )
        archive = replace(archive, proposal=witness)
        rows = tuple(projections)
        verified = archive.inspect(rows)
        if not verified.verified or verified.cutoff != data.generated:
            raise ValueError("Synthetic unsigned inventory failed verification.")
        a, b, c = rows
        item = ProjectionCitation(
            version="closed-projection-v1",
            **offer.model_dump(),
            inventory=witness.inventory,
            checksums=(a.checksum.hex(), b.checksum.hex(), c.checksum.hex()),
            cutoff=data.generated,
            until=self.until,
            check=digest(["isolated inventory", witness.proof, witness.inventory]),
        )
        permits = (*self.permits[:14], *(r.permit for r in trace.receipts))
        link = archive.packet.continuation
        assert link and link.lookup_retry
        retry = _observer(
            link.lookup_retry, permits, prior_seal or archive.packet.seal, trace.sample
        )
        assert retry.observer
        observed = retry.observer.model_copy(
            update={
                "ticket": archive.ticket.ticket,
                "proposal": witness.proof,
                "citation": item,
            }
        )
        retry = retry.model_copy(update={"observer": observed})
        retry = LookupRetry.model_validate_json(retry.model_dump_json())
        return Archive(archive, rows, permits, retry, self.until)


def _document(archive: _Original, row: Projection) -> Document:
    """Materialize a synthetic fixture for the exact isolated SQL contact group."""
    doc = Document.model_validate_json(row.content)
    group = subset(archive.trace, doc.slot)
    captured = group.receipts[-1].observed
    if captured is None:
        raise ValueError("Missing final source result.")
    payload = doc.data
    if isinstance(payload, ItadSnapshot):
        payload = payload.model_copy(update={"retrieved_at": captured})
    elif isinstance(payload, Projected) and payload.row.source.synthetic:
        source = payload.row.source.model_copy(update={"retrieved_at": captured})
        rebound = _extend(replace(payload.row, source=source), archive.plan.root.steam)
        payload = replace(payload, row=rebound)
    else:
        raise ValueError("Unexpected source fixture.")
    doc = doc.model_copy(
        update={
            "sample": group.sample,
            "ticket": archive.ticket.ticket,
            "prior": archive.ticket.binding,
            "binding": group.receipts[0].scope,
            "receipts": group.key,
            "captured": captured,
            "data": payload,
        }
    )
    context = _digest(archive.packet, archive.ticket, doc)
    return doc.model_copy(update={"context": context})


def _old_sources(
    case: Scenario, packet: Registration, permits: tuple[UUID, ...]
) -> SourceReview:
    source, order = case.sources, packet.order
    lanes = []
    live: list[cap.Snapshot] = []
    for state, lane, target in zip(
        source.live, source.order.lanes, packet.targets, strict=True
    ):
        plan = state.plan.model_copy(
            update={
                "opens": order.opens,
                "closes": order.closes,
                "target": target,
                "approval": order.approval,
                "study": order.rules.study,
                "run": uuid4(),
            }
        )
        state = replace(state, plan=plan)
        lane = lane.model_copy(update={"plan": plan.key})
        if live:
            state = replace(state, prior=contacts(0, 14, 3), permits=frozenset(permits))
            lane = lane.model_copy(
                update={
                    "prior": state.prior,
                    "issued": 14,
                    "normal_ceiling": 28,
                    "inventory_key": cap.inventory(state.permits),
                }
            )
        lanes.append(lane)
        live.append(state)
    first, second = live
    allocation = source.order.model_copy(
        update={
            "lanes": tuple(lanes),
            "prior_permits": cap.inventory(first.permits | second.permits),
            "maximum": contacts(7, 92, 6),
        }
    )
    return SourceReview(allocation, tuple(live), source.ledger)


def make_archive(
    case: Scenario,
    *,
    at: datetime,
    retry: LookupRetry,
    permits: tuple[UUID, ...] | None = None,
    ticket: UUID | None = None,
    study: UUID | None = None,
    sample: UUID | None = None,
    approval: str | None = None,
    prior_head: str | None = None,
    opens: datetime | None = None,
    opened: datetime | None = None,
) -> Archive:
    """Prepare the three original groups before opening any isolated sessions."""
    require_utc(at)
    opens = opens or at - timedelta(seconds=10)
    opened = opened or at - timedelta(seconds=1)
    permits = case.permits[:14] if permits is None else permits
    reg = case.packet
    order, link = reg.order, reg.continuation
    if (
        link is None
        or link.draft is None
        or link.sealed is None
        or reg.citation is not None
        or not case.plan.history.synthetic
        or not opens <= opened <= at < order.opens
        or retry.observer is not None
        or len(permits) != 14
        or permits[-1] != retry.permit
        or retry.history != cap.inventory(frozenset(permits))
    ):
        raise ValueError("Unrelated synthetic predecessor.")
    closes = opens + (order.closes - order.opens)
    rules = order.rules.model_copy(update={"study": study or uuid4()})
    order = order.model_copy(
        update={
            "opens": opens,
            "closes": closes,
            "rules": rules,
            "approval": approval or digest(["isolated SC151", str(rules.study)]),
        }
    )
    packet = reg.model_copy(update={"order": order})
    first, second = (_target(packet, t) for t in reg.targets)
    if sample is not None:
        assert second.notice
        subject = ReleaseNotice.binding(
            order.owner, rules.study, order.approval, sample, second.title, second.steam
        )
        second = second.model_copy(
            update={
                "sample": sample,
                "notice": second.notice.model_copy(update={"subject": subject}),
            }
        )
    targets = (first, second)
    selected = tuple(
        sel.model_copy(update={"sample": t.sample, "target": t.key})
        for sel, t in zip(order.selections, targets, strict=True)
    )
    order = order.model_copy(update={"selections": selected})
    packet = packet.model_copy(update={"order": order, "targets": targets})
    sources = _old_sources(case, packet, permits)
    before = opens - timedelta(seconds=1)
    prior = link.model_copy(
        update={
            "ticket": uuid4(),
            "allocation": sources.order.key,
            "draft": link.draft.model_copy(update={"completed": before}),
            "sealed": link.sealed.model_copy(update={"withdrawn": before}),
            "lookup_retry": retry,
            "until": closes,
        }
    )
    spent = sum(r.consumed or 0 for r in (*case.positions, *case.failures))
    budget = Budget.quoted(order, daily=reg.budget.daily).after_research(spent)
    packet = packet.model_copy(
        update={"scope": order.key, "continuation": prior, "budget": budget}
    )
    packet = Registration.model_validate_json(packet.model_dump_json())
    root, live = sources.live
    selected_first = review(root.plan, root.generated, opens)
    previous = (prior_head or digest("SC151 synthetic close"),)
    earlier = (record(selected_first, case.report.trace, opens),)
    bound = bind(packet, previous, earlier, sources, opened)
    old_ticket = Ticket(
        ticket=ticket or uuid4(),
        lane=2,
        binding=bound,
        opens=opened,
        stopped=at,
        deadline=min(closes, opened + timedelta(seconds=rules.max_seconds)),
    )
    screening = case.plan.screening
    facts = tuple(f.model_copy(update={"as_of": opens}) for f in screening.facts)
    plan = case.plan.model_copy(
        update={
            "sample": second.sample,
            "ticket": old_ticket.ticket,
            "screening": screening.model_copy(
                update={"captured": opens, "through": closes, "facts": facts}
            ),
        }
    )
    # Original bytes come exclusively from the real offline collector fixture.
    with pytest.MonkeyPatch.context() as changes:
        template, rows = _acquire(changes)
    allocation = sources.order
    receipts = tuple(
        row.model_copy(
            update={
                "scope": cap.binding(
                    allocation, allocation.lanes[1], second.steam, row.call, None
                ),
                "issued": at,
                "observed": at,
            }
        )
        for row in template.trace.receipts
    )
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=order.owner,
        study=rules.study,
        approval=order.approval,
        sample=second.sample,
        receipts=receipts,
    )
    old = _Original(
        packet,
        old_ticket,
        template.proposal,
        trace,
        plan,
        sources,
        previous,
        earlier,
        root.permits | live.permits,
    )
    seed = Archive(old, rows, permits, retry, reg.order.closes)
    return seed.with_trace(trace)


def _history_and_authority() -> tuple[Study, Evidence]:
    """Extract the synthetic prefix approval before database work starts."""
    approvals: list[Evidence] = []

    def capture(reg: Registration, transfer: Transfer, head: str) -> Evidence:
        value = _grant(reg, transfer, head)
        approvals.append(value)
        return value

    with patch("test_experiment_sealed_restore._grant", capture):
        case = sealed_case()
    (prior,) = approvals
    return case, prior


def make_scenario(
    origin: datetime,
    *,
    owner: UUID | None = None,
    deployment: str | None = None,
    retry: LookupRetry | None = None,
    sealed: SealedTransfer | None = None,
    permits: tuple[UUID, ...] | None = None,
) -> Scenario:
    """Use a new UTC control window with either generated or isolated SQL pins."""
    require_utc(origin)
    if (retry is None) != (permits is None):
        raise ValueError("Need both the isolated retry and its permit inventory.")
    if permits is None:
        permits = tuple(uuid4() for _ in range(22))
        retry = _observer(_retry(permits[:14]), permits, digest("expired SC151"))
    assert retry is not None
    study, prior = _history_and_authority()
    logical, failed = _positions(study[1])
    spent = sum(row.consumed or 0 for row in (*logical, *failed))
    history = study[3].target
    link = history.continuation
    assert link and link.sealed and link.draft and prior.transfer
    # Extract data only. All unit-level Bridge patches end before any PG use.
    with pytest.MonkeyPatch.context() as changes:
        run, _, _ = setup(changes)
    with pytest.MonkeyPatch.context() as changes:
        _, citation, _ = _case(changes)
    template = run.worker.bridge.registration
    rules = template.order.rules.model_copy(
        update={
            "study": uuid4(),
            "max_seconds": 10800,
            "review_protocol": experiment_review.protocol(),
        }
    )
    end = origin + timedelta(hours=9)
    order = template.order.model_copy(
        update={
            "owner": history.order.owner if owner is None else owner,
            "rules": rules,
            "approval": digest(["isolated source rehearsal", str(rules.study)]),
            "opens": origin,
            "closes": end,
        }
    )
    base = template.model_copy(update={"order": order})
    targets = tuple(_target(base, t) for t in template.targets)
    selections = tuple(
        p.model_copy(update={"sample": t.sample, "target": t.key})
        for p, t in zip(order.selections, targets, strict=True)
    )
    order = order.model_copy(update={"selections": selections})
    base = base.model_copy(update={"order": order, "targets": targets})
    source, report = _sources(run, base, permits)
    sources = _interrupted(source, permits, retry)
    before = origin - timedelta(seconds=1)
    if sealed is None:
        sealed = link.sealed.model_copy(update={"withdrawn": before})
    continuation = link.model_copy(
        update={
            "ticket": uuid4(),
            "allocation": sources.order.key,
            "until": end,
            "lookup_retry": retry,
            "draft": link.draft.model_copy(
                update={"completed": before, "trace": report.receipt}
            ),
            "sealed": sealed,
        }
    )
    budget = Budget.quoted(order, daily=history.budget.daily).after_research(spent)
    packet = Registration(
        version="paired-continuation-v1",
        order=order,
        scope=order.key,
        deployment=template.deployment if deployment is None else deployment,
        trial=history.trial,
        targets=targets,
        continuation=continuation,
        budget=budget,
    )
    sources.bind(packet)
    plan = _terms(run.sources.plan, packet)
    plan.root.check(sources.live[1].plan)
    chain = replace(
        prior.transfer,
        sealed_of=sealed.ticket,
        sealed_study=rules.study,
        scoped_approval=prior.approval,
        sealed_inventory=retry.history,
        history=digest("isolated closed predecessors"),
        sealed_approval=digest("prior lookup approval"),
        lookup_approval=digest("prior observer approval"),
        lookup_retry=retry,
    )
    authority = _grant(packet, chain, sealed.binding(packet.seal))
    authority.check(packet)
    authority.fields()
    approval = Approval(
        Scope(order.owner, rules.study, packet.seal, packet.deployment),
        packet.trial,
        order.key,
        budget.key,
        budget.daily.receipt if budget.daily else None,
        rules,
        (digest("review A"), digest("review B"), digest("review C")),
    )
    approval.check(packet, origin, packet.deployment)
    return Scenario(
        packet,
        authority,
        approval,
        sources,
        report,
        plan,
        citation,
        study,
        permits,
        logical,
        failed,
    )
