"""Bind admitted Steam projections to five new receipts, without model work.

The caller has independently checked the lane, turn scopes and immutable
checkpoint readbacks. The evidence pin commits to each physical operation and
its permitted projection. It grants no access to or retention of raw payloads.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import (
    ACQUISITION_SECONDS,
    STREAMS,
    JointDescriptor,
    JointStop,
)
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Attempt,
)
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_MAX_PROJECTED_ITEMS,
    STEAM_REVIEWS_MAX_RECEIVED_ITEMS,
)

from .experiment_capabilities import Plan
from .experiment_collection import _observation
from .experiment_native import STEAM, _scope
from .experiment_native_capacity import Report
from .joint_game_evidence import receipt_outcome


def _receipts(
    report: Report, plan: Plan, group: int, at: datetime
) -> tuple[int, tuple[Attempt, ...]]:
    require_utc(at)
    picks = report.selected(plan, at)
    trace = report.trace
    if (
        type(group) is not int
        or not 1 <= group <= len(picks) <= 3
        or (trace.owner, trace.study, trace.sample, trace.approval)
        != (plan.owner, plan.study, plan.target.sample, plan.approval)
        or trace.key != report.receipt
        or not plan.opens
        <= report.review.reviewed
        <= report.checked
        <= at
        < plan.closes
        or any(source.expires <= at for source in plan.sources)
        or len({r.permit for r in trace.receipts}) != len(trace.receipts)
    ):
        raise PermissionError("Different study, selection, grant or observation.")
    rows = tuple(r for r in report.evidence if r.call.group == group)
    calls = tuple(
        c.model_copy(update={"group": group}) for c in CALLS if c.provider == "steam"
    )
    if (
        tuple(r.call for r in rows) != calls
        or any(not r.confirmed or not r.received for r in rows)
        or len({r.scope for r in rows[1:]}) != 1
        or rows[0].scope == rows[1].scope
    ):
        raise PermissionError("Incomplete comparison receipts.")
    cursor = report.rules.cutoff if report.inherited else report.review.reviewed
    for index, row in enumerate(rows):
        if report.inherited is not None and index == 1:
            cursor = max(cursor, report.review.reviewed)
        if (
            row.observed is None
            or not cursor <= row.issued <= row.observed <= report.checked
        ):
            raise PermissionError("Comparison calls outside screening or out of order.")
        cursor = row.observed
    return picks[group - 1], rows


def steam_receipts(
    store: JointCollected, reviews: JointCollected, attempts: tuple[Attempt, ...]
) -> list[list[object]]:
    """Require the same parsed Steam strata for a new target or reference."""
    streams = (store, reviews)
    # The ordinary collector deliberately retains the surviving language
    # after a parse failure. Only a full four-stratum projection has totals.
    if (
        type(reviews.received) is not int
        or type(reviews.excluded) is not int
        or not 0
        <= reviews.excluded
        <= reviews.received
        <= (len(attempts) - 1) * STEAM_REVIEWS_MAX_RECEIVED_ITEMS
        or reviews.received - reviews.excluded != len(reviews.facts)
    ):
        raise PermissionError("Incomplete review accounting.")
    if (
        len(attempts) != 5
        or tuple(row.source.stream for row in streams) != STEAM
        or any(
            not row.has_substantive_evidence or row.official_site_record is not None
            for row in streams
        )
        or any(f.kind not in ("store_text", "steam_offer") for f in store.facts)
        or not any(f.kind == "store_text" and f.model_eligible for f in store.facts)
        or not any(f.model_eligible for f in reviews.facts)
        or any(
            f.kind != "player_text"
            or f.language not in ("english", "schinese")
            or f.polarity not in ("positive", "negative")
            or not f.locator.startswith(f"/{f.language}/{f.polarity}/")
            for f in reviews.facts
        )
    ):
        raise PermissionError("Different comparison identity, scope or evidence.")
    # A single store observation and four ordered review receipts. Empty
    # strata retain their own permit and never borrow another stratum's facts.
    per_call: list[list[object]] = []
    for attempt in attempts:
        row = store if attempt.call.stage == "store" else reviews
        facts = [
            f.fact_id
            for f in row.facts
            if row is store or f"{f.language}_{f.polarity}" == attempt.call.stage
        ]
        if (
            len(facts) > STEAM_REVIEWS_MAX_PROJECTED_ITEMS and row is reviews
        ) or row.source.retrieved_at < attempt.issued:
            raise PermissionError("Out-of-turn facts or excess stratum.")
        per_call.append(
            [attempt.model_dump(mode="json"), row.source.content_sha256, facts]
        )
    return per_call


def capture(
    report: Report,
    plan: Plan,
    *,
    group: int,
    descriptor: JointDescriptor,
    run: UUID,
    manifest: UUID,
    store_grant: UUID,
    reviews_grant: UUID,
    store: JointCollected,
    reviews: JointCollected,
    generated: datetime,
    at: datetime,
    registration: Registration | None = None,
    synthetic: bool = False,
) -> Collection:
    """Rebuild only from the two independently recovered source turns."""
    app, attempts = _receipts(report, plan, group, at)
    require_utc(generated)
    scope = descriptor.scope
    # The ordinary store projector can discover a site. This scope has no
    # website step or authority to retain a website locator.
    store = replace(store, official_site_record=None)
    streams = (store, reviews)
    listing = next(e for e in report.directory.entries if e.steam == app)
    if (
        _scope(scope, STEAM, plan.closes) != str(app)
        or scope.research_object.title != listing.name
        or descriptor.steam_supplement is not None
        or scope.purchase_selection is not None
        or run == plan.run
        or not all(x.int for x in (run, manifest, store_grant, reviews_grant))
        or not report.review.reviewed <= generated <= at
        or (
            report.inherited is not None
            and (
                registration is None
                or registration.comparison is None
                or registration.comparison.receipt != report.inherited.key
                or attempts[0].permit != registration.comparison.permits[1]
                or attempts[0].observed is None
                or attempts[0].observed >= plan.opens
            )
        )
        or generated - attempts[int(report.inherited is not None)].issued
        >= timedelta(
            seconds=registration.acquisition_seconds
            if registration is not None
            else ACQUISITION_SECONDS
        )
    ):
        raise PermissionError("Different comparison identity, scope or evidence.")
    per_call = steam_receipts(store, reviews, attempts)
    used = {
        "steam_store": _observation(
            attempts[:1], "steam_store", store, store_grant, manifest, generated
        ),
        "steam_reviews": _observation(
            attempts[1:], "steam_reviews", reviews, reviews_grant, manifest, generated
        ),
    }
    data = Collection(
        version="paired-collection-v1",
        owner=plan.owner,
        study=plan.study,
        sample=plan.target.sample,
        run=run,
        generated=generated,
        descriptor=descriptor,
        outcomes=tuple(
            used[s]
            if s in used
            else receipt_outcome(s, "not_requested", requested=False, manifest=manifest)
            for s in STREAMS
        ),
        sources=tuple(PublicationSource.capture(r) for r in streams),
        eligible=tuple(f for row in streams for f in row.facts if f.model_eligible),
        evidence=digest(
            [
                "comparison-turns-v1",
                plan.key,
                report.reviewed,
                group,
                app,
                scope.sha256,
                per_call,
            ]
        ),
    )
    if (
        data.resolve(expected=data.key, deadline=plan.closes, synthetic=synthetic)
        != streams
    ):
        raise JointStop("identity_conflict")
    return data


def verify(
    data: Collection,
    report: Report,
    plan: Plan,
    *,
    group: int,
    at: datetime,
    registration: Registration | None = None,
    synthetic: bool = False,
) -> None:
    """Compare the separately approved custody item with the full ledger again."""
    store, reviews = data.resolve(
        expected=data.key, deadline=plan.closes, synthetic=synthetic
    )
    left, right = (o for o in data.outcomes if o.requested)
    if (
        left.binding_reference is None
        or left.use_grant_reference is None
        or right.use_grant_reference is None
        or data
        != capture(
            report,
            plan,
            group=group,
            descriptor=data.descriptor,
            run=data.run,
            manifest=UUID(left.binding_reference),
            store_grant=UUID(left.use_grant_reference),
            reviews_grant=UUID(right.use_grant_reference),
            store=store,
            reviews=reviews,
            generated=data.generated,
            at=at,
            registration=registration,
            synthetic=synthetic,
        )
    ):
        raise PermissionError("Source data and independent comparison read differ.")
