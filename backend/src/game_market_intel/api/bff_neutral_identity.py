"""Fresh private game preparation anchored in an exact Wikidata or Steam ID."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import AnyHttpUrl

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_joint_identity import (
    JointIdentityData,
    JointSteamCandidate,
)
from game_market_intel.api.bff_trial_bindings import (
    TrialBindingTransport,
    discover_bindings,
)
from game_market_intel.api.bff_trial_wikidata import TrialWikidataIdentityClient
from game_market_intel.api.bff_wikidata_critic import opencritic_id
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.wikidata import (
    _json_payload,
    _match_enrichment_projections,
)
from game_market_intel.identity.wikidata_transport import (
    MATCH_ENRICHMENT_RESPONSE_BYTES,
)
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    NEUTRAL_IGDB_TYPES,
    STREAMS,
    BindingExclusion,
    JointBinding,
    JointMissing,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_selection import (
    NeutralTrialSelection,
    selection_for_scope,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.selected_game_scope import (
    PARENT_RELATION_GAME_TYPES,
    private_game_type,
)
from game_market_intel.sources.source_title_aliases import retained_title_aliases
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import HttpxSteamStoreTransport
from game_market_intel.sources.wikidata_igdb_links import exact_igdb_link
from game_market_intel.storage.postgresql.research_trial import TrialPermissions

if TYPE_CHECKING:
    from game_market_intel.api.bff_trial_runtime import BffTrialResearch


def admitted(
    runtime: BffTrialResearch, permissions: TrialPermissions, stream: Stream
) -> bool:
    provider = "steam" if stream.startswith("steam_") else stream
    use = next((u for u in permissions.use_versions if u.stream == stream), None)
    return (
        stream in runtime.resources.configured_streams
        and provider in permissions.providers
        and use is not None
        and use.storage
        and use.display
        and use.export
    )


async def wiki_bindings(
    runtime: BffTrialResearch,
    owner: UUID,
    selected: NeutralTrialSelection,
    permissions: TrialPermissions,
    *,
    source_deadline: float | None = None,
) -> tuple[list[JointBinding], list[BindingExclusion], int]:
    qid = selected.canonical_source_id
    prepare_identity = (
        partial(runtime.identity, source_deadline=source_deadline)
        if runtime.source_gate.scheduled
        else runtime.identity
    )
    async with prepare_identity(owner) as (_, transport):
        async with transport.source_scope("wikidata", deadline=source_deadline):
            async with asyncio.timeout(8):
                response = await TrialWikidataIdentityClient(
                    transport, runtime.wikidata_identity
                ).get_match_entities((qid,), selected.language, timeout_seconds=8)
    payload = _json_payload(
        response,
        MATCH_ENRICHMENT_RESPONSE_BYTES,
        failure_stage="match_enrichment_response",
    )
    rows, omitted, _ = _match_enrichment_projections(payload, (qid,), selected.language)
    if (
        omitted
        or len(rows) != 1
        or rows[0].wikidata_id != qid
        or not rows[0].is_video_game
        or selected.selected_title.casefold()
        not in {title.casefold() for title in rows[0].titles}
    ):
        raise JointStop("identity_conflict")
    row = rows[0]
    bindings = [
        JointBinding(
            stream="wikidata",
            provider_id=qid,
            selected_title=selected.selected_title,
            method="canonical_wikidata",
            evidence_references=(f"wikidata:{qid}/P31:Q7889",),
            game_type="base_game",
            platform="provider_native",
            region="provider_native",
        )
    ]
    exclusions: list[BindingExclusion] = []
    requests = transport.requests
    # The exact entity ID supplies the relationship. Its English label only
    # supplies a source-local display title; it never creates a cross-source ID.
    labels = payload["entities"][qid].get("labels", {})
    label = labels.get("en") if type(labels) is dict else None
    english = label.get("value") if type(label) is dict else None
    source_title = english if english in row.titles else selected.selected_title
    critic_id = opencritic_id(payload, qid)
    if critic_id is not None and admitted(runtime, permissions, "opencritic"):
        bindings.append(
            JointBinding(
                stream="opencritic",
                provider_id=critic_id,
                selected_title=source_title,
                method="official_cross_id",
                evidence_references=(f"wikidata:{qid}/opencritic:{critic_id}",),
                game_type="base_game",
                platform="provider_native",
                region="provider_native",
            )
        )
    if len(row.steam_application_ids) == 1:
        app_id = row.steam_application_ids[0]
        for stream in ("steam_store", "steam_reviews"):
            bindings.append(
                JointBinding.model_validate(
                    {
                        "stream": stream,
                        "provider_id": app_id,
                        "selected_title": source_title,
                        "verified_title_aliases": retained_title_aliases(row.titles)
                        if stream == "steam_store"
                        else (),
                        "method": "official_cross_id",
                        "evidence_references": (f"wikidata:{qid}/steam:{app_id}",),
                        "game_type": "unknown",
                        "platform": "provider_native",
                        "region": "US",
                    }
                )
            )
    elif len(row.steam_application_ids) > 1:
        exclusions.extend(
            BindingExclusion.model_validate(
                {"stream": stream, "reason": "identity_conflict"}
            )
            for stream in ("steam_store", "steam_reviews")
        )
    identity = (
        row.igdb_game_ids[0]
        if len(row.igdb_game_ids) == 1
        else row.igdb_primary_pair[0]
        if row.igdb_primary_pair is not None
        else None
    )
    if selected.exclude_ambiguous_igdb:
        exclusions.append(BindingExclusion(stream="igdb", reason="binding_unverified"))
    elif len(row.igdb_game_ids) > 1 and identity is None:
        exclusions.append(BindingExclusion(stream="igdb", reason="identity_conflict"))
    elif identity is not None and admitted(runtime, permissions, "igdb"):
        try:
            async with prepare_identity(owner) as (resolver, igdb_transport):
                found = await resolver.resolve(
                    IgdbIdIdentityRequest(mode="igdb_id", igdb_id=int(identity))
                )
            if len(found.data.candidates) != 1:
                raise JointMissing("identity_conflict")
            candidate = found.data.candidates[0]
            reverse = {
                item.uid
                for item in candidate.external_ids
                if item.source.casefold() == "wikidata"
            }
            game_type = private_game_type(candidate)
            linked = candidate.source_game_id == int(identity) and exact_igdb_link(
                row.igdb_game_ids,
                row.igdb_primary_pair,
                identity,
                candidate.identity_provenance.entity_url or "",
            )
            if (
                not linked
                or game_type is None
                or game_type not in NEUTRAL_IGDB_TYPES
                or (
                    candidate.version_or_parent_context.parent_game is not None
                    and game_type not in PARENT_RELATION_GAME_TYPES
                )
                or candidate.version_or_parent_context.version_parent is not None
                or candidate.version_or_parent_context.version_title is not None
                or reverse
                and reverse != {qid}
            ):
                raise JointMissing("identity_conflict")
            bindings.append(
                JointBinding(
                    stream="igdb",
                    provider_id=identity,
                    selected_title=candidate.canonical_title,
                    method="official_cross_id",
                    evidence_references=(
                        (
                            f"wikidata:{qid}/igdb:{identity}",
                            candidate.identity_provenance.entity_url or "",
                        )
                        if len(row.igdb_game_ids) > 1
                        else (f"wikidata:{qid}/igdb:{identity}",)
                    ),
                    game_type=game_type,
                    platform="provider_native",
                    region="provider_native",
                )
            )
            steam_ids = {
                item.uid
                for item in candidate.external_ids
                if item.source.casefold() == "steam"
            }
            if (
                len(row.steam_application_ids) == 1
                and steam_ids
                and steam_ids != set(row.steam_application_ids)
            ):
                bindings = [
                    binding
                    for binding in bindings
                    if binding.stream not in {"steam_store", "steam_reviews"}
                ]
                exclusions.extend(
                    BindingExclusion.model_validate(
                        {"stream": stream, "reason": "identity_conflict"}
                    )
                    for stream in ("steam_store", "steam_reviews")
                )
        except (IdentityServiceError, JointMissing) as error:
            reason = (
                error.reason
                if isinstance(error, JointMissing)
                else {
                    "identity_source_queue_busy": "source_queue_busy",
                    "identity_source_wait_expired": "source_wait_expired",
                    "identity_timeout": "timeout",
                    "identity_configuration": "not_configured",
                    "identity_rate_limited": "transient_rate_limit",
                    "identity_authentication": "provider_permission",
                    "identity_response_invalid": "invalid_upstream_response",
                }.get(error.category, "upstream_unavailable")
            )
            exclusions.append(
                BindingExclusion.model_validate({"stream": "igdb", "reason": reason})
            )
        requests += igdb_transport.requests
    return bindings, exclusions, requests


async def steam_bindings(
    runtime: BffTrialResearch,
    owner: UUID,
    selected: NeutralTrialSelection,
    *,
    source_deadline: float | None = None,
) -> tuple[list[JointBinding], list[BindingExclusion], int]:
    app_id = selected.canonical_source_id
    resources = runtime.resources
    transport = TrialBindingTransport(
        runtime.admission,
        owner,
        "steam",
        isolate_provider_failures=True,
        source_gate=runtime.source_gate,
        source_deadline=source_deadline,
        transport=resources.transport_factory("steam_store")
        if resources.transport_factory
        else None,
    )
    await transport.begin()
    try:
        projection = await SteamStoreProductPageService(
            HttpxSteamStoreTransport(transport=transport), utc_clock=runtime.clock
        ).acquire(int(app_id), selected.selected_title, allow_title_case_variants=True)
        bindings = [
            JointBinding(
                stream="steam_store",
                provider_id=app_id,
                selected_title=selected.selected_title,
                method="canonical_steam",
                evidence_references=(projection.canonical_source_url,),
                game_type="base_game",
                platform="provider_native",
                region="US",
            ),
            JointBinding(
                stream="steam_reviews",
                provider_id=app_id,
                selected_title=projection.validated_title,
                method="official_cross_id",
                evidence_references=(f"steam:{app_id}/reviews:{app_id}",),
                game_type="base_game",
                platform="provider_native",
                region="US",
            ),
        ]
        return bindings, [], transport.requests
    finally:
        await transport.close_owned()


async def prepare_neutral(
    runtime: BffTrialResearch,
    owner: UUID,
    selected: NeutralTrialSelection,
    *,
    source_deadline: float | None = None,
) -> JointIdentityData:
    runtime.require_owner(owner)
    window = await await_worker(partial(runtime.admission.window, owner))
    window.require_configuration(runtime.configuration)
    window.require_active(owner, runtime.clock())
    permissions = await await_worker(partial(runtime.admission.permissions, owner))
    canonical: Stream = (
        "wikidata" if selected.canonical_source == "Wikidata" else "steam_store"
    )
    if (
        not window.private_access
        or selected.canonical_source not in permissions.canonical_sources
        or not admitted(runtime, permissions, canonical)
    ):
        raise JointStop("identity_admission")
    if canonical == "wikidata":
        bindings, exclusions, requests = await wiki_bindings(
            runtime, owner, selected, permissions, source_deadline=source_deadline
        )
        url = f"https://www.wikidata.org/wiki/{selected.canonical_source_id}"
    else:
        bindings, exclusions, requests = await steam_bindings(
            runtime, owner, selected, source_deadline=source_deadline
        )
        url = f"https://store.steampowered.com/app/{selected.canonical_source_id}/"
    revision = await await_worker(partial(runtime.admission.revision, owner))
    original = ResearchObjectInput(
        title=selected.selected_title,
        canonical_source=selected.canonical_source,
        canonical_source_id=selected.canonical_source_id,
        canonical_url=AnyHttpUrl(url),
        revision=revision,
    )
    scope = JointScope(
        research_object=ResearchObject(
            **original.model_dump(),
            research_object_id=create_research_object_id(original),
        ),
        requested_streams=STREAMS,
        bindings=tuple(b for s in STREAMS for b in bindings if b.stream == s),
        binding_exclusions=tuple(
            e for s in STREAMS for e in exclusions if e.stream == s
        ),
        use_versions=tuple(
            u.with_deadline(window.retention_until) for u in permissions.use_versions
        ),
        locale=selected.language,
        review_strata="english_schinese_positive_negative_first20_keep4_web_api_v1",
    )
    additional, discovery_requests, failed, _ = await discover_bindings(
        runtime.admission,
        owner,
        scope,
        permissions,
        runtime.resources,
        runtime.observation,
        auxiliary_conflicts=True,
        source_gate=runtime.source_gate,
        source_deadline=source_deadline,
    )
    scope = JointScope.model_validate(
        {
            **scope.model_dump(),
            "bindings": tuple(
                b
                for s in STREAMS
                for b in (*scope.bindings, *additional)
                if b.stream == s
            ),
            "binding_exclusions": tuple(
                e for s in STREAMS for e in (*exclusions, *failed) if e.stream == s
            ),
        }
    )
    await await_worker(partial(runtime.admission.prepare, owner, scope))
    selection = selection_for_scope(scope)
    manifest = await await_worker(
        partial(runtime.admission.manifest_selection, owner, selection)
    )
    steam = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    return JointIdentityData(
        selection=selection,
        requested_streams=scope.requested_streams,
        verified_at=manifest.verified_at,
        expires_at=manifest.expires_at,
        fresh_source_requests=requests + discovery_requests,
        bound_streams=tuple(b.stream for b in scope.bindings),
        binding_exclusions=scope.binding_exclusions,
        private_access=True,
        steam_candidate=JointSteamCandidate(
            title=steam.selected_title or selected.selected_title,
            binding=steam,
            source_url=f"https://store.steampowered.com/app/{steam.provider_id}/",
        )
        if steam is not None
        else None,
    )
