"""Restore an independently endorsed inventory without transporting source text.

The committed review contains placement decisions, per-item rights and hashes.
The active worker derives the evidence keys, common input and denominator again.
No authority, reporting permission or model permission is created by this read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING, Literal

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen, Link
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
    check_inventory,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import common_key
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Rubric,
)
from game_market_intel.research_reports.strategy_contract import Hash

if TYPE_CHECKING:
    from game_market_intel.research_reports.quality_pair.experiment_sources import Trace

    from .experiment_bridge import Bridge
    from .experiment_prefix_decision import Decision, SourceReview
    from .experiment_snapshot import Snapshot
    from .experiment_witness import Receipt


def source_key(
    bridge: Bridge, ticket: Ticket, trace: Trace, sources: SourceReview | None = None
) -> Hash:
    """Bind the scoring schedule to its evidence without moving physical calls."""
    reg = bridge.registration
    link = reg.continuation
    if ticket.lane == 2 and reg.dispatch_retry is not None:
        if trace.receipts or reg.effective_path(2) or sources is None:
            raise PermissionError("Missing or mixed comparison history.")
        sources.bind(reg)
        retained = sources.order.lanes[1].retained
        if retained is None or retained.sealed >= ticket.opens:
            raise PermissionError("Missing earlier comparison signature.")
        return retained.report.trace.key
    if ticket.lane == 1 and link and link.draft:
        if trace.receipts:
            raise PermissionError("A cited strategy has no live source receipts.")
        return link.draft.trace
    return trace.key


class Item(Frozen):
    identifier: Hash
    record: Hash
    permission: Hash
    until: datetime


class Schedule(Frozen):
    """All four uses on both arms. Partial grants cannot be encoded."""

    version: Literal["paired-complete-uses-v2"]
    decision: Hash
    sources: Hash
    collection: Hash
    strategy: Hash
    items: tuple[Item, ...] = Field(min_length=1, max_length=192, repr=False)

    @classmethod
    def capture(
        cls,
        decision: Decision,
        approval: inv.Approval,
        deadline: datetime,
        *,
        sources: Hash,
    ) -> Schedule:
        if deadline != decision.expires:
            raise ValueError("Wrong period or scoring policy.")
        return cls._capture(decision.key, approval, deadline, sources)

    @classmethod
    def _capture(
        cls, key: Hash, approval: inv.Approval, deadline: datetime, sources: Hash
    ) -> Schedule:
        require_utc(deadline)
        if "0" * 64 in (key, sources) or approval.policy != inv.POLICY:
            raise ValueError("Wrong period or scoring policy.")
        items = []
        for entry in approval.evidence:
            entry.check(deadline)
            if entry.license_sha256 == "0" * 64:
                raise ValueError("Missing item rights.")
            items.append(
                Item(
                    identifier=digest(entry.key),
                    record=entry.record,
                    permission=entry.license_sha256,
                    until=entry.valid_until,
                )
            )
        if len({i.identifier for i in items}) != len(items):
            raise ValueError("Duplicate item.")
        return cls(
            version="paired-complete-uses-v2",
            decision=key,
            sources=sources,
            collection=approval.collection,
            strategy=approval.strategy,
            items=tuple(items),
        )

    def rebuild(
        self,
        need: Need,
        links: tuple[Link, ...],
        decision: Decision,
        *,
        batch: Hash,
        rights: Hash,
        expected: Hash,
        receipt: Receipt,
        linked: bool,
        inherited: bool = False,
    ) -> inv.Approval:
        data = need.source
        if (
            self.decision != decision.key
            or need.kind != "inventory"
            or not isinstance(data, Prepared)
            or tuple(link.unit_id for link in links)
            != tuple(u["unit_id"] for u in data.packet["units"])
        ):
            raise PermissionError("Wrong decision or placement order.")
        graph = data.compile(links)
        units, _ = inv.questions(graph, data)
        keys = {digest(f.evidence): f.evidence for f in graph.facts}
        if (
            len(keys) != len(graph.facts)
            or {i.identifier for i in self.items} != keys.keys()
            or any(i.permission == "0" * 64 for i in self.items)
        ):
            raise PermissionError("Different evidence inventory.")
        evidence = tuple(
            EvidenceUse(
                key=keys[i.identifier],
                record=i.record,
                license_sha256=i.permission,
                control=frozenset({"review", "display", "export", "retain"}),
                candidate=frozenset({"review", "display", "export", "retain"}),
                valid_until=i.until,
                revoked=False,
            )
            for i in self.items
        )
        check_inventory(graph, evidence, units, decision.expires)
        actual = inv.Approval(
            version="evidence-inventory-v1",
            policy=inv.POLICY,
            batch=batch,
            rights=rights,
            collection=self.collection,
            strategy=self.strategy,
            common=common_key(data, links),
            head=need.head,
            denominator=inv.denominator(units),
            links=links,
            evidence=evidence,
        )
        if actual.key != expected:
            raise PermissionError("Different inventory decision.")
        rubric = inv.reviewed_rubric(
            data,
            actual,
            receipt.frozen,
            decision.expires,
            linked=linked,
            inherited=inherited,
        )
        if (
            rubric.key != receipt.proof
            or sha256(rubric.pack()).hexdigest() != receipt.checksum
        ):
            raise PermissionError("Different frozen bytes.")
        return actual


def _check_transfer(
    bridge: Bridge, journal: Journal, saved: Receipt, schedule: Schedule
) -> None:
    """Bind this ticket's renewed rights to the exact signed comparison."""
    reg = bridge.registration
    pin = reg.frozen if journal.ticket.lane == 2 else None
    if pin is not None and (
        saved.registration != reg.seal
        or saved.ticket != journal.ticket.ticket
        or saved.inherited_from != pin.signature
        or saved.schedule != schedule
        or schedule.collection != pin.collection
        or schedule.strategy != pin.strategy
    ):
        raise PermissionError("Different original comparison signature or scope.")


