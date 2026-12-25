"""Join a restricted, completed inspection to the operator's new read.

The host pins the closed inspection outside the application. No stored ticket,
response bytes, lease, new right or currently executable decision is accepted
from the inspection. Only its missing report digest is needed from custody.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid5

from pydantic import StrictInt

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    LookupRetry,
    RecheckTransfer,
    Registration,
    ReviewTransfer,
    SealedTransfer,
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Commit
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_key_order import (
    Recovery,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_carry import Suffix, quote
from game_market_intel.services.experiment_continuation import Current
from game_market_intel.services.experiment_incident import (
    Incident,
    Readback,
    check_history,
)
from game_market_intel.services.experiment_paid import CompletedPrefix
from game_market_intel.services.experiment_prefix_decision import (
    SourceReview,
    evaluate,
    interrupted_inventory,
    terms,
)
from game_market_intel.services.experiment_reference_gate import Original
from game_market_intel.services.experiment_reference_rights import Citation
from game_market_intel.services.experiment_review_books import opening_operation
from tools.experiment_reference_claim import Observation


class _Closed(Frozen):
    """Exact flat projection written after the read-only audit was closed."""

    plan: Hash
    source: Hash
    build: Commit
    asof: datetime
    at: datetime
    proof: Hash
    ledger: Hash
    entries: StrictInt
    retained: StrictInt
    answered: StrictInt
    completed: Hash
    incident: Hash
    collection: Hash
    journal: Hash
    output: Hash
    contacts: Hash
    postings: Hash
    rights: Hash
    evaluation: Hash
    fresh_until: datetime
    generated: datetime


@dataclass(frozen=True, repr=False)
class Seal:
    checksum: Hash
    plan: Hash
    source: Hash
    build: Commit

    def _read(self, data: bytes) -> _Closed:
        if not 0 < len(data) < 3000 or sha256(data).hexdigest() != self.checksum:
            raise PermissionError("Wrong custody receipt.")
        try:
            closed = _Closed.model_validate_json(data, strict=True)
            canonical = json.dumps(
                json.loads(data), sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode("ascii")
            for stamp in (closed.asof, closed.at, closed.generated, closed.fresh_until):
                require_utc(stamp)
        except (TypeError, ValueError, OverflowError, RecursionError):
            pass
        else:
            if (
                canonical == data
                and (closed.plan, closed.source, closed.build)
                == (self.plan, self.source, self.build)
                and (closed.entries, closed.retained, closed.answered) == (7, 5, 2)
                and "0" * 64 not in closed.model_dump().values()
                and closed.build != "0" * 40
                and closed.generated < closed.fresh_until
                and closed.asof <= closed.at
            ):
                return closed
        raise PermissionError("Invalid closed inspection.")

    def restore(
        self,
        data: bytes,
        event: Incident,
        view: Readback,
        original: Original,
        *,
        journal: Hash,
    ) -> CompletedPrefix:
        """Only metadata. Never query the original material to assemble a claim."""
        closed = self._read(data)
        check_history(event, view)
        window = original.source
        ticket = window.ticket
        window.require(ticket.opens, closed=True)
        rows = view.records
        prior = view.trace.receipts[:16]
        if (
            window.registration != view.registration
            or window.batch != event.batch
            or ticket.lane != 1
            or ticket.stopped != event.closure.stopped
            or event.closure.retained != closed.retained
            or not event.closure.stopped <= closed.asof <= closed.at <= view.now
            or closed.incident != event.key
            or closed.ledger != event.ledger
            or closed.journal != journal
            or closed.rights != window.rights.key
            or closed.evaluation
            != digest([view.registration.scope, original.reviewers])
            or len(set(original.reviewers)) != 3
            or tuple(row.slot for row in rows) != (1, 2)
            or any(row.issued is None or row.issued < closed.generated for row in rows)
            or closed.postings != digest([r.model_dump(mode="json") for r in rows])
            or not ticket.opens <= closed.generated <= event.issued
            or any(r.observed is None or r.observed > closed.generated for r in prior)
            or closed.fresh_until
            != min(
                min(r.issued for r in prior) + timedelta(seconds=ACQUISITION_SECONDS),
                window.rights.valid_until,
                ticket.deadline,
            )
        ):
            raise PermissionError("Changed historical evidence.")
        result = CompletedPrefix(
            incident=event.key,
            ticket=ticket.ticket,
            operations=(rows[0].operation, rows[1].operation),
            collection=closed.collection,
            journal=journal,
            output=closed.output,
            contacts=closed.contacts,
            postings=closed.postings,
            rights=closed.rights,
            evaluation=closed.evaluation,
            fresh_until=closed.fresh_until,
            generated=closed.generated,
        )
        if result.key != closed.completed:
            raise PermissionError("Changed original positions or digest.")
        return result


@dataclass(frozen=True, repr=False)
class Opening:
    """Draft from authenticated projections. All decisions are external."""

    event: Incident
    history: Readback
    prefix: CompletedPrefix
    projections: tuple[Hash, ...]
    sources: SourceReview
    citation: Citation
    # These three pins belong to the current independently observed scope.
    protocol: Hash
    common: Hash
    directory: Hash

    def _inventory(
        self, sealed: SealedTransfer | None, lookup_retry: LookupRetry | None
    ) -> Hash | None:
        if sealed is None:
            if lookup_retry is not None:
                raise PermissionError("No sealed pair for lookup risk.")
            return None
        books = self.history.sealed_books
        if books is None or books.transfer() != sealed:
            raise PermissionError("Different closed case or source assignment.")
        return interrupted_inventory(self.sources, lookup_retry)

    def draft(
        self,
        packet: Registration,
        *,
        acquisition_seconds: Literal[180] | None = None,
        settled: SettledDraft | None = None,
        review: ReviewTransfer | None = None,
        recovery: Recovery | None = None,
        recheck: RecheckTransfer | None = None,
        sealed: SealedTransfer | None = None,
        lookup_retry: LookupRetry | None = None,
        frozen: FrozenTransfer | None = None,
    ) -> tuple[Registration, Citation]:
        """Derive the only permissible residual seal before enrolling a ticket."""
        packet.pack()
        if packet.frozen is not None and packet.frozen != frozen:
            raise PermissionError("Changed frozen comparison.")
        self._inventory(sealed, lookup_retry)
        prior = self.history.registration
        uses = self.citation.decisions
        if (
            packet.continuation is not None
            or uses.prefix != self.prefix.key
            or self.prefix.incident != self.event.key
            or self.prefix.rights != self.citation.original.key
            or self.prefix.generated != uses.cutoff
            or (self.protocol, self.common, self.directory)
            != (uses.protocol, uses.common, uses.directory)
            or set(prior.budget.samples).intersection(packet.budget.samples)
            or uses.opens != packet.order.opens
            or uses.closes != packet.order.closes
        ):
            raise PermissionError("Different mandate or records.")
        intent = Continuation(
            acquisition_seconds=acquisition_seconds,
            draft=settled,
            review=review,
            recovery=recovery,
            recheck=recheck,
            sealed=sealed,
            lookup_retry=lookup_retry,
            origin=self.prefix.ticket,
            original_seal=prior.seal,
            operations=self.prefix.operations,
            ticket=uses.ticket,
            allocation=self.sources.order.key,
            paths=tuple(lane.path for lane in self.sources.order.lanes),
            terms=terms(self.citation),
            until=uses.closes,
        )
        target = packet.model_copy(
            update={
                "version": "paired-continuation-v1",
                "continuation": intent,
                "frozen": frozen,
            }
        )
        carry = quote(self.event, self.history, target, batch=self.event.batch)
        if carry.operations != self.prefix.operations:
            raise PermissionError("Different original settlements.")
        new = target.model_copy(update={"budget": carry.budget})
        new.pack()
        self.sources.preflight(new, self.event.batch, self.prefix, self.history)
        return new, replace(
            self.citation, decisions=uses.model_copy(update={"carry": carry.key})
        )

    def observe(
        self,
        suffix: Suffix,
        *,
        request: UUID,
        approved: Hash,
        binding: Hash,
        basis: Hash,
        operation: UUID,
        day_used: int,
        ordinary: int,
        synthetic: bool = False,
        following: UUID | None = None,
    ) -> Observation:
        """Re-evaluate the independent snapshot before claiming."""
        packet = suffix.target
        packet.pack()
        uses = self.citation.decisions
        link = packet.continuation
        if link is None:
            raise PermissionError("Expected an unopened physical suffix.")
        pair = link.sealed
        slot = len(link.execution_positions) + 1
        if pair is not None:
            # Quote the first unpaid position of the second sample only.
            slot = len(packet.second_execution) + 1
            if (
                not isinstance(following, UUID)
                or not following.int
                or following
                in (
                    request,
                    link.ticket,
                    link.origin,
                    pair.ticket,
                    packet.order.owner,
                    packet.order.rules.study,
                    packet.trial,
                    *packet.budget.samples,
                    *link.execution_positions,
                )
                or link.draft is None
                or following == link.draft.previous
                or link.review is None
                or following in (link.review.ticket, link.review.failed)
                or link.recovery is None
                or following == link.recovery.ticket
                or link.recheck is None
                or following in (link.recheck.ticket, link.recheck.failed)
                or link.lookup_retry is not None
                and {following, operation} & link.lookup_retry.identities
                or packet.frozen is not None
                and (
                    slot != 8
                    or {request, following, operation} & packet.frozen.identities
                    or operation != opening_operation(following, slot)
                )
                or packet.frozen is None
                and operation != uuid5(following, f"control-v1/{slot}")
            ):
                raise PermissionError("Different second sample opening.")
        elif following is not None or (
            link.review is not None
            and operation != opening_operation(link.ticket, slot)
        ):
            raise PermissionError("Expected an unopened physical suffix.")
        if (
            suffix.records
            or suffix.custody
            or suffix.ordinary
            or uses.opens != packet.order.opens
            or uses.closes != packet.order.closes
            or operation in (request, uses.ticket, self.prefix.ticket)
        ):
            raise PermissionError("Expected an unopened physical suffix.")
        current = Current(
            prior=self.history,
            suffix=suffix,
            prefix=self.prefix,
            projections=self.projections,
            approved=approved,
            protocol=self.protocol,
            common=self.common,
            directory=self.directory,
            cutoff=self.prefix.generated,
            ticket=uses.ticket,
            deadline=packet.order.closes,
            operation=operation,
            sample=packet.targets[1 if pair else 0].sample,
            slot=slot,
            used=day_used,
            ordinary=ordinary,
        )
        decision = evaluate(
            self.event,
            self.citation,
            current,
            request=request,
            binding=binding,
            basis=basis,
            sources=self.sources,
            synthetic=synthetic,
        )
        return Observation(
            decision,
            self.history.now,
            self.history.until,
            sealed_inventory=self._inventory(pair, link.lookup_retry),
            frozen=packet.frozen,
        )
