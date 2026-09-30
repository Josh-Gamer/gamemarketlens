"""Authorized game selection followed by the existing joint generation pipeline."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_joint_identity import (
    JointIdentityData,
    JointSteamCandidate,
)
from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_report_history_runtime import (
    BffReportHistoryRuntime,
)
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_trial_bindings import discover_bindings
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.api.bff_trial_wikidata import TrialWikidataIdentityClient
from game_market_intel.config import AppSettings
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.transport import IdentityTransport
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import WikidataIdentityClient
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.joint_configuration import (
    FAMILY,
    JointConfiguration,
)
from game_market_intel.research_reports.joint_contract import (
    BindingExclusion,
    JointBinding,
    JointMissing,
    JointStop,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
    TrialSelectionUnsupported,
    trial_scope,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    PreparedSteamSupplement,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_models import JointInsufficientData
    from game_market_intel.api.bff_direct_research_runtime import (
        BffDirectResearchRuntime,
        PreparedDirectReport,
    )


@dataclass(frozen=True)
class BffTrialResearch:
    configuration: ResearchTrialConfiguration
    admission: ResearchTrialAdmission
    history: BffReportHistoryRuntime
    settings: AppSettings
    cost: ResearchCostAdmission
    sources: JointSourceAdmission
    resources: JointCollectorResources
    keys: JointKeySource
    identity_transport: IdentityTransport
    wikidata_identity: WikidataIdentityClient
    client: OpenAIClient
    clock: Callable[[], datetime]
    monotonic: Callable[[], float]
    observation: BffResearchObservation | None
    supplements: JointSteamSupplementRegistry

    def require_owner(self, owner: UUID) -> None:
        if (
            self.configuration.version != "private-research-v2"
            and owner != self.configuration.owner_user_id
        ):
            raise JointStop("identity_admission")

    @asynccontextmanager
    async def identity(
        self, owner: UUID
    ) -> AsyncIterator[tuple[IdentityResolverService, TrialIdentityTransport]]:
        self.require_owner(owner)
        transport = TrialIdentityTransport(
            self.admission,
            owner,
            self.identity_transport,
            isolate_provider_failures=self.configuration.version
            == "private-research-v2",
        )
        await transport.begin()
        try:
            yield (
                IdentityResolverService(
                    transport,
                    self.keys.igdb() if self.keys.configured("igdb") else None,
                    clock=self.monotonic,
                    utc_clock=lambda: self.clock().timestamp(),
                ),
                transport,
            )
            if transport.failure is not None:
                raise transport.failure
        finally:
            await transport.close()

    async def search(
        self, owner: UUID, request: GameIdentityMatchResolveRequest
    ) -> TrialSearchData:
        self.require_owner(owner)
        window = await await_worker(partial(self.admission.window, owner, start=True))
        window.require_configuration(self.configuration)
        async with self.identity(owner) as (resolver, transport):
            found = await GameIdentityMatchService(
                resolver,
                WikidataIdentityService(
                    TrialWikidataIdentityClient(transport, self.wikidata_identity)
                ),
                igdb_only=not window.private_access,
            ).resolve(request)
        return TrialSearchData(
            matches=found.data,
            ends_at=None if window.private_access else window.ends_at,
        )

    async def prepare(self, owner: UUID, selected: TrialSelection) -> JointIdentityData:
        phase = "admission"
        try:
            self.require_owner(owner)
            window = await await_worker(partial(self.admission.window, owner))
            window.require_configuration(self.configuration)
            permissions = await await_worker(partial(self.admission.permissions, owner))
            phase = "identity"
            async with self.identity(owner) as (resolver, transport):
                found = await resolver.resolve(
                    IgdbIdIdentityRequest(mode="igdb_id", igdb_id=selected.igdb_id)
                )
            if len(found.data.candidates) != 1:
                raise JointStop("identity_conflict")
            phase = "scope"
            revision = await await_worker(partial(self.admission.revision, owner))
            scope = trial_scope(
                selected,
                found.data.candidates[0],
                revision=revision,
                window=window,
                now=self.clock(),
                use_versions=tuple(
                    use.with_deadline(window.retention_until)
                    for use in permissions.use_versions
                ),
            )
            phase = "bindings"
            wiki: tuple[JointBinding, ...] = ()
            wiki_requests = 0
            exclusions = list(scope.binding_exclusions)
            if selected.wikidata_qid is not None and not any(
                e.stream == "wikidata" for e in exclusions
            ):
                if not window.private_access:
                    raise JointStop("identity_admission")
                async with self.identity(owner) as (_, wiki_transport):
                    try:
                        wiki = await selected_wikidata_binding(
                            wiki_transport,
                            self.wikidata_identity,
                            scope,
                            selected.wikidata_qid,
                            auxiliary_conflicts=window.private_access,
                        )
                    except JointMissing as error:
                        exclusions.append(
                            BindingExclusion.model_validate(
                                {"stream": "wikidata", "reason": error.reason}
                            )
                        )
                wiki_requests = wiki_transport.requests
            (
                additional,
                discovery_requests,
                discovered_exclusions,
            ) = await discover_bindings(
                self.admission,
                owner,
                scope,
                permissions,
                self.resources,
                self.observation,
                auxiliary_conflicts=window.private_access,
            )
            scope = trial_scope(
                selected,
                found.data.candidates[0],
                revision=revision,
                window=window,
                now=self.clock(),
                use_versions=scope.use_versions,
                additional_bindings=(*wiki, *additional),
                binding_exclusions=(*exclusions, *discovered_exclusions),
            )
            phase = "manifest"
            await await_worker(partial(self.admission.prepare, owner, scope))
            manifest = await await_worker(
                partial(
                    self.admission.manifest,
                    owner,
                    revision=revision,
                    igdb_id=selected.igdb_id,
                    selected_title=selected.selected_title,
                )
            )
            steam = next((b for b in scope.bindings if b.stream == "steam_store"), None)
            identity = JointIdentityData(
                selection=SelectedIgdbResearchReportRequest(
                    igdb_id=selected.igdb_id,
                    selected_title=selected.selected_title,
                    research_object_revision=revision,
                ),
                requested_streams=scope.requested_streams,
                verified_at=manifest.verified_at,
                expires_at=manifest.expires_at,
                fresh_source_requests=(
                    transport.requests + wiki_requests + discovery_requests
                ),
                bound_streams=tuple(binding.stream for binding in scope.bindings),
                binding_exclusions=scope.binding_exclusions,
                trial_ends_at=None if window.private_access else window.ends_at,
                private_access=window.private_access,
                steam_candidate=(
                    JointSteamCandidate(
                        title=selected.selected_title,
                        binding=steam,
                        source_url=str(scope.research_object.canonical_url),
                    )
                    if window.private_access and steam is not None
                    else None
                ),
            )
            return identity
        except Exception as error:
            if self.observation is not None:
                self.observation.trial_preparation_stop(
                    phase,
                    error.reason
                    if isinstance(error, JointStop)
                    else "internal_contract",
                    check=error.check
                    if isinstance(error, TrialSelectionUnsupported)
                    else None,
                )
            raise

    def controlled_for_selection(
        self, owner: UUID, selected: SelectedIgdbResearchReportRequest
    ) -> ControlledResearchAdmission:
        self.require_owner(owner)
        window = self.admission.window(owner)
        window.require_configuration(self.configuration)
        manifest = self.admission.manifest(
            owner,
            revision=selected.research_object_revision,
            igdb_id=selected.igdb_id,
            selected_title=selected.selected_title,
        )
        scope = manifest.scope
        return ControlledResearchAdmission(
            ControlledResearchConfiguration(
                mode="joint_selected",
                owner=owner,
                starts_at=window.starts_at,
                ends_at=window.ends_at,
                policy_version=CURRENT_POLICY_VERSION,
                query=scope.research_object.title,
                language=scope.locale,
                igdb_id=selected.igdb_id,
                igdb_title=selected.selected_title,
                families=(FAMILY,),
                joint=JointConfiguration(
                    manifest_id=manifest.manifest_id,
                    scope=scope,
                    configured_streams=self.resources.configured_streams,
                    trial_window=window,
                ),
            ),
            self.clock,
        )

    async def direct(
        self, owner: UUID, selected: SelectedIgdbResearchReportRequest
    ) -> BffDirectResearchRuntime:
        from game_market_intel.api.bff_joint_resources import build_joint_direct_runtime

        controlled = await await_worker(
            partial(self.controlled_for_selection, owner, selected)
        )
        child = build_joint_direct_runtime(
            self.history,
            settings=self.settings,
            controlled=controlled,
            cost=self.cost.for_controlled(controlled),
            sources=self.sources,
            resources=self.resources,
            client=self.client,
            utc_clock=self.clock,
            monotonic_clock=self.monotonic,
            observation=self.observation,
            supplements=self.supplements,
        )
        return child

    async def generate(
        self,
        owner: UUID,
        selected: SelectedIgdbResearchReportRequest,
        supplement: PreparedSteamSupplement | None = None,
    ) -> PreparedDirectReport | JointInsufficientData:
        child = await self.direct(owner, selected)
        try:
            return await child.generate(
                FAMILY, selected, owner=owner, steam_supplement=supplement
            )
        finally:
            await child.aclose(clear_supplements=False)
