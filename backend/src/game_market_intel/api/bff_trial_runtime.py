"""A-only free choice, followed by the existing joint generation pipeline."""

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
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_trial_bindings import discover_bindings
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.config import AppSettings
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.transport import IdentityTransport
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import HttpxWikidataIdentityClient
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.joint_configuration import (
    FAMILY,
    JointConfiguration,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
    trial_scope,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_models import JointInsufficientData
    from game_market_intel.api.bff_direct_research_runtime import PreparedDirectReport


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
    client: OpenAIClient
    clock: Callable[[], datetime]
    monotonic: Callable[[], float]
    observation: BffResearchObservation | None

    def require_owner(self, owner: UUID) -> None:
        if owner != self.configuration.owner_user_id:
            raise JointStop("identity_admission")

    @asynccontextmanager
    async def identity(
        self, owner: UUID
    ) -> AsyncIterator[tuple[IdentityResolverService, TrialIdentityTransport]]:
        self.require_owner(owner)
        transport = TrialIdentityTransport(
            self.admission, owner, self.identity_transport
        )
        await transport.begin()
        try:
            yield (
                IdentityResolverService(
                    transport,
                    self.keys.igdb(),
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
        async with self.identity(owner) as (resolver, _):
            found = await GameIdentityMatchService(
                resolver,
                WikidataIdentityService(HttpxWikidataIdentityClient()),
                igdb_only=True,
            ).resolve(request)
        return TrialSearchData(matches=found.data, ends_at=window.ends_at)

    async def prepare(self, owner: UUID, selected: TrialSelection) -> JointIdentityData:
        phase = "admission"
        try:
            self.require_owner(owner)
            window = await await_worker(partial(self.admission.window, owner))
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
            additional, discovery_requests = await discover_bindings(
                self.admission,
                owner,
                scope,
                permissions,
                self.resources,
                self.observation,
            )
            scope = trial_scope(
                selected,
                found.data.candidates[0],
                revision=revision,
                window=window,
                now=self.clock(),
                use_versions=scope.use_versions,
                additional_bindings=additional,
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
            return JointIdentityData(
                selection=SelectedIgdbResearchReportRequest(
                    igdb_id=selected.igdb_id,
                    selected_title=selected.selected_title,
                    research_object_revision=revision,
                ),
                requested_streams=scope.requested_streams,
                verified_at=manifest.verified_at,
                expires_at=manifest.expires_at,
                fresh_source_requests=transport.requests + discovery_requests,
                bound_streams=tuple(binding.stream for binding in scope.bindings),
                trial_ends_at=window.ends_at,
            )
        except Exception as error:
            if self.observation is not None:
                self.observation.trial_preparation_stop(
                    phase,
                    error.reason
                    if isinstance(error, JointStop)
                    else "internal_contract",
                )
            raise

    def controlled_for_selection(
        self, owner: UUID, selected: SelectedIgdbResearchReportRequest
    ) -> ControlledResearchAdmission:
        self.require_owner(owner)
        window = self.admission.window(owner)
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

    async def generate(
        self, owner: UUID, selected: SelectedIgdbResearchReportRequest
    ) -> PreparedDirectReport | JointInsufficientData:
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
        )
        try:
            return await child.generate(FAMILY, selected, owner=owner)
        finally:
            await child.aclose()
