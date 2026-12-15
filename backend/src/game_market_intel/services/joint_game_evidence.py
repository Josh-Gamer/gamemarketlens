"""Six real collectors, partial continuation, one joint report and zero fallback."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol, cast
from uuid import UUID, uuid5

import httpx
from pydantic import SecretStr

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.critic_cross_id import (
    steam_critic_cross_id,
    wikidata_critic_cross_id,
)
from game_market_intel.research_reports.joint_access import JointSteamAccessRequired
from game_market_intel.research_reports.joint_configuration import (
    JointOneRootAuthorization,
)
from game_market_intel.research_reports.joint_contract import (
    ACQUISITION_SECONDS,
    EXECUTION_SECONDS,
    STREAM_SECONDS,
    STREAMS,
    JointDescriptor,
    JointIdentityManifest,
    JointMissing,
    JointScope,
    JointStop,
    OutcomeReason,
    SourceOutcome,
    StopReason,
    Stream,
)
from game_market_intel.research_reports.joint_native_identity import (
    has_provider_confirmation,
    native_edge,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    project_joint_source,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.joint_synthesis import (
    synthesize_joint,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.root_provider import RootCostClient
from game_market_intel.research_reports.root_wait_budget import RootExecutionWindow
from game_market_intel.research_reports.steam_catalog_binding import (
    inherited_price_aliases,
)
from game_market_intel.research_reports.steam_cross_id import wikidata_steam_cross_id
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import (
    SourceAcquisitionGate,
    SourceAcquisitionLease,
)
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.sources.igdb_critic_identity import CriticBoundIgdbProfile
from game_market_intel.sources.igdb_edition_profile import EditionBoundIgdbProfile
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter
from game_market_intel.sources.joint_transport import (
    CollectorTransport,
    JointSourceTransport,
    JointTransportReceipt,
)
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSnapshot,
    OpenCriticSourceError,
)
from game_market_intel.sources.steam_store_html import SteamStoreProductPageProjectionV1
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import HttpxSteamStoreTransport
from game_market_intel.sources.steam_user_reviews import (
    HttpxSteamUserReviewsTransport,
    SteamUserReviewsCollection,
    SteamUserReviewsService,
)
from game_market_intel.sources.wikidata_game_profile import (
    HttpxWikidataGameProfileClient,
    ProjectedWikidataGameProfile,
    WikidataGameProfileSourceError,
    WikidataGameProfileSourceService,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)

type Projection = (
    ProjectedIgdbGameProfile
    | ProjectedWikidataGameProfile
    | SteamStoreProductPageProjectionV1
    | SteamUserReviewsCollection
    | OpenCriticSnapshot
    | ItadSnapshot
)


class ReviewedJointSource(Protocol):
    def available(self) -> bool: ...

    async def collect(
        self,
        run: JointRun,
        grant: UUID,
        scope: JointScope,
        transport: JointSourceTransport,
        execution: JointExecution,
        auxiliary: bool,
    ) -> ProjectedIgdbGameProfile: ...


@dataclass(frozen=True, repr=False)
class JointCollectorResources:
    configured_streams: tuple[Stream, ...]
    igdb_credentials: Callable[[], IdentityCredentials] | None = None
    critic_key: Callable[[], SecretStr] | None = None
    itad_key: Callable[[], SecretStr] | None = None
    synthetic: bool = False
    transport_factory: Callable[[Stream], httpx.AsyncBaseTransport] | None = None
    reviewed_igdb: ReviewedJointSource | None = None

    async def collect(
        self,
        scope: JointScope,
        stream: Stream,
        transport: CollectorTransport,
        *,
        one_root: JointOneRootAuthorization | None = None,
        auxiliary_conflicts: bool = False,
    ) -> Projection:
        """Create credentials/clients only after this stream passed admission."""
        if one_root is not None:
            one_root.require_scope(scope)
        bindings = {binding.stream: binding for binding in scope.bindings}
        selected = scope.research_object
        igdb = bindings.get("igdb")
        identity = bindings[stream].provider_id
        steam = bindings.get("steam_store") or bindings.get("steam_reviews")
        if stream == "igdb" and self.igdb_credentials is not None:
            return await IgdbGameProfileSourceService(
                HttpxIgdbIdentityTransport(transport=transport),
                self.igdb_credentials(),
                adapter=JointIgdbIdentityAdapter(
                    scope,
                    auxiliary_conflicts=auxiliary_conflicts,
                    include_official_sites=transport.official_site_metadata,
                    include_http_candidates=transport.include_http_candidates,
                ),
            ).acquire(int(identity))
        if stream == "wikidata":
            return await WikidataGameProfileSourceService(
                HttpxWikidataGameProfileClient(transport=transport),
                include_statement_contexts=True,
            ).acquire(identity, scope.locale)
        if stream == "steam_store":
            return await SteamStoreProductPageService(
                HttpxSteamStoreTransport(transport=transport),
                include_official_site=transport.official_site_metadata,
                include_http_candidates=transport.include_http_candidates,
                include_purchase_options=(
                    scope.edition_base is not None
                    or scope.purchase_selection is not None
                ),
            ).acquire(
                int(identity),
                scope.steam_edition.title
                if scope.steam_edition
                else bindings[stream].selected_title or selected.title,
                allow_title_case_variants=True,
                verified_title_aliases=()
                if scope.steam_edition
                else bindings[stream].verified_title_aliases,
            )
        if stream == "steam_reviews":
            return await SteamUserReviewsService(
                HttpxSteamUserReviewsTransport(
                    transport=transport,
                    protocol=(
                        "web_api_v1"
                        if scope.review_strata
                        == "english_schinese_positive_negative_first20_keep4_web_api_v1"
                        else "store_v1"
                    ),
                ),
            ).collect(int(identity))
        legacy = selected.canonical_source == "IGDB" and (
            stream != "itad"
            or steam is not None
            and bindings[stream].method != "author_confirmed_candidate"
        )
        if (stream == "opencritic" or stream == "itad") and not legacy:
            native_edge(scope, stream)
        if stream == "opencritic" and self.critic_key is not None:
            method = bindings[stream].method
            base_subject = scope.base_for(stream)
            wiki_critic = wikidata_critic_cross_id(
                scope.bindings,
                scope.subject_igdb_id("opencritic"),
                base=scope.base_for("opencritic"),
            )
            return await OpenCriticCriticSource(
                self.critic_key(),
                transport=transport,
            ).acquire(
                igdb_id=int(scope.subject_igdb_id(stream) or "")
                if legacy and igdb is not None
                else None,
                steam_app_id=(
                    int(steam.provider_id)
                    if steam is not None
                    and scope.steam_edition is None
                    and scope.subject_igdb_id(stream)
                    == scope.subject_igdb_id(steam.stream)
                    else None
                ),
                title=bindings[stream].selected_title or selected.title,
                alternate_title=selected.title
                if wiki_critic and base_subject is None
                else None,
                revision=selected.revision,
                expected_id=int(identity),
                selection_method=(
                    "wikidata_cross_id"
                    if wiki_critic
                    else "resolve_from_detail"
                    if one_root is not None
                    else "author_confirmed_candidate"
                    if method == "author_confirmed_candidate"
                    else "official_steam_cross_id"
                ),
                allow_missing_game_type=one_root is not None,
                verified_steam_base=one_root is None
                and not wiki_critic
                and steam_critic_cross_id(scope),
                selected_game_type=base_subject.game_type
                if base_subject is not None
                else igdb.game_type
                if legacy and igdb is not None
                else "base_game",
                native_wikidata_id=bindings["wikidata"].provider_id
                if wiki_critic and not legacy
                else None,
                expected_selection_method=(
                    None
                    if one_root is None
                    else "author_confirmed_candidate"
                    if method == "author_confirmed_candidate"
                    else "official_steam_cross_id"
                ),
            )
        if stream == "itad" and self.itad_key is not None:
            snapshot = await ItadPriceSource(
                self.itad_key(),
                transport=transport,
            ).acquire(
                igdb_id=int(
                    scope.steam_edition.igdb_id
                    if scope.steam_edition is not None
                    else scope.subject_igdb_id(stream) or ""
                )
                if legacy and igdb is not None
                else None,
                steam_app_id=int(steam.provider_id) if steam is not None else None,
                title=scope.steam_edition.title
                if scope.steam_edition is not None
                else bindings[stream].selected_title or selected.title,
                revision=selected.revision,
                expected_itad_id=identity,
                verified_title_aliases=inherited_price_aliases(scope),
                allow_addon=igdb is not None
                and igdb.game_type
                in {"dlc", "expansion", "standalone_expansion", "episode"},
            )
            # The supplier can return a valid quote outside the report's currency.
            if any(offer.price.currency != scope.currency for offer in snapshot.offers):
                raise ItadSourceError("itad_response_invalid")
            return snapshot
        raise JointStop("internal_contract")


def ordinary_source_failure(
    error: Exception, *, auxiliary: bool = False, provider_failures: bool = False
) -> OutcomeReason:
    if isinstance(error, JointMissing):
        return error.reason
    if isinstance(error, SourceWaitRejected):
        reason = error.outcome_reason
        if reason is not None:
            return reason
        raise JointStop("internal_contract") from error
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(error, httpx.TransportError) and provider_failures:
        return "upstream_unavailable"
    if (
        isinstance(error, JointStop)
        and provider_failures
        and error.reason == "source_permission"
    ):
        return "provider_permission"
    if not isinstance(
        error,
        (
            IgdbGameProfileSourceError,
            WikidataGameProfileSourceError,
            SteamStoreProductPageError,
            OpenCriticSourceError,
            ItadSourceError,
        ),
    ):
        raise JointStop("internal_contract") from None
    category = error.category
    ordinary: dict[str, OutcomeReason] = {
        "source_timeout": "timeout",
        "opencritic_timeout": "timeout",
        "itad_timeout": "timeout",
        "source_upstream": "upstream_unavailable",
        "opencritic_upstream": "upstream_unavailable",
        "itad_upstream": "upstream_unavailable",
        "source_response_invalid": "invalid_upstream_response",
        "opencritic_response_invalid": "invalid_upstream_response",
        "itad_response_invalid": "invalid_upstream_response",
        "source_unavailable": "no_data",
        "opencritic_unavailable": "no_data",
        "itad_unavailable": "no_data",
        "source_age_gate_required": "age_gate",
        "source_rate_limited": "transient_rate_limit",
        "opencritic_rate_limited": "transient_rate_limit",
        "itad_rate_limited": "transient_rate_limit",
        "source_response_too_large": "invalid_upstream_response",
        "source_content_type": "invalid_upstream_response",
        "source_content_encoding": "invalid_upstream_response",
        "source_utf8_invalid": "invalid_upstream_response",
        "source_structure_changed": "invalid_upstream_response",
        "source_http_status": "upstream_unavailable",
        "source_redirect_rejected": "invalid_upstream_response",
    }
    if (
        auxiliary
        and isinstance(error, OpenCriticSourceError)
        and error.diagnostic in {"id", "steamId", "type"}
        and error.value_kind == "null"
    ):
        return "binding_unverified"
    if auxiliary and isinstance(error, ItadSourceError) and error.binding_unverified:
        return "binding_unverified"
    if category in ordinary:
        return ordinary[category]
    if category in (
        "source_identity_mismatch",
        "opencritic_identity_mismatch",
        "itad_identity_mismatch",
    ):
        if auxiliary:
            return "identity_conflict"
        raise JointStop("identity_conflict")
    if category in (
        "identity_authentication",
        "opencritic_permission",
        "itad_permission",
    ):
        if provider_failures:
            return "provider_permission"
        raise JointStop("source_permission")
    raise JointStop("internal_contract")


@dataclass(frozen=True)
class JointInsufficientResult:
    descriptor: JointDescriptor
    outcomes: tuple[SourceOutcome, ...]
    status: Literal["insufficient_evidence"] = "insufficient_evidence"
    provider_call_count: Literal[0] = 0


def _outcome(
    stream: Stream,
    reason: OutcomeReason,
    *,
    requested: bool,
    collected: JointCollected | None = None,
    transport: JointSourceTransport | None = None,
    started: datetime | None = None,
    ended: datetime | None = None,
    grant: UUID | None = None,
    manifest: UUID,
) -> SourceOutcome:
    return receipt_outcome(
        stream,
        reason,
        requested=requested,
        collected=collected,
        receipt=transport.receipt if transport is not None else None,
        started=started,
        ended=ended,
        grant=grant,
        manifest=manifest,
    )


def receipt_outcome(
    stream: Stream,
    reason: OutcomeReason,
    *,
    requested: bool,
    collected: JointCollected | None = None,
    receipt: JointTransportReceipt | None = None,
    started: datetime | None = None,
    ended: datetime | None = None,
    grant: UUID | None = None,
    manifest: UUID,
) -> SourceOutcome:
    """Normalize just-collected and independently accounted observations."""
    excluded = receipt is None or reason in {
        "identity_conflict",
        "binding_unverified",
    }
    return SourceOutcome(
        stream=stream,
        requested=requested,
        disposition="acquired" if collected else "excluded" if excluded else "missing",
        coverage=(
            ("partial" if collected.partial else "complete") if collected else None
        ),
        reason=reason,
        attempt_at=started,
        started_at=started,
        ended_at=ended,
        supplier_observed_at=None,
        supplier_updated_at=None,
        attempt_count=receipt.attempts if receipt else 0,
        authorized_dispatch_count=receipt.dispatches if receipt else 0,
        observed_response_count=receipt.responses if receipt else 0,
        received_count=collected.received if collected else None,
        excluded_count=collected.excluded if collected else None,
        retained_count=len(collected.facts) if collected else None,
        binding_reference=str(manifest),
        use_grant_reference=str(grant) if grant else None,
        limitations=collected.limitations if collected else (reason,),
    )


class JointGameEvidenceService:
    def __init__(
        self,
        admission: JointSourceAdmission,
        resources: JointCollectorResources,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        executor: ResearchReportSyncExecutor | None = None,
        one_root: JointOneRootAuthorization | None = None,
        auxiliary_conflicts: bool = False,
        source_stop: Callable[[Stream, str, StopReason], None] | None = None,
        source_failure: Callable[[Stream, str, OutcomeReason, Exception], None]
        | None = None,
        source_gate: SourceAcquisitionGate | None = None,
    ) -> None:
        self._source_gate = source_gate
        self._auxiliary_conflicts = auxiliary_conflicts and one_root is None
        self._source_stop = source_stop
        self._source_failure = source_failure
        self._executor = executor
        self._one_root = one_root
        self._admission, self._resources, self._clock = admission, resources, clock

    @property
    def synthetic_sources(self) -> bool:
        return self._resources.synthetic

    def require_session_budget(
        self, owner: UUID, *, deadline: datetime | None = None
    ) -> datetime:
        now = self._clock()
        required = (
            deadline
            if deadline is not None
            else now + timedelta(seconds=EXECUTION_SECONDS)
        )
        proof = current_authorization()
        if (
            required <= now
            or proof is None
            or proof.owner != owner
            or proof.admission_deadline < required
        ):
            raise SessionAuthorizationRequired()
        return now

    async def generate(
        self,
        run: JointRun,
        manifest: JointIdentityManifest,
        grants: dict[str, UUID],
        client: OpenAIClient,
        model: str,
        supplement: PreparedSteamSupplement | None = None,
        *,
        require_steam_access_choice: bool = False,
        root_window: RootExecutionWindow | None = None,
    ) -> JointReportExport | JointInsufficientResult | JointSteamAccessRequired:
        if root_window is not None:
            if (
                root_window.owner_user_id != run.owner
                or root_window.operation_id != run.run_id
                or not isinstance(client, RootCostClient)
                or client.window != root_window
                or self._clock() < root_window.started_at
            ):
                raise JointStop("identity_admission")
        elif isinstance(client, RootCostClient):
            raise JointStop("identity_admission")
        now = self.require_session_budget(
            run.owner,
            deadline=root_window.deadline_at if root_window is not None else None,
        )
        if self._one_root is not None:
            self._one_root.require_run(
                manifest.scope, run.manifest_id, run.run_id, grants.get("opencritic")
            )
            manifest.require_current(now)
            if supplement is not None:
                raise JointStop("identity_admission")
        elif supplement is not None or manifest.scope.steam_edition is not None:
            manifest.require_current(now)
        if manifest.revoked or manifest.verified_at > now:
            raise JointStop("identity_admission")
        if (
            run.manifest_id != manifest.manifest_id
            or run.scope_sha256 != manifest.scope.sha256
        ):
            raise JointStop("identity_admission")
        deadline = (
            root_window.deadline_at
            if root_window is not None
            else now + timedelta(seconds=EXECUTION_SECONDS)
        )
        execution = JointExecution(deadline, self._clock, self._executor)
        if root_window is not None and isinstance(client, RootCostClient):
            client.bind_execution(root_window, execution.check)
        source_lease: SourceAcquisitionLease | None = None
        try:
            async with asyncio.timeout((deadline - self._clock()).total_seconds()):
                if self._source_gate is not None and not self._source_gate.scheduled:
                    source_lease = await self._source_gate.acquire()
                admitted = await execution.run(
                    lambda: self._admission.command(run, "admit"),
                )
                if admitted.get("outcome") != "admitted" or admitted.get(
                    "scope"
                ) != manifest.scope.model_dump(mode="json"):
                    raise JointStop("identity_admission")
                return await self._generate(
                    run,
                    manifest,
                    grants,
                    client,
                    model,
                    execution,
                    supplement,
                    require_steam_access_choice=require_steam_access_choice,
                    source_lease=source_lease,
                )
        except TimeoutError:
            raise JointStop("deadline") from None
        finally:
            try:
                execution.stop()
                await execution.run(
                    lambda: self._admission.command(run, "close"),
                    cleanup=True,
                )
            finally:
                if source_lease is not None:
                    source_lease.close()

    async def _generate(
        self,
        run: JointRun,
        manifest: JointIdentityManifest,
        grants: dict[str, UUID],
        client: OpenAIClient,
        model: str,
        execution: JointExecution,
        supplement: PreparedSteamSupplement | None = None,
        *,
        require_steam_access_choice: bool = False,
        source_lease: SourceAcquisitionLease | None = None,
    ) -> JointReportExport | JointInsufficientResult | JointSteamAccessRequired:
        scope = manifest.scope
        canonical_stream = scope.canonical_stream
        descriptor = JointDescriptor(
            scope=scope,
            steam_supplement=supplement.provenance if supplement else None,
        )
        bindings = {binding.stream: binding for binding in scope.bindings}
        uses = {use.stream: use for use in scope.use_versions}
        verified: set[Stream] = set()
        exclusions = {e.stream: e.reason for e in scope.binding_exclusions}
        phases = dict.fromkeys(STREAMS, "admission")
        streams = asyncio.Semaphore(2)
        provider_locks = {
            name: asyncio.Lock()
            for name in (
                "igdb",
                "wikidata",
                "steam",
                "opencritic",
                "itad",
            )
        }

        @asynccontextmanager
        async def source_slot(stream: Stream) -> AsyncIterator[None]:
            gate = self._source_gate
            if gate is None or not gate.scheduled:
                async with streams:
                    yield
                return
            loop = asyncio.get_running_loop()
            provider = cast(
                SourceProvider, "steam" if stream.startswith("steam_") else stream
            )
            work = SourceWork(
                owner=run.owner,
                request=uuid5(run.run_id, stream),
                provider=provider,
                purpose="report",
                deadline=min(
                    acquisition_deadline,
                    loop.time() + (execution.deadline - self._clock()).total_seconds(),
                ),
                service_seconds=STREAM_SECONDS[stream] + 4.0,
                operation=run.run_id,
                step=stream,
            )
            # Wait without holding another provider, a stream semaphore or SQL
            # transaction. The turn includes source admission and owned cleanup.
            async with gate.provider(work):
                yield

        async def collect(
            stream: Stream,
        ) -> tuple[SourceOutcome, JointCollected | None]:
            requested = stream in scope.requested_streams
            provider = "steam" if stream.startswith("steam_") else stream
            grant = grants.get(provider)
            use = uses.get(stream)
            reason: OutcomeReason | None = None
            reviewed = (
                self._resources.reviewed_igdb
                if stream == "igdb"
                and isinstance(self._resources, JointCollectorResources)
                else None
            )
            if not requested:
                reason = "not_requested"
            elif stream in exclusions:
                reason = exclusions[stream]
            elif stream not in bindings:
                reason = "binding_absent"
            elif stream not in self._resources.configured_streams or (
                stream == "igdb"
                and (
                    igdb_maintenance.issuance.held()
                    if reviewed is None
                    else not reviewed.available()
                    or self._source_gate is None
                    or not self._source_gate.scheduled
                )
            ):
                reason = "not_configured"
            elif (
                use is None
                or grant is None
                or not (use.storage and use.display and use.export)
                or (
                    use.retention_until is not None
                    and use.retention_until <= self._clock()
                )
            ):
                reason = "use_not_admitted"
            if reason is not None:
                if stream == "steam_store" and supplement is not None:
                    raise JointStop("use_policy")
                return _outcome(
                    stream,
                    reason,
                    requested=requested,
                    manifest=manifest.manifest_id,
                ), None
            assert grant is not None and use is not None
            async with source_slot(stream):
                execution.check()
                try:
                    source_admission = await execution.run(
                        lambda: self._admission.command(
                            run,
                            "source",
                            grant=grant,
                            stream=stream,
                            key="standing-metadata" if reviewed is not None else None,
                        ),
                    )
                except JointStop as error:
                    if not self._auxiliary_conflicts or error.reason not in {
                        "source_permission",
                        "quota_exhausted",
                    }:
                        raise
                    return _outcome(
                        stream,
                        "provider_permission"
                        if error.reason == "source_permission"
                        else "provider_quota",
                        requested=requested,
                        manifest=manifest.manifest_id,
                    ), None
                if source_admission.get("outcome") != "source_ready":
                    raise JointStop("use_policy")
                # Old admitted schemas retain their 512 KiB permit.
                wiki_bytes = source_admission.get(
                    "wikidata_entity_response_bytes", 524288
                )
                if type(wiki_bytes) is not int or wiki_bytes not in (524288, 1572864):
                    raise JointStop("internal_contract")
                http_candidates = source_admission.get(
                    "official_site_http_candidates", False
                )
                sites = source_admission.get("official_site_metadata", False)
                if type(http_candidates) is not bool or (http_candidates and not sites):
                    raise JointStop("internal_contract")
                if type(sites) is not bool or (
                    sites
                    and (
                        stream not in ("igdb", "steam_store") or scope.base_for(stream)
                    )
                ):
                    raise JointStop("internal_contract")
                started = self._clock()
                underlying = (
                    self._resources.transport_factory(stream)
                    if self._resources.transport_factory
                    else None
                )
                transport = JointSourceTransport(
                    self._admission,
                    run,
                    grant,
                    stream,
                    scope,
                    provider_locks[provider],
                    execution=execution,
                    source_gate=self._source_gate,
                    isolate_provider_failures=self._auxiliary_conflicts,
                    wikidata_entity_response_bytes=wiki_bytes,
                    official_site_metadata=sites,
                    include_http_candidates=http_candidates,
                    transport=underlying,
                    clock=self._clock,
                )
                collected = None
                try:
                    phases[stream] = "collection"
                    async with asyncio.timeout(STREAM_SECONDS[stream]):
                        if reviewed is not None and self._one_root is not None:
                            self._one_root.require_scope(scope)
                        value = (
                            await reviewed.collect(
                                run,
                                grant,
                                scope,
                                transport,
                                execution,
                                self._auxiliary_conflicts and self._one_root is None,
                            )
                            if reviewed is not None
                            else supplement.projection
                            if stream == "steam_store" and supplement is not None
                            else await self._resources.collect(
                                scope, stream, transport, one_root=self._one_root
                            )
                            if self._one_root is not None
                            else await self._resources.collect(
                                scope, stream, transport, auxiliary_conflicts=True
                            )
                            if self._auxiliary_conflicts and stream == "igdb"
                            else await self._resources.collect(scope, stream, transport)
                        )
                        phases[stream] = "projection"
                        if self._auxiliary_conflicts and isinstance(
                            value, CriticBoundIgdbProfile
                        ):
                            steam = bindings.get("steam_store") or bindings.get(
                                "steam_reviews"
                            )
                            steam_profile = (
                                value.base_profile
                                if isinstance(value, EditionBoundIgdbProfile)
                                and steam is not None
                                and scope.base_for(steam.stream) is not None
                                else value
                            )
                            if (
                                steam is not None
                                and scope.steam_edition is None
                                and str(steam_profile.steam_app_id) != steam.provider_id
                                and not (
                                    steam_profile.steam_app_id is None
                                    and (
                                        has_provider_confirmation(scope, steam)
                                        or steam.method == "canonical_steam"
                                        or wikidata_steam_cross_id(
                                            scope.bindings,
                                            scope.subject_igdb_id(steam.stream),
                                            base=scope.base_for(steam.stream),
                                        )
                                    )
                                )
                            ):
                                if canonical_stream != "igdb":
                                    raise JointStop("identity_conflict")
                                for dependent in scope.bindings:
                                    if (
                                        dependent.stream
                                        in {
                                            "steam_store",
                                            "steam_reviews",
                                        }
                                        or (
                                            dependent.stream == "itad"
                                            and not has_provider_confirmation(
                                                scope, dependent
                                            )
                                        )
                                        or (
                                            dependent.stream == "opencritic"
                                            and not has_provider_confirmation(
                                                scope, dependent
                                            )
                                            and not wikidata_critic_cross_id(
                                                scope.bindings,
                                                scope.subject_igdb_id("opencritic"),
                                                base=scope.base_for("opencritic"),
                                            )
                                        )
                                        or (
                                            dependent.stream == "wikidata"
                                            and any(
                                                "steam:" in ref
                                                for ref in dependent.evidence_references
                                            )
                                        )
                                    ):
                                        exclusions[dependent.stream] = (
                                            "binding_unverified"
                                            if steam_profile.steam_app_id is None
                                            else "identity_conflict"
                                        )
                        collected = project_joint_source(
                            scope,
                            stream,
                            value,
                            use,
                            synthetic=self._resources.synthetic,
                            supplement=supplement.provenance
                            if stream == "steam_store" and supplement is not None
                            else None,
                        )
                        verified.add(stream)
                        if not collected.facts:
                            collected = None
                            reason = "identity_only"
                        else:
                            reason = (
                                "partial_evidence"
                                if collected.partial
                                else "substantive_evidence"
                            )
                except JointStop as error:
                    if (
                        not self._auxiliary_conflicts
                        or error.reason
                        not in {"identity_conflict", "source_permission"}
                        or stream == canonical_stream
                        and error.reason == "identity_conflict"
                        or transport.receipt.failure is not None
                    ):
                        execution.stop()
                        raise
                    collected = None
                    reason = (
                        "identity_conflict"
                        if error.reason == "identity_conflict"
                        else "provider_permission"
                    )
                except SessionAuthorizationRequired:
                    execution.stop()
                    raise
                except Exception as error:
                    failure = transport.receipt.failure
                    if failure is not None and not isinstance(failure, JointMissing):
                        raise failure from None
                    reason = ordinary_source_failure(
                        failure or error,
                        auxiliary=self._auxiliary_conflicts
                        and stream != canonical_stream,
                        provider_failures=self._auxiliary_conflicts,
                    )
                    if self._source_failure is not None:
                        self._source_failure(stream, phases[stream], reason, error)
                finally:
                    await transport.close_owned()
                if isinstance(transport.receipt.failure, JointMissing):
                    collected = None
                    reason = transport.receipt.failure.reason
                elif transport.receipt.failure is not None:
                    raise transport.receipt.failure
                assert reason is not None
                return _outcome(
                    stream,
                    reason,
                    requested=requested,
                    collected=collected,
                    transport=transport,
                    started=started,
                    ended=self._clock(),
                    grant=grant,
                    manifest=manifest.manifest_id,
                ), collected

        async def guarded_collect(
            stream: Stream,
        ) -> tuple[SourceOutcome, JointCollected | None]:
            try:
                return await collect(stream)
            except SourceWaitRejected as error:
                reason = ordinary_source_failure(error)
                if self._source_failure is not None:
                    self._source_failure(stream, "admission", reason, error)
                return _outcome(
                    stream,
                    reason,
                    requested=stream in scope.requested_streams,
                    manifest=manifest.manifest_id,
                ), None
            except JointStop as error:
                execution.stop()
                if self._source_stop is not None:
                    self._source_stop(stream, phases[stream], error.reason)
                raise
            except BaseException:
                execution.stop()
                raise

        # Check the original anchor first so a real identity conflict still stops.
        # Source outages do not invalidate other retained native relationships.
        acquisition_deadline = asyncio.get_running_loop().time() + ACQUISITION_SECONDS
        canonical_first = self._auxiliary_conflicts or canonical_stream != "igdb"
        first = await guarded_collect(canonical_stream) if canonical_first else None
        if (
            not self._auxiliary_conflicts
            and canonical_first
            and manifest.expires_at <= self._clock()
            and canonical_stream not in verified
        ):
            raise JointStop("identity_admission")
        early: dict[Stream, tuple[SourceOutcome, JointCollected | None]] = {}
        if first is not None:
            early[canonical_stream] = first
        canonical = scope.canonical_binding
        if (
            self._auxiliary_conflicts
            and (
                canonical.game_type not in {"base_game", "unknown"}
                or scope.steam_edition is not None
                or any(
                    b.stream == "steam_store" and has_provider_confirmation(scope, b)
                    for b in scope.bindings
                )
            )
            and "steam_store" in bindings
        ):
            # A derivative's Store mismatch must not admit the original game's
            # review/price/critic evidence through the same disputed Steam ID.
            early["steam_store"] = await guarded_collect("steam_store")
            if early["steam_store"][0].reason == "identity_conflict":
                for dependent in scope.bindings:
                    if (
                        dependent.stream in {"steam_reviews", "itad"}
                        or (
                            dependent.stream == "opencritic"
                            and not wikidata_critic_cross_id(
                                scope.bindings,
                                scope.subject_igdb_id("opencritic"),
                                base=scope.base_for("opencritic"),
                            )
                        )
                        or (
                            dependent.stream == "wikidata"
                            and any(
                                "steam:" in ref for ref in dependent.evidence_references
                            )
                        )
                    ):
                        exclusions[dependent.stream] = "identity_conflict"
        if (
            require_steam_access_choice
            and self._auxiliary_conflicts
            and supplement is None
        ):
            if "steam_store" not in early:
                early["steam_store"] = await guarded_collect("steam_store")
            if early["steam_store"][0].reason == "age_gate":
                # This attempt closes before the user decides. A later explicit
                # continuation rechecks identity, source permissions and access.
                return JointSteamAccessRequired(
                    selection=selection_for_scope(scope),
                    steam_app_id=int(bindings["steam_store"].provider_id),
                )
        pending_streams = [stream for stream in STREAMS if stream not in early]
        tasks = [
            asyncio.create_task(guarded_collect(stream)) for stream in pending_streams
        ]
        try:
            async with asyncio.timeout_at(acquisition_deadline):
                results = await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        completed = dict(zip(pending_streams, results, strict=True))
        completed.update(early)
        results = [completed[stream] for stream in STREAMS]
        outcomes = tuple(result[0] for result in results)
        acquired = tuple(result[1] for result in results if result[1] is not None)
        if not any(item.has_substantive_evidence for item in acquired):
            # Metadata can enrich a report with real evidence, but tags alone
            # must not turn an unavailable Store page into a paid report.
            outcomes = tuple(
                SourceOutcome.model_validate(
                    {
                        **outcome.model_dump(),
                        "disposition": "missing",
                        "coverage": None,
                        "reason": "identity_only",
                        "retained_count": 0,
                    }
                )
                if outcome.disposition == "acquired"
                else outcome
                for outcome in outcomes
            )
            acquired = ()
        if self._auxiliary_conflicts:
            for outcome in outcomes:
                if outcome.requested and outcome.disposition != "acquired":
                    excluded = await execution.run(
                        lambda: self._admission.command(
                            run,
                            "exclude",
                            stream=outcome.stream,
                            key=outcome.reason,
                        )
                    )
                    if excluded != {"outcome": "excluded"}:
                        raise JointStop("use_policy")
        execution.check()
        if self._auxiliary_conflicts and not acquired:
            return JointInsufficientResult(descriptor, outcomes)
        if manifest.expires_at <= self._clock():
            if not (
                any(
                    item.stream in verified
                    for item in outcomes
                    if item.disposition == "acquired"
                )
                if self._auxiliary_conflicts
                else canonical_stream in verified
                if canonical_first
                else set(bindings).issubset(verified)
            ):
                raise JointStop("identity_admission")
            renewal = await execution.run(
                lambda: self._admission.command(run, "renew"),
            )
            if renewal.get("outcome") != "renewed":
                raise JointStop("identity_admission")
        if not acquired:
            return JointInsufficientResult(descriptor, outcomes)

        # All source responses/cleanup are settled before another acquisition.
        # Model execution then proceeds under its independent durable queue slot.
        if source_lease is not None:
            source_lease.close()

        def model_boundary() -> None:
            execution.check()
            result = self._admission.command(run, "model")
            if result.get("outcome") != "model_ready":
                raise JointStop("use_policy")

        return await execution.run(
            lambda: synthesize_joint(
                descriptor,
                acquired,
                outcomes,
                run_id=run.run_id,
                generated_at=self._clock(),
                client=client,
                model=model,
                provider="mock" if self._resources.synthetic else "openai",
                before_stage=model_boundary,
            )
        )
