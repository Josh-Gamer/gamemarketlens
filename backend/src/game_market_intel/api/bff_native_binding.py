"""Accounted native-record inspection and explicit owned relationship confirmation."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_joint_identity import (
    JointIdentityData,
    JointSteamCandidate,
)
from game_market_intel.api.bff_native_binding_models import (
    NativeBindingRequest,
    NativeBindingReview,
)
from game_market_intel.api.bff_neutral_identity import admitted
from game_market_intel.api.bff_trial_bindings import TrialBindingTransport
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointBinding,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.sources.opencritic_critic import OpenCriticCriticSource

if TYPE_CHECKING:
    from game_market_intel.api.bff_trial_runtime import BffTrialResearch


async def review_native_binding(
    runtime: BffTrialResearch, owner: UUID, request: NativeBindingRequest
) -> NativeBindingReview | JointIdentityData:
    runtime.require_owner(owner)
    window = await await_worker(partial(runtime.admission.window, owner))
    window.require_configuration(runtime.configuration)
    permissions = await await_worker(partial(runtime.admission.permissions, owner))
    if not window.private_access or not admitted(
        runtime, permissions, request.provider
    ):
        raise JointStop("source_permission")
    manifest = await await_worker(
        partial(runtime.admission.manifest_selection, owner, request.selection)
    )
    scope = manifest.scope
    if request.provider not in scope.requested_streams:
        raise JointStop("source_permission")
    if scope.steam_edition is not None or scope.canonical_binding.game_type not in {
        "base_game",
        "unknown",
    }:
        raise JointStop("identity_admission")
    resources = runtime.resources
    transport = TrialBindingTransport(
        runtime.admission,
        owner,
        request.provider,
        isolate_provider_failures=True,
        transport=resources.transport_factory(request.provider)
        if resources.transport_factory
        else None,
    )
    await transport.begin()
    try:
        if request.provider == "itad" and resources.itad_key is not None:
            record = await ItadPriceSource(
                resources.itad_key(), transport=transport
            ).inspect_record(request.provider_id)
        elif request.provider == "opencritic" and resources.critic_key is not None:
            record = await OpenCriticCriticSource(
                resources.critic_key(), transport=transport
            ).inspect_record(int(request.provider_id))
        else:
            raise JointStop("source_permission")
        if transport.failure is not None:
            raise transport.failure
    finally:
        await transport.close_owned()
    steam = next(
        (b for b in scope.bindings if b.stream in {"steam_store", "steam_reviews"}),
        None,
    )
    existing = next((b for b in scope.bindings if b.stream == request.provider), None)
    conflict: Literal["steam_identity_conflict", "existing_binding_conflict"] | None = (
        "steam_identity_conflict"
        if steam is not None
        and record.steam_app_id is not None
        and str(record.steam_app_id) != steam.provider_id
        else "existing_binding_conflict"
        if existing is not None and existing.provider_id != record.provider_id
        else None
    )
    review = NativeBindingReview(
        selection=request.selection, record=record, conflict=conflict
    )
    if request.stage == "inspect":
        return review
    if review.conflict is not None or request.record != record:
        raise JointStop("identity_conflict")
    # Recheck owner/session and the old selection after the remote operation.
    # The submitted record is compared to fresh source bytes, never trusted.
    await await_worker(
        partial(runtime.admission.manifest_selection, owner, request.selection)
    )
    revision = await await_worker(partial(runtime.admission.revision, owner))
    selected = scope.research_object
    original = ResearchObjectInput(
        title=selected.title,
        canonical_source=selected.canonical_source,
        canonical_source_id=selected.canonical_source_id,
        canonical_url=selected.canonical_url,
        revision=revision,
    )
    official = steam is not None and record.steam_app_id == int(steam.provider_id)
    edge = (
        f"steam:{steam.provider_id}/{request.provider}:{record.provider_id}"
        if official and steam is not None
        else f"confirmed:{selected.canonical_source.lower()}:"
        f"{selected.canonical_source_id}/{request.provider}:{record.provider_id}"
    )
    binding = JointBinding(
        stream=request.provider,
        provider_id=record.provider_id,
        selected_title=record.title,
        method="official_cross_id" if official else "author_confirmed_candidate",
        evidence_references=(edge,),
        game_type="base_game",
        platform="provider_native",
        region="US" if request.provider == "itad" else "provider_native",
    )
    revised = JointScope.model_validate(
        {
            **scope.model_dump(),
            "research_object": ResearchObject(
                **original.model_dump(),
                research_object_id=create_research_object_id(original),
            ),
            "bindings": tuple(
                b
                for s in STREAMS
                for b in (
                    *[b for b in scope.bindings if b.stream != request.provider],
                    binding,
                )
                if b.stream == s
            ),
            "binding_exclusions": tuple(
                e for e in scope.binding_exclusions if e.stream != request.provider
            ),
        }
    )
    await await_worker(partial(runtime.admission.prepare, owner, revised))
    selection = selection_for_scope(revised)
    fresh = await await_worker(
        partial(runtime.admission.manifest_selection, owner, selection)
    )
    store = next((b for b in revised.bindings if b.stream == "steam_store"), None)
    return JointIdentityData(
        selection=selection,
        requested_streams=revised.requested_streams,
        verified_at=fresh.verified_at,
        expires_at=fresh.expires_at,
        fresh_source_requests=transport.requests,
        bound_streams=tuple(b.stream for b in revised.bindings),
        binding_exclusions=revised.binding_exclusions,
        private_access=True,
        steam_candidate=JointSteamCandidate(
            title=store.selected_title or selected.title,
            binding=store,
            source_url=f"https://store.steampowered.com/app/{store.provider_id}/",
        )
        if store is not None
        else None,
    )
