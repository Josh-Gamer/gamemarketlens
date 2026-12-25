"""Match a fresh authenticated settlement read with independent custody.

The application cannot approve the original mapping. An Operator commits it
first, using a preassigned request and the exact ledger basis. Never infer
absence from a failed or incomplete read. No browser field supplies metadata.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_delivery import (
    candidate_grant,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Bridge
from .experiment_carry import Suffix
from .experiment_continuation import Current, UseScope
from .experiment_incident import Incident, Readback, check_history
from .experiment_paid import CompletedPrefix
from .experiment_permissions import Terms
from .experiment_prefix_decision import Decision, SourceReview
from .experiment_reference_gate import REFERENCE_TTL, Evidence, Gate, Original
from .experiment_reference_rights import Citation
from .experiment_review_books import (
    RecheckBooks,
    RecoveryBooks,
    ReviewBooks,
    opening_operation,
)
from .experiment_sealed_books import SealedBooks
from .experiment_sequence import Slice, Statement
from .experiment_snapshot import Snapshot
from .experiment_statement import independent


class MissingPrefix(PermissionError):
    """The active position lookup found no committed claim. Never authorize."""


class Archive(Frozen):
    """Restricted, separately sealed metadata. No receipt time is renewable."""

    version: Literal["reviewed-pair-archive-v1"]
    request: UUID
    event: Incident
    original: Original = Field(repr=False)
    citation: Citation = Field(repr=False)
    trace: Trace = Field(repr=False)
    records: tuple[Record, Record] = Field(repr=False)
    custody: tuple[Hash, Hash]
    ordinary: tuple[int, int]
    day: Hash | None
    prefix: CompletedPrefix
    projections: tuple[Hash, Hash, Hash, Hash, Hash]
    rights: Hash
    carry: Hash
    third: Record | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    review_books: ReviewBooks | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    recovery_books: RecoveryBooks | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    recheck_books: RecheckBooks | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    sealed_books: SealedBooks | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def bind(self, decision: Decision, bridge: Bridge) -> None:
        old = self.original.source
        reg = bridge.registration
        grant = reg.continuation
        use = self.citation.decisions
        if (
            grant is None
            or bridge.permit is None
            or not self.request.int
            or self.request != decision.request
            or old.registration.seal != decision.old
            or old.registration.trial != reg.trial
            or old.ticket.ticket != self.prefix.ticket
            or old.batch != self.event.batch
            or old.terms != self.citation.archived
            or old.rights != self.citation.original
            or self.prefix.evaluation
            != digest([old.registration.scope, self.original.reviewers])
            or self.event.key != self.prefix.incident
            or self.prefix.operations != tuple(r.operation for r in self.records)
            or (decision.owner, decision.seal, decision.release)
            != (reg.order.owner, reg.seal, reg.deployment)
            or (decision.origin, decision.ticket, decision.operations)
            != (self.prefix.ticket, use.ticket, self.prefix.operations)
            or (grant.origin, grant.ticket, grant.operations)
            != (decision.origin, decision.ticket, decision.operations)
            or grant.original_seal != decision.old
            or self.rights != decision.rights
            or self.carry != use.carry
            or self.carry != decision.carry
            or grant.review
            != (self.review_books.transfer() if self.review_books else None)
            or grant.recovery
            != (self.recovery_books.recovery if self.recovery_books else None)
            or grant.sealed
            != (self.sealed_books.transfer() if self.sealed_books else None)
            or grant.recheck
            != (self.recheck_books.transfer() if self.recheck_books else None)
            or (grant.draft is None) != (self.third is None)
            or (
                grant.draft is not None
                and self.third is not None
                and (
                    self.third.operation != grant.draft.operation
                    or digest(self.third.model_dump(mode="json")) != grant.draft.ledger
                )
            )
            or decision.expires != reg.order.closes
            or grant.until != decision.expires
            or decision.basis == "0" * 64
        ):
            raise PermissionError("Different committed predecessor or authority.")


class Reading(Frozen):
    observed: datetime
    decision: Decision
    used: int = Field(strict=True, ge=0)
    ordinary: int = Field(strict=True, ge=0)
    ticket: UUID
    head: Hash

    def horizon(self, ticket: Ticket, head: Hash, now: datetime) -> datetime:
        for stamp in (self.observed, self.decision.expires, now):
            require_utc(stamp)
        until = min(
            self.observed + REFERENCE_TTL,
            self.decision.expires,
            ticket.deadline,
            self.observed.replace(hour=0, minute=0, second=0, microsecond=0)
            + timedelta(days=1),
        )
        if (
            ticket.stopped is not None
            or ticket.ticket != self.ticket
            or head != self.head
            or not ticket.opens <= self.observed <= now < until
        ):
            raise PermissionError("Wrong or expired reference observation.")
        return until


def position(reg: Registration, lane: Slice) -> tuple[UUID, UUID, int]:
    """Derive the address from the independently verified physical prefix."""
    ticket = lane.ticket
    schedule = ticket.schedule(reg.order)
    index = len(ticket.execution_references(reg)) + len(lane.records)
    if index > len(schedule):
        raise PermissionError("Unexpected lane length.")
    if index == len(schedule):
        # No new operation while a terminal row still needs reconciliation.
        return UUID(int=0), *schedule[-1]
    sample, slot = schedule[index]
    if not ticket.lane:
        return uuid5(ticket.ticket, f"blind-v1/{index + 1}"), sample, slot
    if slot <= 7:
        return uuid5(ticket.ticket, f"control-v1/{slot}"), sample, slot

    marks = [e for e in lane.entries if e.kind == "inputs"]
    if (
        not marks
        and not lane.records
        and (
            (ticket.lane == 1 and slot in (12, 13, 19))
            or (ticket.lane == 2 and reg.frozen is not None and slot == 8)
        )
    ):
        return opening_operation(ticket.ticket, slot), sample, slot
    if not marks and slot == 8:
        # Ordinary input sealing has no dispatch position.
        return UUID(int=0), sample, slot
    (entry,) = marks
    entry.check()
    if entry.ticket != ticket.ticket or entry.position != 7:
        raise PermissionError("Different candidate grant.")
    from game_market_intel.research_reports.quality_pair.experiment_stream import (
        Inputs,
    )

    inputs = Inputs.model_validate_json(entry.content)
    if inputs.spec.sample != sample or inputs.spec.study != reg.order.rules.study:
        raise PermissionError("Different candidate sample.")
    grant = candidate_grant(ticket, entry, reg.order.owner, inputs.spec.root)
    return uuid5(grant.grant_id, f"{grant.binding}/{slot - 7}"), sample, slot


@dataclass(frozen=True, repr=False)
class Reader:
    bridge: Bridge
    archive: Archive
    expected: Hash
    sources: SourceReview

    def gate(self) -> Gate:
        """Require an existing independently committed decision, even on restart."""
        decision = self.read().observed
        return Gate(self, decision, decision.key)

    def read(self) -> Evidence:
        if self.bridge.permit is None or self.expected != self.archive.key:
            raise PermissionError("No independent archive.")
        return self.inspect(self.bridge.snapshot())[1]

    def verify_use(
        self,
        decision: Decision,
        observed: datetime,
        until: datetime,
        suffix: Suffix,
    ) -> Readback:
        """Check the current grant without requiring a running job or a body."""
        b, frozen = self.bridge, self.archive
        if b.permit is None or self.expected != frozen.key:
            raise PermissionError("No independent archive.")
        frozen.bind(decision, b)
        old = frozen.original.source
        prior = Readback(
            now=observed,
            until=until,
            incident=frozen.event.key,
            approved="0" * 64,
            registration=old.registration,
            trace=frozen.trace,
            records=frozen.records,
            custody=frozen.custody,
            policy=b.policy,
            ordinary=dict(zip(frozen.prefix.operations, frozen.ordinary, strict=True)),
            day=frozen.day,
            third=frozen.third,
            review_books=frozen.review_books,
            recovery_books=frozen.recovery_books,
            recheck_books=frozen.recheck_books,
            sealed_books=frozen.sealed_books,
        )
        check_history(frozen.event, prior)
        use = frozen.citation.decisions
        context = UseScope(
            prior=prior,
            suffix=suffix,
            prefix=frozen.prefix,
            projections=frozen.projections,
            approved=decision.rights,
            protocol=use.protocol,
            common=use.common,
            directory=use.directory,
            cutoff=frozen.prefix.generated,
            ticket=decision.ticket,
            deadline=decision.expires,
        )
        frozen.citation.verify(context, synthetic=b.policy.synthetic)
        self.sources.preflight(suffix.target, frozen.event.batch, frozen.prefix, prior)
        return prior

    def inspect(self, snapshot: Snapshot) -> tuple[Statement, Evidence]:
        """Confirm the exact snapshot from fresh DB hashes before reading rights.

        Never trust a statement supplied by the worker. The transaction reading
        terms and the committed reference is separate from both book reads.
        """
        b, frozen = self.bridge, self.archive
        if b.permit is None or self.expected != frozen.key:
            raise PermissionError("No independent archive.")
        scope = b.approval.scope
        b.current()
        statement = independent(b, snapshot)
        if not snapshot.slices:
            raise PermissionError("No issued ticket.")
        first, lane = snapshot.slices[0], snapshot.slices[-1]
        ticket = lane.ticket
        target = b.registration
        with b.factory(scope.owner) as tx:
            active = Terms.read(*tx.evaluation.terms(target.trial))
            try:
                value = tx.evaluation.reference(
                    scope, ticket.ticket, ticket.binding, lane.head
                )
            except DBAPIError as exc:
                if (
                    exc.connection_invalidated
                    or getattr(exc.orig, "sqlstate", None) != "P0002"
                ):
                    raise
                raise MissingPrefix("No confirmed reference.") from None
        obs = Reading.model_validate_json(json.dumps(value, allow_nan=False))
        decision = obs.decision
        b.current()
        until = obs.horizon(ticket, lane.head, b.clock())
        if (
            active != frozen.citation.active
            or first.ticket.lane != 1
            or first.ticket.ticket != decision.ticket
            or first.ticket.binding != decision.head
            or (ticket != first.ticket and first.ticket.stopped is None)
        ):
            raise PermissionError("Different rights or predecessor.")
        op, sample, slot = position(target, lane)
        suffix = Suffix(
            target,
            tuple(r for part in snapshot.slices for r in part.records),
            statement.receipts,
            statement.ordinary,
            statement.day,
        )
        prior = self.verify_use(decision, obs.observed, until, suffix)
        use = frozen.citation.decisions
        current = Current(
            prior=prior,
            suffix=suffix,
            prefix=frozen.prefix,
            projections=frozen.projections,
            approved=decision.rights,
            protocol=use.protocol,
            common=use.common,
            directory=use.directory,
            cutoff=frozen.prefix.generated,
            ticket=decision.ticket,
            deadline=decision.expires,
            operation=op,
            sample=sample,
            slot=slot,
            used=obs.used,
            ordinary=obs.ordinary,
        )
        b.current()
        if not obs.observed <= b.clock() < until:
            raise PermissionError("Stale predecessor observation.")
        return statement, Evidence(
            frozen.event, frozen.citation, current, self.sources, decision
        )
