"""Inspect a withdrawn second target at its original, unsigned proposal.

The authorized caller owns the single read, relational provenance and current
custody checks. No worker, live clock, endorsement or reuse grant exists here.
Only status, projection digests and the verified original cutoff can leave.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointDescriptor,
    JointStop,
)
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    LOOKUP,
    ROOT,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.services.experiment_collection import Projected, _observation
from game_market_intel.services.experiment_fresh_plan import FreshPlan
from game_market_intel.services.experiment_native_capacity import Report, binding
from game_market_intel.services.experiment_native_reader import Material
from game_market_intel.services.experiment_native_replay import FreshLane, bind
from game_market_intel.services.experiment_native_root import _MATERIAL, _extend
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_steps import Document, subset, verify_at
from game_market_intel.services.experiment_supplement import steam_receipts
from game_market_intel.services.joint_game_evidence import receipt_outcome
from game_market_intel.sources.itad_projection import ItadSnapshot

_PATH = ROOT + LOOKUP
_SLOTS = (ROOT[0], ROOT[1], LOOKUP[0])


@dataclass(frozen=True, repr=False)
class Projection:
    """Original evaluation_projections columns. Never serialize or log a row."""

    sample: UUID
    slot: int
    binding: str
    ticket: UUID
    prior: str
    worker: UUID
    generation: int
    recorded: datetime
    checksum: bytes
    content: bytes


@dataclass(frozen=True)
class GroupCheck:
    slot: int
    status: str
    verified: bool = False
    checksum: str | None = None


@dataclass(frozen=True)
class InventoryCheck:
    verified: bool
    reason: str
    groups: tuple[GroupCheck, ...]
    checked: bool | None = None
    inventory: bool | None = None
    receipt: bool | None = None
    scope: bool | None = None
    review: bool | None = None
    proof: bool | None = None
    cutoff: datetime | None = None


@dataclass(frozen=True, repr=False)
class _Original:
    packet: Registration
    ticket: Ticket
    proposal: Witness
    trace: Trace
    plan: FreshPlan
    sources: SourceReview
    previous: tuple[str, ...]
    earlier: tuple[Report, ...]
    seen: frozenset[UUID]

    def check(self) -> None:
        t, p, w = self.ticket, self.packet, self.proposal
        t.schedule(p.order)
        link = p.continuation
        if (
            link is None
            or link.lookup_retry is None
            or link.lookup_retry.observer is not None
            or t.lane != 2
            or t.stopped is None
            or t.references(p)
            or w.approved is not None
            or w.prior != t.binding
            or self.plan.ticket != t.ticket
            or self.plan.sample != p.targets[1].sample
            or self.plan.mapping is not None
            or self.sources.live[1].generated is not None
            or self.seen != frozenset(k for s in self.sources.live for k in s.permits)
            or bind(p, self.previous, self.earlier, self.sources, t.opens) != t.binding
        ):
            raise PermissionError
        self.plan.root.check(self.sources.live[1].plan)

    def checked(self) -> bool:
        t, w = self.ticket, self.proposal
        require_utc(w.checked)
        require_utc(w.proposed)
        start = self.trace.receipts[0].issued
        require_utc(start)
        return (
            t.stopped is not None
            and t.opens <= start <= w.checked <= w.proposed <= t.stopped
            and w.proposed < t.deadline
            and w.proposed - start < timedelta(seconds=self.packet.acquisition_seconds)
        )

    def document(self, row: Projection) -> Document:
        first = row.slot
        require_utc(row.recorded)
        attempts = subset(self.trace, first).receipts
        state = self.sources.live[1]
        expected = binding(
            self.sources.order,
            self.sources.order.lanes[1],
            state.plan.target.steam,
            contacts((first,))[0],
            None,
        )
        if (
            type(first) is not int
            or row.ticket != self.ticket.ticket
            or row.sample != self.plan.sample
            or row.prior != self.ticket.binding
            or row.binding != expected
            or not row.worker.int
            or type(row.generation) is not int
            or row.generation <= 0
            or type(row.content) is not bytes
            or not 0 < len(row.content) <= 4194304
            or type(row.checksum) is not bytes
            or sha256(row.content).digest() != row.checksum
            or not attempts
            or any(
                not a.received
                or a.permit in self.seen
                or a.observed is None
                or not a.observed <= row.recorded <= self.proposal.checked
                for a in attempts
            )
        ):
            raise PermissionError
        doc = Document.model_validate_json(row.content)
        if doc.slot != first or doc.binding != expected or doc.pack() != row.content:
            raise PermissionError
        verify_at(
            self.packet,
            self.ticket,
            doc,
            self.trace,
            self.proposal.checked,
            row.prior,
        )
        value = doc.data
        if first == LOOKUP[0]:
            if (
                not isinstance(value, ItadSnapshot)
                or not attempts[-1].issued <= value.retrieved_at <= doc.captured
            ):
                raise PermissionError
            self.plan.root.bind(state.plan, value, self.trace)
        else:
            stream = "steam_store" if first == ROOT[0] else "steam_reviews"
            if (
                not isinstance(value, Projected)
                or value.igdb is not None
                or value.steam is not None
                or value.row.source.stream != stream
                or value.row.official_site_record is not None
                or not value.row.has_substantive_evidence
                or stream == "steam_reviews"
                and (value.row.received is None or value.row.excluded is None)
            ):
                raise PermissionError
            PublicationSource.capture(value.row).require_binding(
                self.plan.root.steam, state.plan.closes, self.plan.history.synthetic
            )
        return doc

    def rebuild(self, docs: list[Document]) -> Collection:
        """Recompute native-root-v1 without synthesizing a live reader or lease."""
        first, second, last = docs
        a, b, quote = first.data, second.data, last.data
        if (
            not isinstance(a, Projected)
            or not isinstance(b, Projected)
            or not isinstance(quote, ItadSnapshot)
            or first.captured > self.trace.receipts[1].issued
            or second.captured > self.trace.receipts[WIDTH].issued
        ):
            raise PermissionError
        cutoff = last.captured
        pair = Material(a.row, b.row, cutoff)
        plan = self.sources.live[1].plan
        steam = self.plan.root.steam
        grants = self.plan.root.bind(plan, quote, self.trace)
        scope = grants.scope
        pin = digest(
            [
                "native-root-grants-v1",
                self.packet.seal,
                str(self.ticket.ticket),
                self.ticket.binding,
                steam.sha256,
                scope.sha256,
                grants.trace,
                str(grants.manifest),
                str(grants.store),
                str(grants.reviews),
                str(grants.price),
                digest(_MATERIAL.dump_python(pair, mode="json", warnings="error")),
                digest(quote.model_dump(mode="json")),
            ]
        )
        store, reviews = _extend(pair.store, scope), _extend(pair.reviews, scope)
        restored = _extend(store, steam), _extend(reviews, steam)
        if restored != (pair.store, pair.reviews):
            raise PermissionError
        attempts = self.trace.receipts
        details = steam_receipts(store, reviews, attempts[:WIDTH])
        price = project_joint_source(
            scope,
            "itad",
            quote,
            scope.use_versions[-1],
            synthetic=self.plan.history.synthetic,
        )
        rows = (store, reviews, price)
        used = {
            stream: _observation(
                calls,
                stream,
                row,
                grant,
                grants.manifest,
                cutoff,
                lookup_retry=stream == "itad",
            )
            for stream, row, grant, calls in zip(
                scope.requested_streams,
                rows,
                (grants.store, grants.reviews, grants.price),
                (attempts[:1], attempts[1:WIDTH], attempts[WIDTH:]),
                strict=True,
            )
        }
        data = Collection(
            version="paired-collection-v1",
            owner=plan.owner,
            study=plan.study,
            sample=plan.target.sample,
            run=plan.run,
            generated=cutoff,
            descriptor=JointDescriptor(scope=scope),
            outcomes=tuple(
                used[s]
                if s in used
                else receipt_outcome(
                    s, "not_requested", requested=False, manifest=grants.manifest
                )
                for s in STREAMS
            ),
            sources=tuple(PublicationSource.capture(row) for row in rows),
            eligible=tuple(f for row in rows for f in row.facts if f.model_eligible),
            evidence=digest(["native-root-v1", plan.key, pin, details]),
        )
        if (
            data.resolve(
                expected=data.key,
                deadline=plan.closes,
                synthetic=self.plan.history.synthetic,
            )
            != rows
        ):
            raise PermissionError
        return data

    def inspect(self, rows: tuple[Projection, ...]) -> InventoryCheck:
        unavailable = tuple(GroupCheck(slot, "unknown") for slot in _SLOTS)
        self.check()
        if tuple(a.call for a in self.trace.receipts) != contacts(_PATH):
            return InventoryCheck(False, "trace_route", unavailable, receipt=False)
        if not self.checked():
            return InventoryCheck(False, "original_time", unavailable, checked=False)
        checks = []
        docs = []
        for slot in _SLOTS:
            matching = [row for row in rows if row.slot == slot]
            if len(matching) != 1:
                checks.append(GroupCheck(slot, "duplicate" if matching else "missing"))
                continue
            row = matching[0]
            try:
                doc = self.document(row)
            except (JointStop, ValueError, PermissionError):
                checks.append(GroupCheck(slot, "invalid"))
            except Exception:
                checks.append(GroupCheck(slot, "unknown"))
            else:
                checks.append(GroupCheck(slot, "verified", True, row.checksum.hex()))
                docs.append(doc)
        witness = self.proposal
        result = InventoryCheck(
            False,
            "projection",
            tuple(checks),
            checked=True,
            receipt=self.trace.key == witness.receipt,
        )
        if len(docs) != len(_SLOTS):
            return result
        if tuple(row.slot for row in rows) != _SLOTS or any(
            b.generation <= a.generation or b.recorded < a.recorded
            for a, b in zip(rows, rows[1:], strict=False)
        ):
            return replace(result, reason="projection_order")
        raw = ",".join(f"{r.slot}/{r.checksum.hex()}" for r in rows)
        inventory = sha256(raw.encode("ascii")).hexdigest()
        result = replace(result, inventory=inventory == witness.inventory)
        try:
            data = self.rebuild(docs)
            old, new = self.sources.live
            live = (old, replace(new, generated=data.generated))
            sources = replace(self.sources, live=live)
            lane = FreshLane(
                self.packet, self.previous, self.earlier, sources, data, self.trace
            )
            offer = self.plan.proposal(lane, self.ticket, witness.checked)
        except (JointStop, ValueError, PermissionError):
            return replace(result, reason="collection")
        except Exception:
            return replace(result, reason="unknown")
        result = replace(
            result,
            scope=offer.scope == witness.scope,
            review=offer.review == witness.review,
            proof=offer.proof == witness.proof,
        )
        if not result.inventory or offer.values() != witness.values():
            return replace(result, reason="proposal")
        return replace(
            result, verified=True, reason="verified_unsigned", cutoff=data.generated
        )


def inspect_collection(
    *,
    packet: Registration,
    ticket: Ticket,
    proposal: Witness,
    trace: Trace,
    projections: tuple[Projection, ...],
    plan: FreshPlan,
    sources: SourceReview,
    previous: tuple[str, ...],
    earlier: tuple[Report, ...],
    seen: frozenset[UUID],
) -> InventoryCheck:
    """Historical integrity only. Never approve a stopped ticket or stale grant."""
    original = _Original(
        packet, ticket, proposal, trace, plan, sources, previous, earlier, seen
    )
    try:
        return original.inspect(projections)
    except (JointStop, ValueError, PermissionError):
        reason = "original_binding"
    except Exception:
        # Do not expose exception text or convert a verifier fault to invalid data.
        reason = "unknown"
    groups = tuple(GroupCheck(s, "unknown") for s in _SLOTS)
    return InventoryCheck(False, reason, groups)
