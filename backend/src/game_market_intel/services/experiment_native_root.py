"""Join verified Steam turns and their price quote before the first new draft.

Only the fresh lane may extend its two-stream scope after resolving the
price binding. Each source retains its content, retrieval time and grant.
Assembly never opens an archive or issues a supplier request.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID

from pydantic import TypeAdapter

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointBinding,
    JointDescriptor,
    JointScope,
    JointStop,
    SourceUseVersion,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    _fact,
    project_joint_source,
    source_identifier,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    ROOT,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

from .experiment_capabilities import Plan
from .experiment_collection import _observation
from .experiment_native import REQUIRED, STEAM, _scope
from .experiment_native_capacity import binding
from .experiment_native_reader import Material, PendingReader, Reader, SealedReader
from .experiment_projection_citation import original
from .experiment_supplement import steam_receipts
from .joint_game_evidence import receipt_outcome

_MATERIAL = TypeAdapter(Material)


def _extend(row: JointCollected, scope: JointScope) -> JointCollected:
    source = row.source
    key = source_identifier(scope, source.stream, source.content_sha256)
    record = source.model_copy(update={"source_id": key})
    return replace(
        row,
        source=record,
        facts=tuple(
            _fact(
                record,
                f.kind,
                f.section_id,
                f.locator,
                f.statement,
                f.model_eligible,
                language=f.language,
                polarity=f.polarity,
            )
            for f in row.facts
        ),
    )


@dataclass(frozen=True, repr=False)
class Grants:
    scope: JointScope
    manifest: UUID
    store: UUID
    reviews: UUID
    price: UUID
    trace: Hash

    def pin(
        self,
        reader: Reader | PendingReader | SealedReader,
        store: JointScope,
        pair: Material,
        quote: ItadSnapshot,
    ) -> Hash:
        return digest(
            [
                "native-root-grants-v1",
                reader.route.registration,
                str(reader.route.ticket),
                reader.parent,
                store.sha256,
                self.scope.sha256,
                self.trace,
                *(
                    str(k)
                    for k in (self.manifest, self.store, self.reviews, self.price)
                ),
                digest(_MATERIAL.dump_python(pair, mode="json", warnings="error")),
                digest(quote.model_dump(mode="json")),
            ]
        )


@dataclass(frozen=True, repr=False)
class TargetTerms:
    """Fixed grant identities. Only the verified price edge and trace arrive later."""

    steam: JointScope
    price_use: SourceUseVersion
    manifest: UUID
    store: UUID
    reviews: UUID
    price: UUID

    def check(self, plan: Plan) -> None:
        steam, use = self.steam, self.price_use
        keys = (self.manifest, self.store, self.reviews, self.price)
        if (
            _scope(steam, STEAM, plan.closes) != str(plan.target.steam)
            or steam.research_object.title != plan.target.title
            or steam.purchase_selection is not None
            or not all(v.model_text for v in steam.use_versions)
            or use.stream != "itad"
            or not (use.model_metrics and use.display and use.export and use.storage)
            or use.retention_until is not None
            and use.retention_until <= plan.closes
            or not all(k.int for k in keys)
            or self.price in (self.store, self.reviews)
            or self.manifest in keys[1:]
        ):
            raise PermissionError("Missing target rights or wrong price grant.")

    def bind(self, plan: Plan, quote: ItadSnapshot, trace: Trace) -> Grants:
        self.check(plan)
        edge = quote.binding
        if (
            not isinstance(edge, NativePriceBinding)
            or edge.native_identity != "steam"
            or edge.steam_app_id != plan.target.steam
            or edge.selection_revision != 1
        ):
            raise JointStop("identity_conflict")
        steam = self.steam
        price = JointBinding(
            stream="itad",
            provider_id=edge.itad_id,
            method="official_cross_id",
            selected_title=plan.target.title,
            evidence_references=(f"steam:{edge.steam_app_id}/itad:{edge.itad_id}",),
            game_type=steam.canonical_binding.game_type,
            platform=steam.price_platform,
            region=steam.country,
        )
        scope = JointScope.model_validate(
            {
                **steam.model_dump(),
                "requested_streams": REQUIRED,
                "bindings": (*steam.bindings, price),
                "use_versions": (*steam.use_versions, self.price_use),
            }
        )
        return Grants(
            scope, self.manifest, self.store, self.reviews, self.price, trace.key
        )


def _verify(
    reader: Reader | PendingReader | SealedReader,
    trace: Trace,
    grants: Grants,
    captured: datetime,
    at: datetime,
) -> Plan:
    require_utc(at)
    require_utc(captured)
    route = reader.route
    w = reader.worker
    state, app, _ = route.subject(w, ROOT[0])
    lane = route.allocation.lanes[w.ticket.lane - 1]
    plan = state.plan
    calls = tuple(c for c in lane.calls() if not c.group and c.stage != "history")
    attempts = trace.receipts
    keys = (grants.manifest, grants.store, grants.reviews, grants.price)
    if w.bridge.registration.citation is not None:
        item = original(
            w.bridge.registration,
            w.ticket,
            trace,
            state.permits,
            retained=lane.retained,
        )
        if (
            not isinstance(reader, SealedReader)
            or reader.mark.evidence != item.proof
            or not w.ticket.opens <= at < min(w.ticket.deadline, item.until)
            or trace.key != grants.trace
            or lane.reused_at != captured
            or captured != item.cutoff
            or state.completed is not None
            or state.generated is not None
            or grants.price in (grants.store, grants.reviews)
            or grants.manifest in keys[1:]
            or not all(k.int for k in keys)
        ):
            raise PermissionError("Unapproved retained projection or custody.")
        return plan
    if (
        state.completed is not None
        or state.generated is not None
        or not plan.opens <= captured <= at < plan.closes
        or (trace.owner, trace.study, trace.sample, trace.approval)
        != (plan.owner, plan.study, plan.target.sample, plan.approval)
        or not attempts
        or tuple(r.call for r in attempts) != calls
        or not all(r.received for r in attempts)
        # A grant may cover both Steam streams, but never the price provider.
        or grants.price in (grants.store, grants.reviews)
        or grants.manifest in keys[1:]
        or not all(k.int for k in keys)
        or at - attempts[0].issued
        >= timedelta(seconds=w.bridge.registration.acquisition_seconds)
    ):
        raise PermissionError("Invalid fresh target timing, grants or permits.")
    trace.compare(
        calls,
        expected=grants.trace,
        start=plan.opens,
        end=captured,
        seen={p for s in route.inventory for p in s.permits},
        bindings=tuple(binding(route.allocation, lane, app, c, None) for c in calls),
    )
    for previous, current in zip(attempts, attempts[1:], strict=False):
        if previous.observed is None or previous.observed > current.issued:
            raise PermissionError("Out-of-order target permits.")
    return plan


def _assemble(
    reader: Reader | PendingReader | SealedReader,
    trace: Trace,
    steam: JointScope,
    pair: Material,
    quote: ItadSnapshot,
    grants: Grants,
) -> Collection:
    now = reader.acquired_by
    pin = grants.pin(reader, steam, pair, quote)
    reader.check(ROOT[0], pin)
    plan = _verify(reader, trace, grants, pair.captured, now())
    synthetic = reader.synthetic
    scope = grants.scope
    target = plan.target
    reduced = scope.model_copy(
        update=dict(
            bindings=scope.bindings[:-1],
            requested_streams=STEAM,
            use_versions=scope.use_versions[:-1],
        )
    )
    if (
        _scope(steam, STEAM, plan.closes) != str(target.steam)
        or _scope(scope, REQUIRED, plan.closes) != str(target.steam)
        or scope.research_object.title != target.title
        or scope.purchase_selection is not None
        or JointScope.model_validate_json(scope.model_dump_json()) != scope
        or reduced != steam
        or not isinstance(quote.binding, NativePriceBinding)
        or quote.binding.steam_app_id != target.steam
        or quote.binding.native_identity != "steam"
        or quote.binding.itad_id != scope.bindings[-1].provider_id
        or quote.binding.selection_revision != 1
        or reader.route.mapping is not None
        and quote.binding != reader.route.mapping
    ):
        raise JointStop("identity_conflict")
    for row in (pair.store, pair.reviews):
        PublicationSource.capture(row).require_binding(steam, plan.closes, synthetic)
        if _extend(_extend(row, scope), steam) != row:
            raise JointStop("identity_conflict")
    store, reviews = _extend(pair.store, scope), _extend(pair.reviews, scope)
    attempts = trace.receipts
    if (
        attempts[-1].call.stage != "prices"
        or not attempts[-1].issued <= quote.retrieved_at <= pair.captured
    ):
        raise JointStop("identity_conflict")
    if not scope.use_versions[-1].model_metrics or not all(
        u.model_text for u in steam.use_versions
    ):
        raise JointStop("use_policy")
    details = steam_receipts(store, reviews, attempts[:WIDTH])
    # Only the approved metrics may enter the shared model input.
    price = project_joint_source(
        scope, "itad", quote, scope.use_versions[-1], synthetic=synthetic
    )
    if not any(f.model_eligible for f in price.facts):
        raise JointStop("use_policy")
    captured = pair.captured
    manifest = grants.manifest
    rows = (store, reviews, price)
    continuation = reader.worker.bridge.registration.continuation
    used = {
        "steam_store": _observation(
            attempts[:1], "steam_store", store, grants.store, manifest, captured
        ),
        "steam_reviews": _observation(
            attempts[1:WIDTH],
            "steam_reviews",
            reviews,
            grants.reviews,
            manifest,
            captured,
        ),
        "itad": _observation(
            attempts[WIDTH:],
            "itad",
            price,
            grants.price,
            manifest,
            captured,
            mapping=reader.route.mapping,
            lookup_retry=(
                reader.worker.ticket.lane == 2
                and continuation is not None
                and continuation.lookup_retry is not None
            ),
        ),
    }
    data = Collection(
        version="paired-collection-v1",
        owner=plan.owner,
        study=plan.study,
        sample=target.sample,
        run=plan.run,
        generated=captured,
        descriptor=JointDescriptor(scope=scope),
        outcomes=tuple(
            used[s]
            if s in used
            else receipt_outcome(s, "not_requested", requested=False, manifest=manifest)
            for s in STREAMS
        ),
        sources=tuple(PublicationSource.capture(row) for row in rows),
        eligible=tuple(f for row in rows for f in row.facts if f.model_eligible),
        evidence=digest(["native-root-v1", plan.key, pin, details]),
    )
    if (
        data.resolve(expected=data.key, deadline=plan.closes, synthetic=synthetic)
        != rows
    ):
        raise JointStop("identity_conflict")
    reader.check(ROOT[0], pin)
    _verify(reader, trace, grants, captured, now())
    return data


async def collect(
    reader: Reader,
    steam: JointScope,
    review: Callable[[JointScope, Material, ItadSnapshot, Trace], Grants],
) -> Collection:
    """A custodian independently pins final rights, ledger and price identity."""
    pair, quote = await reader.root(steam)
    run = reader.run
    trace = await run.executor.run(run.worker.trace)
    grants = await run.executor.run(lambda: review(steam, pair, quote, trace))
    return await run.executor.run(
        lambda: _assemble(reader, trace, steam, pair, quote, grants)
    )
