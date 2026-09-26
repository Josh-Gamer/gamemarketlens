"""Six real collectors, partial continuation, one joint report and zero fallback."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import httpx
from pydantic import SecretStr

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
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
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    project_joint_source,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_synthesis import synthesize_joint
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter
from game_market_intel.sources.joint_transport import JointSourceTransport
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


@dataclass(frozen=True, repr=False)
class JointCollectorResources:
    configured_streams: tuple[Stream, ...]
    igdb_credentials: Callable[[], IdentityCredentials] | None = None
    critic_key: Callable[[], SecretStr] | None = None
    itad_key: Callable[[], SecretStr] | None = None
    synthetic: bool = False
    transport_factory: Callable[[Stream], httpx.AsyncBaseTransport] | None = None

    async def collect(
        self,
        scope: JointScope,
        stream: Stream,
        transport: JointSourceTransport,
        *,
        one_root: JointOneRootAuthorization | None = None,
    ) -> Projection:
        """Create credentials/clients only after this stream passed admission."""
        if one_root is not None:
            one_root.require_scope(scope)
        bindings = {binding.stream: binding for binding in scope.bindings}
        selected = scope.research_object
        identity = bindings[stream].provider_id
        steam = bindings.get("steam_store") or bindings.get("steam_reviews")
        if stream == "igdb" and self.igdb_credentials is not None:
            return await IgdbGameProfileSourceService(
                HttpxIgdbIdentityTransport(transport=transport),
                self.igdb_credentials(),
                adapter=JointIgdbIdentityAdapter(scope),
            ).acquire(int(identity))
        if stream == "wikidata":
            return await WikidataGameProfileSourceService(
                HttpxWikidataGameProfileClient(transport=transport),
            ).acquire(identity, scope.locale)
        if stream == "steam_store":
            return await SteamStoreProductPageService(
                HttpxSteamStoreTransport(transport=transport),
            ).acquire(int(identity), selected.title)
        if stream == "steam_reviews":
            return await SteamUserReviewsService(
                HttpxSteamUserReviewsTransport(transport=transport),
            ).collect(int(identity))
        if stream == "opencritic" and self.critic_key is not None:
            method = bindings[stream].method
            return await OpenCriticCriticSource(
                self.critic_key(),
                transport=transport,
            ).acquire(
                igdb_id=int(selected.canonical_source_id),
                steam_app_id=int(steam.provider_id) if steam else None,
                title=selected.title,
                revision=selected.revision,
                expected_id=int(identity),
                selection_method=(
                    "resolve_from_detail"
                    if one_root is not None
                    else "author_confirmed_candidate"
                    if method == "author_confirmed_candidate"
                    else "official_steam_cross_id"
                ),
                allow_missing_game_type=one_root is not None,
                expected_selection_method=(
                    None
                    if one_root is None
                    else "author_confirmed_candidate"
                    if method == "author_confirmed_candidate"
                    else "official_steam_cross_id"
                ),
            )
        if stream == "itad" and self.itad_key is not None and steam is not None:
            return await ItadPriceSource(
                self.itad_key(),
                transport=transport,
            ).acquire(
                igdb_id=int(selected.canonical_source_id),
                steam_app_id=int(steam.provider_id),
                title=selected.title,
                revision=selected.revision,
                expected_itad_id=identity,
            )
        raise JointStop("internal_contract")


def ordinary_source_failure(error: Exception) -> OutcomeReason:
    if isinstance(error, JointMissing):
        return error.reason
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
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
    if category in ordinary:
        return ordinary[category]
    if category in (
        "source_identity_mismatch",
        "opencritic_identity_mismatch",
        "itad_identity_mismatch",
    ):
        raise JointStop("identity_conflict")
    if category in (
        "identity_authentication",
        "opencritic_permission",
        "itad_permission",
    ):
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
    receipt = transport.receipt if transport is not None else None
    excluded = transport is None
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
        source_stop: Callable[[Stream, str, StopReason], None] | None = None,
    ) -> None:
        self._source_stop = source_stop
        self._executor = executor
        self._one_root = one_root
        self._admission, self._resources, self._clock = admission, resources, clock

    def require_session_budget(self, owner: UUID) -> datetime:
        now = self._clock()
        proof = current_authorization()
        if (
            proof is None
            or proof.owner != owner
            or proof.admission_deadline - now < timedelta(seconds=EXECUTION_SECONDS)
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
    ) -> JointReportExport | JointInsufficientResult:
        now = self.require_session_budget(run.owner)
        if self._one_root is not None:
            self._one_root.require_run(
                manifest.scope, run.manifest_id, run.run_id, grants.get("opencritic")
            )
            manifest.require_current(now)
            if supplement is not None:
                raise JointStop("identity_admission")
        elif supplement is not None:
            manifest.require_current(now)
        if manifest.revoked or manifest.verified_at > now:
            raise JointStop("identity_admission")
        if (
            run.manifest_id != manifest.manifest_id
            or run.scope_sha256 != manifest.scope.sha256
        ):
            raise JointStop("identity_admission")
        execution = JointExecution(
            now + timedelta(seconds=EXECUTION_SECONDS),
            self._clock,
            self._executor,
        )
        try:
            async with asyncio.timeout(EXECUTION_SECONDS):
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
                )
        except TimeoutError:
            raise JointStop("deadline") from None
        finally:
            execution.stop()
            await execution.run(
                lambda: self._admission.command(run, "close"),
                cleanup=True,
            )

    async def _generate(
        self,
        run: JointRun,
        manifest: JointIdentityManifest,
        grants: dict[str, UUID],
        client: OpenAIClient,
        model: str,
        execution: JointExecution,
        supplement: PreparedSteamSupplement | None = None,
    ) -> JointReportExport | JointInsufficientResult:
        scope = manifest.scope
        descriptor = JointDescriptor(
            scope=scope,
            steam_supplement=supplement.provenance if supplement else None,
        )
        bindings = {binding.stream: binding for binding in scope.bindings}
        uses = {use.stream: use for use in scope.use_versions}
        verified: set[Stream] = set()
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

        async def collect(
            stream: Stream,
        ) -> tuple[SourceOutcome, JointCollected | None]:
            requested = stream in scope.requested_streams
            provider = "steam" if stream.startswith("steam_") else stream
            grant = grants.get(provider)
            use = uses.get(stream)
            reason: OutcomeReason | None = None
            if not requested:
                reason = "not_requested"
            elif stream not in bindings:
                reason = "binding_absent"
            elif stream not in self._resources.configured_streams:
                reason = "not_configured"
            elif (
                use is None
                or grant is None
                or not (use.storage and use.display and use.export)
                or use.retention_until <= self._clock()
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
            async with streams:
                execution.check()
                source_admission = await execution.run(
                    lambda: self._admission.command(
                        run,
                        "source",
                        grant=grant,
                        stream=stream,
                    ),
                )
                if source_admission.get("outcome") != "source_ready":
                    raise JointStop("use_policy")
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
                    transport=underlying,
                    clock=self._clock,
                )
                collected = None
                try:
                    phases[stream] = "collection"
                    async with asyncio.timeout(STREAM_SECONDS[stream]):
                        value = (
                            supplement.projection
                            if stream == "steam_store" and supplement is not None
                            else await self._resources.collect(
                                scope, stream, transport, one_root=self._one_root
                            )
                            if self._one_root is not None
                            else await self._resources.collect(scope, stream, transport)
                        )
                        phases[stream] = "projection"
                        collected = project_joint_source(
                            scope,
                            stream,
                            value,
                            use,
                            synthetic=self._resources.synthetic,
                        )
                        if stream == "steam_store" and supplement is not None:
                            collected = replace(
                                collected,
                                source=collected.source.model_copy(
                                    update={
                                        "attribution": (
                                            "Steam Store — user-supplied "
                                            "public product page"
                                        ),
                                    }
                                ),
                                limitations=(
                                    *collected.limitations,
                                    "Explicit browser supplement; "
                                    "zero Store HTTP requests.",
                                ),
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
                except (JointStop, SessionAuthorizationRequired):
                    execution.stop()
                    raise
                except Exception as error:
                    if transport.receipt.failure is not None:
                        raise transport.receipt.failure from None
                    reason = ordinary_source_failure(error)
                finally:
                    await transport.close_owned()
                if transport.receipt.failure is not None:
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
            except JointStop as error:
                execution.stop()
                if self._source_stop is not None:
                    self._source_stop(stream, phases[stream], error.reason)
                raise
            except BaseException:
                execution.stop()
                raise

        tasks = [asyncio.create_task(guarded_collect(stream)) for stream in STREAMS]
        try:
            async with asyncio.timeout(ACQUISITION_SECONDS):
                results = await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        outcomes = tuple(result[0] for result in results)
        acquired = tuple(result[1] for result in results if result[1] is not None)
        execution.check()
        if manifest.expires_at <= self._clock():
            if not set(bindings).issubset(verified):
                raise JointStop("identity_admission")
            renewal = await execution.run(
                lambda: self._admission.command(run, "renew"),
            )
            if renewal.get("outcome") != "renewed":
                raise JointStop("identity_admission")
        if not acquired:
            return JointInsufficientResult(descriptor, outcomes)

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
