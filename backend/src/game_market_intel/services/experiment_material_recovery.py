"""Restore the exact native model inputs on the authenticated successor lease.

The live reader owns acquisition. Here even a missing projection cannot
reach a collector. Keep the historical parent in all original attestations,
and use the latest journal tip and worker fence for present-day authority.
"""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    ROOT,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    reference_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_history_contract import HistorySnapshot, HistoryUse
from game_market_intel.sources.itad_projection import ItadSnapshot

from .experiment_collection import Projected
from .experiment_comparison_prefix import PaidComparison
from .experiment_native import STEAM, require_history, retained_history
from .experiment_native_capacity import Report
from .experiment_native_reader import Material, SealedReader
from .experiment_native_replay import FreshLane
from .experiment_native_root import Grants, TargetTerms, _assemble
from .experiment_native_strategy import Inspection, Lineage, Result, _join
from .experiment_prefix_decision import SourceReview
from .experiment_projection_citation import require_group
from .experiment_reference_gate import Evidence
from .experiment_sealed_sources import read
from .experiment_steps import Document


def _documents(
    reader: SealedReader,
    journal: Journal,
    evidence: Evidence,
    *,
    strategy: bool,
    scopes: tuple[JointScope, ...],
    target: Collection | None = None,
    comparison_trace: Trace | None = None,
    paid: list[PaidComparison] | None = None,
    frozen_inputs: list[Inputs] | None = None,
) -> tuple[Document, ...]:
    w, route, mark = reader.worker, reader.route, reader.mark
    inventory = evidence.sources.live
    lane = w.ticket.lane
    if (
        journal.ticket != w.ticket
        or journal.head != reader.tip
        or len(journal.checkpoints) <= int(strategy)
        or journal.checkpoints[int(strategy)] != mark
        or not 1 <= lane <= len(inventory)
        or route.allocation != evidence.sources.order
        or route.ledger != evidence.sources.ledger
        or strategy != (target is not None)
    ):
        raise PermissionError("Not the current source lane.")
    if target is not None and lane > 1:
        snapshot = inventory[lane - 1]
        if snapshot.generated not in (None, target.generated):
            raise PermissionError("Changed fresh target time.")
        inventory = (
            *inventory[: lane - 1],
            replace(snapshot, generated=target.generated),
            *inventory[lane:],
        )
    if route.inventory != inventory:
        raise PermissionError("Different source allocation.")
    first = HISTORY if strategy else ROOT[0]
    _, app, _ = route.subject(w, first)
    reader.check(first, mark.evidence)
    path = route.allocation.lanes[lane - 1]
    if len(scopes) != (path.references if strategy else 1):
        raise PermissionError("Missing source rights.")
    for group, scope in enumerate(scopes):
        start = HISTORY + 1 + group * WIDTH if strategy else ROOT[0]
        for i, stream in enumerate(STEAM):
            if lane == 2 and path.retained is not None:
                route.validate_target(w, start + i, stream, scope=scope)
            else:
                route.proof(w, start + i, stream, scope=scope)
            reader.check(start + i, scope.sha256)
    if not strategy:
        slot = path.path[WIDTH]
        if lane == 2 and path.retained is not None:
            route.validate_target(w, slot, "itad", steam=app)
            reader.check(slot, mark.evidence)
        else:
            reader.check(slot, route.proof(w, slot, "itad", steam=app))
    return read(
        w,
        journal,
        evidence,
        strategy=strategy,
        until=reader.until,
        comparison_trace=comparison_trace,
        paid=paid,
        frozen_inputs=frozen_inputs,
    )


def _material(
    reader: SealedReader,
    first: int,
    steam: JointScope,
    store: Document,
    reviews: Document,
    prefix: PaidComparison | None = None,
) -> Material:
    rows = []
    for i, (document, stream) in enumerate(zip((store, reviews), STEAM, strict=True)):
        reader.check(first + i, steam.sha256)
        row = document.data
        cited = (
            first == ROOT[0] and reader.worker.bridge.registration.citation is not None
        ) or (
            prefix is not None
            and first == HISTORY + 1
            and i == 0
            and document == prefix.store
        )
        if cited and reader.worker.bridge.registration.dispatch_retry is not None:
            reader.route.validate_target(reader.worker, first + i, stream, scope=steam)
            expected = document.binding
        else:
            expected = reader.route.proof(reader.worker, first + i, stream, scope=steam)
        if (
            not isinstance(row, Projected)
            or document.slot != first + i
            or row.row.source.stream != stream
            or (not cited and document.binding != expected)
        ):
            raise PermissionError("Different store or review projection.")
        PublicationSource.capture(row.row).require_binding(
            steam, reader.worker.bridge.registration.order.closes, reader.synthetic
        )
        rows.append(row.row)
    return Material(rows[0], rows[1], reviews.captured)


