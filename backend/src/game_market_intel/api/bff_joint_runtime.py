"""Joint generation over the existing cost, publication and owned worker graph."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_direct_research_models import (
    JointInsufficientData,
    JointResult,
    validate_capture_budgets,
)
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_joint_identity import (
    JointIdentityData,
    JointSteamCandidate,
)
from game_market_intel.research_reports.joint_access import (
    JointSteamAccessRequired,
    SteamAccessDecision,
)
from game_market_intel.research_reports.joint_configuration import JointConfiguration
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.joint_game_evidence import (
    JointGameEvidenceService,
    JointInsufficientResult,
)
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    PreparedSteamSupplement,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_runtime import PreparedDirectReport


@dataclass(frozen=True)
class BffJointResearch:
    configuration: JointConfiguration
    admission: JointSourceAdmission
    service: JointGameEvidenceService
    supplements: JointSteamSupplementRegistry | None = None

    async def identity(self, owner: UUID) -> JointIdentityData:
        from game_market_intel.research_reports.joint_selection import (
            selection_for_scope,
        )

        config = self.configuration
        registry = await await_worker(
            partial(
                self.admission.registry,
                owner,
                config.manifest_id,
                config.scope.sha256,
            )
        )
        if registry.manifest.scope != config.scope:
            raise JointStop("identity_admission")
        selected = config.scope.research_object
        steam = next(
            (b for b in config.scope.bindings if b.stream == "steam_store"), None
        )
        return JointIdentityData(
            selection=selection_for_scope(config.scope),
            requested_streams=config.scope.requested_streams,
            verified_at=registry.manifest.verified_at,
            expires_at=registry.manifest.expires_at,
            steam_candidate=(
                JointSteamCandidate(
                    title=steam.selected_title or selected.title,
                    binding=steam,
                    source_url=f"https://store.steampowered.com/app/{steam.provider_id}/",
                )
                if steam is not None and selected.canonical_url is not None
                else None
            ),
        )

    async def prepare(
        self,
        operation: ResearchCostOperation,
        client: OpenAIClient,
        model: str,
        supplement: PreparedSteamSupplement | None = None,
        *,
        steam_access_decision: SteamAccessDecision | None = None,
        report_language: ReportLanguage | None = None,
    ) -> PreparedDirectReport | JointInsufficientData | JointSteamAccessRequired:
        config = self.configuration
        registry = await await_worker(
            partial(
                self.admission.registry,
                operation.owner,
                config.manifest_id,
                config.scope.sha256,
            )
        )
        if registry.manifest.scope != config.scope:
            raise JointStop("identity_admission")
        if config.one_root is not None:
            config.one_root.require_run(
                registry.manifest.scope,
                registry.manifest.manifest_id,
                operation.operation_id,
                registry.grants.get("opencritic"),
            )
            if supplement is not None:
                raise JointStop("identity_admission")
        private_access = bool(
            config.trial_window and config.trial_window.private_access
        )
        if report_language is not None and not private_access:
            raise JointStop("identity_admission")
        if steam_access_decision is not None and (
            not private_access or supplement is not None
        ):
            raise JointStop("identity_admission")
        run = JointRun(
            operation.owner,
            operation.operation_id,
            config.manifest_id,
            config.scope.sha256,
        )
        value = await self.service.generate(
            run,
            registry.manifest,
            {str(provider): grant for provider, grant in registry.grants.items()},
            client,
            model,
            supplement=supplement,
            # The normal product request can finish from independent evidence.
            # Optional supplements never become a prerequisite for a saved report.
            require_steam_access_choice=False,
            root_window=operation.root_window,
        )
        if isinstance(value, JointSteamAccessRequired):
            return value
        if isinstance(value, JointInsufficientResult):
            return JointInsufficientData(outcomes=value.outcomes)
        return self.prepare_export(value, run, report_language)

    @staticmethod
    def prepare_export(
        value: JointReportExport,
        run: JointRun,
        report_language: ReportLanguage | None,
    ) -> PreparedDirectReport:
        from game_market_intel.api.bff_direct_research_runtime import (
            PreparedDirectReport,
        )

        if report_language is not None:
            # Save the chosen language with the original before independent translation.
            value = JointReportExport.model_validate_json(
                value.model_copy(
                    update={
                        "descriptor": value.descriptor.model_copy(
                            update={"report_language": report_language}
                        )
                    }
                ).model_dump_json(),
                strict=True,
            )
        result = JointResult(
            operation=value.descriptor.operation,
            rendered_markdown=value.markdown,
            json_export=value,
            run_metadata=joint_run_metadata(value),
        )
        save = AutomaticReportHistorySaveRequest(
            operation=result.operation,
            rendered_markdown=result.rendered_markdown,
            json_export=value,
            run_metadata=result.run_metadata,
            operation_metadata=JointOperationMetadata(
                run_id=run.run_id,
                manifest_id=run.manifest_id,
                scope_sha256=run.scope_sha256,
            ),
            regeneration_descriptor=value.descriptor,
        )
        prepare_automatic_report_publication(save)
        validate_capture_budgets(result, ())
        return PreparedDirectReport(result, save, ())
