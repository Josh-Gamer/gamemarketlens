"""Selected IGDB identity, bounded critic acquisition and two existing model stages."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from game_market_intel.config import AppSettings
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.opencritic_evidence import (
    CriticSelection,
    quote_candidates,
)
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.providers.factory import (
    _create_configured_openai_client,
    create_openai_selected_profile_research_report_providers,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIResearchReportSynthesizer,
)
from game_market_intel.research_reports.providers.opencritic_provider import (
    CriticSelectionState,
    OpenCriticStructuredFactExtractor,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.selected_igdb_itad_report import _AcquiredProfile
from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportResult,
    SelectedIgdbResearchReportService,
)
from game_market_intel.sources.igdb_critic_identity import CriticBoundIgdbProfile
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticCriticSource,
    OpenCriticInitialScope,
    OpenCriticSnapshot,
    OpenCriticSourceError,
)


@dataclass(frozen=True)
class SelectedIgdbOpenCriticResult:
    narrative: SelectedIgdbResearchReportResult
    snapshot: OpenCriticSnapshot
    selection: CriticSelection


class SelectedIgdbOpenCriticReportService:
    def __init__(
        self,
        igdb: IgdbGameProfileSource,
        critic: OpenCriticCriticSource,
        settings: AppSettings,
        *,
        binding: OpenCriticBinding | OpenCriticInitialScope,
        openai_client: OpenAIClient | None = None,
        executor: ResearchReportSyncExecutor | None = None,
    ) -> None:
        self._igdb, self._critic, self._settings = igdb, critic, settings
        self._binding, self._client, self._executor = binding, openai_client, executor

    async def run(
        self,
        request: SelectedIgdbResearchReportRequest,
        *,
        expected_binding: OpenCriticBinding | None = None,
    ) -> SelectedIgdbOpenCriticResult:
        binding = self._binding
        if (
            request.igdb_id != binding.igdb_id
            or (
                isinstance(binding, OpenCriticBinding)
                and request.research_object_revision != binding.selection_revision
            )
            or (expected_binding is not None and expected_binding != binding)
        ):
            raise OpenCriticSourceError("opencritic_identity_mismatch")
        profile = await self._igdb.acquire(request.igdb_id)
        if (
            type(profile) is not CriticBoundIgdbProfile
            or profile.source_game_id != binding.igdb_id
            or (
                profile.steam_app_id != binding.steam_app_id
                and (
                    isinstance(binding, OpenCriticBinding)
                    or (
                        profile.steam_app_id is not None
                        and binding.steam_app_id is not None
                    )
                )
            )
            or unicodedata.normalize("NFC", profile.title).casefold()
            != unicodedata.normalize("NFC", request.selected_title).casefold()
        ):
            raise OpenCriticSourceError("opencritic_identity_mismatch")
        snapshot = await self._critic.acquire(
            igdb_id=binding.igdb_id,
            steam_app_id=profile.steam_app_id,
            title=profile.title,
            revision=request.research_object_revision,
            expected_id=binding.opencritic_game_id,
            selection_method=binding.selection_method,
            allow_missing_game_type=(
                isinstance(binding, OpenCriticInitialScope)
                and binding.allow_missing_game_type
            ),
        )
        if isinstance(binding, OpenCriticBinding):
            valid_binding = snapshot.binding == binding
        else:
            valid_binding = (
                snapshot.binding.igdb_id == binding.igdb_id
                and snapshot.binding.opencritic_game_id == binding.opencritic_game_id
                and snapshot.binding.steam_app_id == profile.steam_app_id
                and snapshot.binding.selection_revision
                == request.research_object_revision
                and snapshot.binding.contract == binding.contract
            )
        if not valid_binding:
            raise OpenCriticSourceError("opencritic_identity_mismatch")
        state = CriticSelectionState()
        eligible = bool(quote_candidates(snapshot))

        def providers(
            settings: AppSettings,
        ) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
            if not eligible:
                state.selection = CriticSelection(
                    high=(),
                    low=(),
                    opinion=None,
                    opinion_fact_ids=(),
                )
                return create_openai_selected_profile_research_report_providers(
                    settings,
                    preset_id="selected_igdb_profile_v1",
                    openai_client=self._client,
                )
            client, model = _create_configured_openai_client(
                settings,
                openai_client=self._client,
            )
            return (
                OpenCriticStructuredFactExtractor(client, model, snapshot, state),
                OpenAIResearchReportSynthesizer(client, model),
            )

        narrative = await SelectedIgdbResearchReportService(
            _AcquiredProfile(profile),
            self._settings,
            openai_client=self._client,
            provider_factory=providers,
            executor=self._executor,
        ).run(request)
        if state.selection is None:
            raise ProviderExecutionError("Critic selection was not completed.")
        return SelectedIgdbOpenCriticResult(narrative, snapshot, state.selection)
