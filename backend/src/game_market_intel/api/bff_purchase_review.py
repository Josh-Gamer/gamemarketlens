"""Accounted Steam purchase review without changing any game source binding."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_joint_identity import (
    JointIdentityData,
    JointSteamCandidate,
)
from game_market_intel.api.bff_neutral_identity import admitted
from game_market_intel.api.bff_purchase_models import (
    PurchaseReview,
    PurchaseReviewRequest,
)
from game_market_intel.api.bff_trial_bindings import TrialBindingTransport
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import HttpxSteamStoreTransport

if TYPE_CHECKING:
    from game_market_intel.api.bff_trial_runtime import BffTrialResearch


async def review_purchase(
    runtime: BffTrialResearch,
    owner: UUID,
    request: PurchaseReviewRequest,
    *,
    source_deadline: float | None = None,
) -> PurchaseReview | JointIdentityData:
    runtime.require_owner(owner)
    window = await await_worker(partial(runtime.admission.window, owner))
    window.require_configuration(runtime.configuration)
    permissions = await await_worker(partial(runtime.admission.permissions, owner))
    if not window.private_access or not admitted(runtime, permissions, "steam_store"):
        raise JointStop("source_permission")
    manifest = await await_worker(
        partial(runtime.admission.manifest_selection, owner, request.selection)
    )
    scope = manifest.scope
    store = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    if store is None or "steam_store" not in scope.requested_streams:
        raise JointStop("identity_admission")
    # The supplied product never selects a network destination. Read only the
    # already verified game app, under the existing one-page request boundary.
    transport = TrialBindingTransport(
        runtime.admission,
        owner,
        "steam",
        isolate_provider_failures=True,
        source_gate=runtime.source_gate,
        source_deadline=source_deadline,
        transport=runtime.resources.transport_factory("steam_store")
        if runtime.resources.transport_factory
        else None,
    )
    await transport.begin()
    try:
        page = await SteamStoreProductPageService(
            HttpxSteamStoreTransport(transport=transport),
            utc_clock=runtime.clock,
            include_purchase_options=True,
        ).acquire(
            int(store.provider_id),
            scope.steam_edition.title
            if scope.steam_edition
            else store.selected_title or scope.research_object.title,
            allow_title_case_variants=True,
            verified_title_aliases=()
            if scope.steam_edition
            else store.verified_title_aliases,
        )
        if transport.failure is not None:
            raise transport.failure
    finally:
        await transport.close_owned()
    catalog = page.purchase_options
    if catalog is None:
        raise JointStop("internal_contract")
    # Recheck owner admission after I/O; another tab may retain its own manifest.
    await await_worker(
        partial(runtime.admission.manifest_selection, owner, request.selection)
    )
    chosen = None
    if request.product is not None:
        try:
            chosen = SteamPurchaseSelection.from_catalog(catalog, request.product)
        except ValueError:
            chosen = None
    if request.stage == "inspect":
        return PurchaseReview(
            selection=request.selection,
            catalog=catalog,
            requested_product=request.product,
            reviewed=chosen,
        )
    if (
        chosen is None
        or request.reviewed is None
        or not request.reviewed.matches_catalog(catalog)
    ):
        raise JointStop("identity_conflict")
    revision = await await_worker(partial(runtime.admission.revision, owner))
    original = ResearchObjectInput.model_validate(
        scope.research_object.model_dump(exclude={"research_object_id"})
        | {"revision": revision}
    )
    revised = JointScope.model_validate(
        scope.model_dump()
        | {
            "research_object": ResearchObject(
                **original.model_dump(),
                research_object_id=create_research_object_id(original),
            ),
            "purchase_selection": chosen,
        }
    )
    await await_worker(
        partial(runtime.admission.manifest_selection, owner, request.selection)
    )
    await await_worker(partial(runtime.admission.prepare, owner, revised))
    selection = selection_for_scope(revised)
    fresh = await await_worker(
        partial(runtime.admission.manifest_selection, owner, selection)
    )
    return JointIdentityData(
        selection=selection,
        requested_streams=revised.requested_streams,
        verified_at=fresh.verified_at,
        expires_at=fresh.expires_at,
        fresh_source_requests=transport.requests,
        bound_streams=tuple(b.stream for b in revised.bindings),
        binding_exclusions=revised.binding_exclusions,
        private_access=True,
        steam_edition=revised.steam_edition,
        edition_base=revised.edition_base,
        purchase_selection=chosen,
        steam_candidate=JointSteamCandidate(
            title=store.selected_title or scope.research_object.title,
            binding=store,
            source_url=f"https://store.steampowered.com/app/{store.provider_id}/",
        ),
    )
