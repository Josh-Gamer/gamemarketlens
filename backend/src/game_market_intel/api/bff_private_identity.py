"""Fresh exact-QID verification for an explicitly selected combined identity."""

from __future__ import annotations

import asyncio

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_wikidata import TrialWikidataIdentityClient
from game_market_intel.api.bff_wikidata_critic import opencritic_id
from game_market_intel.identity.wikidata import (
    WikidataIdentityServiceError,
    _json_payload,
    _match_enrichment_projections,
)
from game_market_intel.identity.wikidata_transport import (
    MATCH_ENRICHMENT_RESPONSE_BYTES,
    WikidataIdentityClient,
    WikidataTransportResponseInvalidError,
    WikidataTransportTimeoutError,
    WikidataTransportUpstreamError,
)
from game_market_intel.research_reports.edition_bindings import label_base
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointMissing,
    JointScope,
    JointStop,
    OutcomeReason,
    Stream,
)
from game_market_intel.sources.source_title_aliases import retained_title_aliases
from game_market_intel.sources.wikidata_igdb_links import exact_igdb_link


async def selected_wikidata_binding(
    transport: TrialIdentityTransport,
    client: WikidataIdentityClient,
    scope: JointScope,
    qid: str | None,
    *,
    auxiliary_conflicts: bool = False,
    discover_critic: bool = False,
    source_deadline: float | None = None,
) -> tuple[JointBinding, ...]:
    try:
        return await _selected_wikidata_binding(
            transport,
            client,
            scope,
            qid,
            auxiliary_conflicts=auxiliary_conflicts,
            discover_critic=discover_critic,
            source_deadline=source_deadline,
        )
    except (
        WikidataIdentityServiceError,
        WikidataTransportTimeoutError,
        WikidataTransportUpstreamError,
        WikidataTransportResponseInvalidError,
        TimeoutError,
    ) as error:
        if not auxiliary_conflicts:
            raise
        reason: OutcomeReason | None = transport.provider_failures.get("wikidata")
        if reason is None:
            if isinstance(error, (TimeoutError, WikidataTransportTimeoutError)):
                reason = "timeout"
            elif isinstance(error, WikidataTransportResponseInvalidError):
                reason = "invalid_upstream_response"
            elif isinstance(error, WikidataIdentityServiceError):
                categories: dict[str, OutcomeReason] = {
                    "identity_source_queue_busy": "source_queue_busy",
                    "identity_source_wait_expired": "source_wait_expired",
                    "identity_timeout": "timeout",
                    "identity_rate_limited": "transient_rate_limit",
                    "identity_response_invalid": "invalid_upstream_response",
                }
                reason = categories.get(error.category, "upstream_unavailable")
            else:
                reason = "upstream_unavailable"
        raise JointMissing(reason) from error