def fresh(
    reader: SealedReader,
    journal: Journal,
    evidence: Evidence,
    steam: JointScope,
    grants: Grants | TargetTerms,
    previous: tuple[Hash, ...],
    earlier: tuple[Report, ...],
    *,
    original_trace: Trace | None = None,
    comparison_trace: Trace | None = None,
    paid_target_run: UUID | None = None,
) -> FreshLane:
    """The price projection completes the fresh target and sets its cutoff."""
    w = reader.worker
    if isinstance(grants, TargetTerms):
        if steam != grants.steam:
            raise PermissionError("Different fresh target.")
        grants.check(reader.route.inventory[w.ticket.lane - 1].plan)
    paid: list[PaidComparison] = []
    controls: list[Inputs] | None = None
    if w.bridge.registration.frozen is not None and len(journal.checkpoints) == 3:
        controls = []
    store, reviews, price = _documents(
        reader,
        journal,
        evidence,
        strategy=False,
        scopes=(steam,),
        comparison_trace=comparison_trace,
        paid=paid,
        frozen_inputs=controls,
    )
    if controls is not None and len(controls) != 1:
        raise PermissionError("Missing or duplicate control transfer.")
    pair = _material(reader, ROOT[0], steam, store, reviews)
    quote = price.data
    snap, app, _ = reader.route.subject(w, ROOT[0])
    item = w.bridge.registration.citation
    if item is not None and w.bridge.registration.dispatch_retry is not None:
        reader.route.validate_target(w, price.slot, "itad", steam=app)
        expected = price.binding
    else:
        expected = reader.route.proof(w, price.slot, "itad", steam=app)
    if (
        not isinstance(quote, ItadSnapshot)
        or price.slot != reader.route.allocation.lanes[w.ticket.lane - 1].path[WIDTH]
        or (item is None and price.binding != expected)
        or (item is None) != (original_trace is None)
    ):
        raise PermissionError("Different price projection.")
    reader.check(price.slot, price.binding)
    trace = w.trace()
    if original_trace is not None:
        if trace.receipts or item is None or item.receipt != original_trace.key:
            raise PermissionError("Duplicate or unrelated acquisition.")
        trace = original_trace
        for doc in (store, reviews, price):
            require_group(doc, trace, item.cutoff)
    if isinstance(grants, TargetTerms):
        grants = grants.bind(snap.plan, quote, trace)
    data = _assemble(
        reader, trace, steam, replace(pair, captured=price.captured), quote, grants
    )
    if paid_target_run is not None:
        if w.ticket.lane != 2 or not paid or paid[0].third is None or item is None:
            raise PermissionError("No paid target to replay.")
        data = data.model_copy(update={"paid_target_run": paid_target_run})
    inventory = list(reader.route.inventory)
    inventory[w.ticket.lane - 1] = replace(snap, generated=data.generated)
    review = SourceReview(
        reader.route.allocation, tuple(inventory), reader.route.ledger
    )
    lane = FreshLane(
        w.bridge.registration,
        previous,
        earlier,
        review,
        data,
        trace,
        rebound=data.key if item is not None else None,
        prefix=paid[0] if paid else None,
        frozen_inputs=controls[0] if controls else None,
    )
    root = lane.root(w.ticket, reader.mark.recorded, synthetic=reader.synthetic)
    if root.proof != reader.mark.evidence or root.head != reader.parent:
        raise PermissionError("Changed native collection.")
    reader.check(ROOT[0], root.proof)
    return lane


def comparison(
    reader: SealedReader,
    journal: Journal,
    evidence: Evidence,
    target: Collection,
    original: JointReportExport,
    scopes: tuple[JointScope, ...],
    audit: Inspection,
    lineage: Lineage,
    prefix: PaidComparison | None = None,
    *,
    current_use: HistoryUse | None = None,
) -> Result:
    rows = _documents(
        reader, journal, evidence, strategy=True, scopes=scopes, target=target
    )
    w = reader.worker
    if prefix is not None:
        if (
            w.ticket.lane != 2
            or prefix.pin != w.bridge.registration.comparison
            or len(rows) != 1
            or rows[0].slot != HISTORY + 2
        ):
            raise PermissionError("Different signed comparison prefix.")
        rows = (prefix.history, prefix.store, *rows)
    history, *remaining = rows
    price = history.data
    if (
        not isinstance(price, HistorySnapshot)
        or history.slot != HISTORY
        or (
            prefix is None
            and history.binding
            != reader.route.proof(w, HISTORY, "itad", history=price.request)
        )
        or len(remaining) != 2 * len(scopes)
        or not history.captured <= audit.at <= reader.mark.recorded
    ):
        raise PermissionError("Different history, comparison count or seal.")
    now, end = w.bridge.clock(), w.bridge.registration.order.closes
    if prefix is not None:
        if current_use is None:
            raise PermissionError("Missing comparison use.")
        price = retained_history(price, current_use, now, end, reader.synthetic)
    else:
        require_history(price.request, price.use, now, end, reader.synthetic)
    reader.check(
        HISTORY, digest([price.request.sha256, price.use.model_dump(mode="json")])
    )
    pairs = tuple(
        _material(
            reader,
            HISTORY + 1 + n * WIDTH,
            scope,
            remaining[2 * n],
            remaining[2 * n + 1],
            prefix,
        )
        for n, scope in enumerate(scopes)
    )
    result = _join(
        reader,
        target,
        original,
        scopes,
        price,
        pairs,
        w.native_receipts(),
        audit,
        lineage,
    )
    if lineage.origin is not None:
        origin = lineage.origin
        if origin.journal != journal or origin.evidence != evidence:
            raise PermissionError("Unrelated paid reference.")
        proof = reference_marks(
            origin.destination, w.ticket.binding, result.strategy.key
        )[1][2]
    else:
        proof = result.pin(reader, target, original)
    if proof != reader.mark.evidence:
        raise PermissionError("Changed native strategy.")
    reader.check(HISTORY, proof)
    return result
