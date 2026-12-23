"""Check the unsigned comparison prefix of a withdrawn SC152 ticket in memory.

The caller owns custody, the single read and relational checks, including
the two settled answers and their exact journal head. No proposal, current
use, endorsement, source permit or authority to resume is inferred here.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.services.experiment_collection import Projected, _observation
from game_market_intel.services.experiment_directory import (
    Directory,
    Rules,
    Screening,
    screen,
)
from game_market_intel.services.experiment_fresh_plan import FreshPlan
from game_market_intel.services.experiment_native import (
    STEAM,
    _scope,
    require_strategy_terms,
    strategy_uses,
)
from game_market_intel.services.experiment_native_capacity import Report, binding
from game_market_intel.services.experiment_native_replay import bind
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_projection_citation import original
from game_market_intel.services.experiment_steps import Document, verify_at
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
)
from game_market_intel.sources.joint_native_bindings import NativePriceBinding
from tools.experiment_observer_inventory import Projection

_SLOTS = (HISTORY, HISTORY + 1)


@dataclass(frozen=True)
class Check:
    slot: int
    status: str
    verified: bool = False
    projection: bool = False
    reviewed: bool | None = None
    checksum: str | None = None
    captured: datetime | None = None
    recorded: datetime | None = None


@dataclass(frozen=True)
class Inventory:
    verified: bool
    reason: str
    groups: tuple[Check, ...]


@dataclass(frozen=True, repr=False)
class _Original:
    packet: Registration
    ticket: Ticket
    head: str
    sources: SourceReview
    trace: Trace
    plan: FreshPlan
    generated: datetime
    scope: str | None
    approved: datetime
    quote: NativePriceBinding

    def check(self, previous: tuple[str, ...], earlier: tuple[Report, ...]) -> None:
        t, packet, plan = self.ticket, self.packet, self.plan
        t.schedule(packet.order)
        require_utc(self.generated)
        require_utc(self.approved)
        if (
            packet.citation is None
            or packet.citation.cutoff != self.generated
            or plan.original_trace is None
            or plan.mapping is not None
            or t.lane != 2
            or t.stopped is None
            or t.references(packet)
            or not t.opens <= self.approved < min(t.deadline, t.stopped)
            or t.ticket != plan.ticket
            or plan.sample != packet.targets[1].sample
            or not re.fullmatch("[0-9a-f]{64}", self.head)
            or self.head in ("0" * 64, t.binding)
            or packet.effective_path(2) != tuple(range(HISTORY, HISTORY + WIDTH + 1))
            or bind(packet, previous, earlier, self.sources, t.opens) != t.binding
        ):
            raise PermissionError
        state = self.sources.live[1]
        if state.generated not in (None, self.generated):
            raise PermissionError
        original(packet, t, plan.original_trace, state.permits)
        plan.root.check(state.plan)

    def history(self, doc: Document, entry: Attempt) -> None:
        state = self.sources.live[1]
        subject = state.plan.target.steam
        request = HistoryRequest(
            binding=self.quote,
            window_start=self.generated - timedelta(days=365),
            window_end=self.generated,
        )
        expected = binding(
            self.sources.order,
            self.sources.order.lanes[1],
            subject,
            entry.call,
            None,
            cutoff=self.generated,
        )
        value = doc.data
        if (
            doc.binding != expected
            or not isinstance(self.quote, NativePriceBinding)
            or self.quote.native_identity != "steam"
            or self.quote.selection_revision != 1
            or self.quote.steam_app_id != subject
            or not isinstance(value, HistorySnapshot)
            or value.request != request
            or value.use
            != self.plan.history.resolve(request, doc.captured, state.plan.closes)
            or entry.observed is None
            or not entry.issued <= value.retrieved_at <= entry.observed
            or value.response_bytes != entry.received
            or not value.observations
        ):
            raise PermissionError

    def selection(self, at: datetime) -> tuple[int, str, str | None]:
        """Replay ScreeningBasis.resolve with only the independently bound metadata."""
        basis = self.plan.screening
        target = self.sources.live[1].plan
        key, cutoff = self.scope, self.generated
        citation = self.packet.citation
        for stamp in (basis.captured, basis.through):
            require_utc(stamp)
        if (
            citation is None
            or key is not None
            and (
                not re.fullmatch("[0-9a-f]{64}", key)
                or key in ("0" * 64, citation.scope)
            )
            or not target.opens <= basis.captured <= self.approved < target.closes
            or not cutoff <= self.approved
            or cutoff > basis.through
            or len({f.evidence for f in basis.facts}) != len(basis.facts)
        ):
            raise PermissionError
        rules = Rules(
            version="comparison-index-v1",
            plan=target.key,
            origin="project",
            method=basis.method,
            permission=basis.permission,
            criteria=basis.criteria,
            cutoff=cutoff,
            target_features=basis.target_features,
            opens=target.opens,
            until=target.closes,
        )
        directory = Directory(
            rules=rules.key, captured=basis.captured, entries=basis.entries
        )
        facts = []
        for fact in basis.facts:
            require_utc(fact.as_of)
            require_utc(fact.expires)
            if (
                fact.as_of > cutoff
                or fact.expires <= self.approved
                or fact.evidence == "0" * 64
            ):
                raise PermissionError
            # Without the rebound key, check eligibility only. Never substitute
            # the SC151 scope or use this provisional ranking as a review pin.
            evidence = fact.evidence
            if key is not None:
                evidence = digest(
                    [fact.model_dump(mode="json"), basis.through.isoformat(), key]
                )
            facts.append(
                fact.model_copy(update={"as_of": cutoff, "evidence": evidence})
            )
        review = Screening(
            directory=directory.key,
            cutoff=cutoff,
            reviewed=self.approved,
            assessments=tuple(facts),
        )
        decisions = screen(
            target,
            rules,
            directory,
            review,
            approved=rules.key,
            current=rules.key,
            reviewed=review.key,
            at=at,
        )
        (app,) = (d.steam for d in decisions if d.reason == "keep")
        name = next(item.name for item in directory.entries if item.steam == app)
        return app, name, review.key if key is not None else None

    def store(self, doc: Document, entry: Attempt) -> bool | None:
        plan = self.plan
        (scope,) = plan.scopes
        (grant,) = plan.grants
        end = self.packet.order.closes
        app, name, reviewed = self.selection(doc.captured)
        if reviewed is not None and doc.binding != binding(
            self.sources.order, self.sources.order.lanes[1], app, entry.call, reviewed
        ):
            return False
        uses = strategy_uses(plan.root.steam, set(STEAM), end)
        uses.add(("itad", plan.root.price_use.version))
        uses.update(strategy_uses(scope, set(STEAM), end))
        require_strategy_terms(uses, plan.terms, end, plan.history.synthetic)
        value = doc.data
        if (
            _scope(scope, STEAM, end) != str(app)
            or scope.research_object.title != name
            or scope.purchase_selection is not None
            or not all(u.model_text for u in scope.use_versions)
            or grant.run in {s.plan.run for s in self.sources.live}
            or not all(
                g.int for g in (grant.run, grant.manifest, grant.store, grant.reviews)
            )
            or not isinstance(value, Projected)
            or value.steam is not None
            or value.igdb is not None
        ):
            raise PermissionError
        row = value.row
        if (
            row.source.stream != "steam_store"
            or row.official_site_record is not None
            or not row.has_substantive_evidence
            or any(f.kind not in ("store_text", "steam_offer") for f in row.facts)
            or not any(f.kind == "store_text" and f.model_eligible for f in row.facts)
        ):
            raise PermissionError
        outcome = _observation(
            (entry,), "steam_store", row, grant.store, grant.manifest, doc.captured
        )
        facts = {f.fact_id: f for f in row.facts if f.model_eligible}
        source = PublicationSource.capture(row)
        if source.resolve(scope, outcome, facts, end, plan.history.synthetic) != row:
            raise PermissionError
        return True if reviewed is not None else None

    def item(self, slot: int, entry: Attempt, rows: tuple[Projection, ...]) -> Check:
        matches = [r for r in rows if r.slot == slot]
        if len(matches) != 1:
            return Check(slot, "duplicate" if matches else "missing")
        row = matches[0]
        phase = "receipt"
        try:
            require_utc(row.recorded)
            t = self.ticket
            if (
                not entry.confirmed
                or not entry.received
                or entry.observed is None
                or entry.permit in {p for s in self.sources.live for p in s.permits}
                or not self.approved <= entry.issued <= entry.observed <= row.recorded
                or t.stopped is None
                or row.recorded > t.stopped
            ):
                return Check(slot, phase)
            phase = "projection_binding"
            if (
                type(row.slot) is not int
                or row.ticket != t.ticket
                or row.sample != self.plan.sample
                or row.prior != self.head
                or row.binding != entry.scope
                or row.binding == "0" * 64
                or not row.worker.int
                or type(row.generation) is not int
                or row.generation <= 0
                or type(row.content) is not bytes
                or not 0 < len(row.content) <= 4194304
                or type(row.checksum) is not bytes
                or sha256(row.content).digest() != row.checksum
            ):
                return Check(slot, phase)
            phase = "document"
            doc = Document.model_validate_json(row.content)
            if (
                doc.pack() != row.content
                or doc.slot != slot
                or doc.binding != row.binding
            ):
                return Check(slot, phase)
            phase = "checkpoint"
            verify_at(self.packet, t, doc, self.trace, row.recorded, self.head)
            reviewed = None
            if slot == HISTORY:
                phase = "history"
                self.history(doc, entry)
            else:
                phase = "store"
                reviewed = self.store(doc, entry)
                if reviewed is False:
                    return Check(slot, "review_binding", reviewed=False)
            valid = slot == HISTORY or reviewed is True
            return Check(
                slot,
                "verified_unsigned" if valid else "review_pending",
                verified=valid,
                projection=True,
                reviewed=reviewed,
                checksum=row.checksum.hex(),
                captured=doc.captured,
                recorded=row.recorded,
            )
        except (JointStop, ValueError, PermissionError):
            return Check(slot, phase)
        except Exception:
            return Check(slot, "unknown")


def inspect_comparisons(
    *,
    packet: Registration,
    ticket: Ticket,
    head: str,
    sources: SourceReview,
    trace: Trace,
    projections: tuple[Projection, ...],
    plan: FreshPlan,
    generated: datetime,
    scope: str | None,
    approved: datetime,
    quote: NativePriceBinding,
    previous: tuple[str, ...],
    earlier: tuple[Report, ...],
) -> Inventory:
    """Historical integrity only. scope is the SC152 rebound collection key."""
    pending = tuple(Check(slot, "unknown") for slot in _SLOTS)
    try:
        prior = _Original(
            packet,
            ticket,
            head,
            sources,
            trace,
            plan,
            generated,
            scope,
            approved,
            quote,
        )
        prior.check(previous, earlier)
        if tuple(r.call for r in trace.receipts) != contacts(_SLOTS):
            return Inventory(False, "trace_route", pending)
        first, second = trace.receipts
        if (
            first.permit == second.permit
            or first.observed is None
            or first.observed > second.issued
            or first.scope == second.scope
        ):
            return Inventory(False, "trace_order", pending)
        groups = tuple(
            prior.item(slot, receipt, projections)
            for slot, receipt in zip(_SLOTS, trace.receipts, strict=True)
        )
        if tuple(r.slot for r in projections) != _SLOTS:
            return Inventory(False, "projection_set", groups)
        a, b = projections
        if a.generation >= b.generation or a.recorded > second.issued:
            return Inventory(False, "projection_order", groups)
        if not all(group.verified for group in groups):
            return Inventory(False, "incomplete", groups)
        return Inventory(True, "verified_unsigned", groups)
    except (JointStop, ValueError, PermissionError):
        return Inventory(False, "original_binding", pending)
    except Exception:
        return Inventory(False, "unknown", pending)