async def _selected_wikidata_binding(
    transport: TrialIdentityTransport,
    client: WikidataIdentityClient,
    scope: JointScope,
    qid: str | None,
    *,
    auxiliary_conflicts: bool = False,
    discover_critic: bool = False,
    source_deadline: float | None = None,
) -> tuple[JointBinding, ...]:
    if qid is None:
        return ()
    existing = next((b for b in scope.bindings if b.stream == "wikidata"), None)
    if existing is not None:
        if existing.provider_id != qid:
            raise JointStop("identity_conflict")
        if not discover_critic and (
            not auxiliary_conflicts
            or any(b.stream == "steam_store" for b in scope.bindings)
        ):
            return ()
    # Client-supplied QIDs are hints only. Never promote a name match into a binding.
    async with transport.source_scope("wikidata", deadline=source_deadline):
        async with asyncio.timeout(8):
            response = await TrialWikidataIdentityClient(
                transport, client
            ).get_match_entities((qid,), scope.locale, timeout_seconds=8)
    payload = _json_payload(
        response,
        MATCH_ENRICHMENT_RESPONSE_BYTES,
        failure_stage="match_enrichment_response",
    )
    rows, omitted, _ = _match_enrichment_projections(payload, (qid,), scope.locale)
    if omitted or len(rows) != 1 or rows[0].wikidata_id != qid:
        if auxiliary_conflicts:
            raise JointMissing("binding_unverified")
        raise JointStop("identity_conflict")
    row = rows[0]
    base = scope.base_for("wikidata")
    if (
        base is None
        and existing is None
        and scope.edition_base is not None
        and exact_igdb_link(
            row.igdb_game_ids,
            row.igdb_primary_pair,
            str(scope.edition_base.igdb_id),
            scope.edition_base.canonical_url,
        )
    ):
        base = scope.edition_base
    igdb = str(base.igdb_id) if base else scope.research_object.canonical_source_id
    exact_igdb = exact_igdb_link(
        row.igdb_game_ids,
        row.igdb_primary_pair,
        igdb,
        base.canonical_url if base else str(scope.research_object.canonical_url),
    )
    steam = (
        None
        if scope.steam_edition is not None
        or igdb != scope.subject_igdb_id("steam_store")
        else next(
            (b.provider_id for b in scope.bindings if b.stream == "steam_store"), None
        )
    )
    canonical = next(b for b in scope.bindings if b.stream == "igdb")
    selected_addon = canonical.game_type in {
        "dlc",
        "expansion",
        "standalone_expansion",
        "episode",
    }
    supported_entity = row.is_video_game or (
        selected_addon and bool({"Q209163", "Q1066707"} & set(row.instance_of_ids))
    )
    if (
        not supported_entity
        or row.igdb_game_ids
        and not exact_igdb
        or row.steam_application_ids
        and steam is not None
        and row.steam_application_ids != (steam,)
    ):
        if auxiliary_conflicts:
            raise JointMissing("identity_conflict")
        raise JointStop("identity_conflict")
    if not (exact_igdb or steam is not None and row.steam_application_ids == (steam,)):
        if auxiliary_conflicts:
            raise JointMissing("binding_unverified")
        raise JointStop("identity_conflict")
    wiki_binding = JointBinding(
        stream="wikidata",
        provider_id=qid,
        method="official_cross_id",
        evidence_references=(
            (f"wikidata:{qid}/igdb:{igdb}",)
            if exact_igdb
            else (f"wikidata:{qid}/steam:{steam}", f"igdb:{igdb}/steam:{steam}")
        ),
        game_type="unknown",
        platform="provider_native",
        region="provider_native",
    )
    if base is not None:
        wiki_binding = label_base(wiki_binding, base)
    result: tuple[JointBinding, ...] = () if existing is not None else (wiki_binding,)
    if (
        auxiliary_conflicts
        and steam is None
        and scope.steam_edition is None
        and exact_igdb
        and len(row.steam_application_ids) == 1
        and not any(
            e.stream in {"steam_store", "steam_reviews"}
            and e.reason == "identity_conflict"
            for e in scope.binding_exclusions
        )
        and not any(b.stream == "steam_store" for b in scope.bindings)
    ):
        app_id = row.steam_application_ids[0]
        steam_streams: tuple[Stream, ...] = ("steam_store", "steam_reviews")
        result += tuple(
            JointBinding(
                stream=stream,
                provider_id=app_id,
                selected_title=base.title if base else scope.research_object.title,
                verified_title_aliases=(
                    retained_title_aliases(row.titles)
                    if stream == "steam_store"
                    else ()
                ),
                method="official_cross_id",
                evidence_references=(
                    f"wikidata:{qid}/igdb:{igdb}",
                    f"wikidata:{qid}/steam:{app_id}",
                ),
                game_type="unknown",
                platform="provider_native",
                region="US",
            )
            for stream in steam_streams
        )
    # The exact cross-IDs establish identity; a validated English label supplies
    # only the source-local title. It cannot create or override a relationship.
    labels = payload["entities"][qid].get("labels", {})
    label = labels.get("en") if type(labels) is dict else None
    english = label.get("value") if type(label) is dict else None
    source_title = (
        english
        if type(english) is str and english in row.titles and len(english) <= 180
        else scope.research_object.title
    )
    critic_id = opencritic_id(payload, qid) if discover_critic else None
    if critic_id is not None and exact_igdb:
        result += (
            JointBinding(
                stream="opencritic",
                provider_id=critic_id,
                selected_title=source_title,
                method="official_cross_id",
                evidence_references=(
                    f"wikidata:{qid}/igdb:{igdb}",
                    f"wikidata:{qid}/opencritic:{critic_id}",
                ),
                game_type="unknown",
                platform="provider_native",
                region="provider_native",
            ),
        )
    return tuple(
        label_base(binding, base)
        if base is not None
        and binding.stream in {"opencritic", "steam_store", "steam_reviews"}
        else binding
        for binding in result
    )