def verify_mark(
    bridge: Bridge, journal: Journal, saved: Receipt, schedule: Schedule
) -> None:
    """Match an authenticated receipt to the immutable open or closed journal."""
    _check_transfer(bridge, journal, saved, schedule)
    reg = bridge.registration
    marks = journal.checkpoints
    entry = marks[2]
    if (
        saved.review.policy != inv.POLICY
        or entry.prior != saved.review.head
        or entry.evidence != saved.proof
        or entry.checksum != saved.checksum
    ):
        raise PermissionError("Different inventory checkpoint.")
    approved = inv.sealed_approval(
        entry,
        expected=saved.approval,
        batch=reg.scope,
        rights=reg.order.selections[journal.ticket.lane - 1].evidence_rights,
        collection=schedule.collection,
        strategy=schedule.strategy,
    )
    rubric = Rubric.model_validate_json(entry.content)
    if (
        rubric.prior.at != saved.frozen
        or rubric.prior.deadline != reg.order.closes
        or rubric.excluded_inventory is None
        or approved.links != saved.review.links
        or Schedule._capture(
            schedule.decision, approved, reg.order.closes, schedule.sources
        )
        != schedule
    ):
        raise PermissionError("Changed item grants.")


@dataclass(frozen=True, repr=False)
class OperatorInventory:
    """Read only the current ticket's committed Operator attestations."""

    bridge: Bridge
    ticket: Ticket
    decision: Decision
    sources: SourceReview | None = None
    # A pending digest can only bridge proposal and freeze in this command.
    # It never replaces a fresh read. A restarted worker needs the saved mark
    # or must rebuild the proposal from the independently endorsed scope.
    _rebuilt: set[Hash] = field(default_factory=set, init=False, compare=False)

    def _journal(self, snapshot: Snapshot) -> Journal:
        b = self.bridge
        reg = b.registration
        if not snapshot.slices or snapshot.slices[-1].ticket != self.ticket:
            raise PermissionError("Wrong current inventory ticket.")
        lane = snapshot.slices[-1]
        return Journal.read(
            reg.order,
            self.ticket,
            lane.entries,
            lane.records,
            expected=reg.scope,
            head=lane.head,
            policy=b.policy,
            registration=reg,
        )

    def _match(
        self, saved: Receipt, schedule: Schedule, journal: Journal, *, proposing: bool
    ) -> None:
        reg = self.bridge.registration
        marks = journal.checkpoints
        if len(marks) < 2 or journal.position < 3:
            raise PermissionError("Missing upstream.")
        root, strategy = marks[:2]
        ready = journal.inventory_start(reg)
        head = saved.review.head
        upstream = digest(
            ["cited-draft-v1", reg.seal, root.evidence, strategy.evidence, head]
        )
        if (
            saved.root != root.evidence
            or saved.review.upstream != upstream
            or ready > saved.frozen
        ):
            raise PermissionError("Mismatched shared draft.")
        if len(marks) == 2:
            _check_transfer(self.bridge, journal, saved, schedule)
            if journal.head != head or journal.position != 3:
                raise PermissionError("Different common head.")
            if (
                not proposing
                and digest(saved.model_dump(mode="json")) not in self._rebuilt
            ):
                raise PermissionError("No reconstructed proposal.")
            return
        if proposing:
            raise PermissionError("Inventory already recorded.")
        verify_mark(self.bridge, journal, saved, schedule)

    def _read(self, pin: Decision, head: Hash, *, proposing: bool = False) -> Receipt:
        from .experiment_confirmation import Confirmations

        b, ticket = self.bridge, self.ticket
        reg = b.registration
        scope = b.approval.scope
        link = reg.continuation
        if (
            b.permit is None
            or link is None
            or pin != self.decision
            or (pin.seal, pin.release, pin.owner)
            != (reg.seal, reg.deployment, reg.order.owner)
            or (scope.seal, scope.owner, scope.release)
            != (pin.seal, pin.owner, pin.release)
            or (pin.origin, pin.ticket, pin.old, pin.operations)
            != (link.origin, link.ticket, link.original_seal, link.operations)
            or pin.expires != reg.order.closes
            or pin.expires != link.until
            or ticket.lane < 1
            or (ticket.lane == 1 and ticket.binding != pin.head)
        ):
            raise PermissionError("Different paired authorization.")
        ticket.references(reg)
        saved, trace, snapshot = Confirmations(b).inventory(ticket, head)
        schedule = saved.schedule
        if (
            schedule is None
            or schedule.decision != pin.key
            or schedule.sources != source_key(b, ticket, trace, self.sources)
            or saved.review.batch != reg.scope
            or saved.review.policy != inv.POLICY
            or saved.review.sample != reg.targets[ticket.lane - 1].key
            or not ticket.opens <= saved.frozen <= b.clock() < ticket.deadline
        ):
            raise PermissionError("Unconfirmed per-item rights.")
        self._match(saved, schedule, self._journal(snapshot), proposing=proposing)
        b.current()
        if not ticket.opens <= b.clock() < ticket.deadline:
            raise PermissionError("Expired inventory.")
        return saved

    def confirmed(self, decision: Decision, head: Hash) -> Receipt:
        """Use the endorsed freeze time, never the later checkpoint write time."""
        return self._read(decision, head)

    def approved(self, decision: Decision, head: Hash) -> Hash:
        return self.confirmed(decision, head).approval

    def proposal(self, decision: Decision, need: Need) -> inv.Approval:
        saved = self._read(decision, need.head, proposing=True)
        schedule = saved.schedule
        if schedule is None:
            raise PermissionError("Missing independent item review.")
        reg = self.bridge.registration
        result = schedule.rebuild(
            need,
            saved.review.links,
            decision,
            batch=reg.scope,
            rights=reg.order.selections[self.ticket.lane - 1].evidence_rights,
            expected=saved.approval,
            receipt=saved,
            linked=True,
            inherited=len(self.ticket.references(reg)) == 3,
        )
        if saved != self._read(decision, need.head, proposing=True):
            raise PermissionError("Changed independent review.")
        self._rebuilt.add(digest(saved.model_dump(mode="json")))
        return result
