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
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.research_reports.joint_configuration import JointConfiguration
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import JointOperationMetadata
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.joint_game_evidence import (
    JointGameEvidenceService,
    JointInsufficientResult,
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

    async def identity(self, owner: UUID) -> JointIdentityData:
        from game_market_intel.services.selected_igdb_research_report import (
            SelectedIgdbResearchReportRequest,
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
        return JointIdentityData(
            selection=SelectedIgdbResearchReportRequest(
                igdb_id=int(selected.canonical_source_id),
                selected_title=selected.title,
                research_object_revision=selected.revision,
            ),
            requested_streams=config.scope.requested_streams,
            verified_at=registry.manifest.verified_at,
            expires_at=registry.manifest.expires_at,
        )

    async def prepare(
        self,
        operation: ResearchCostOperation,
        client: OpenAIClient,
        model: str,
    ) -> PreparedDirectReport | JointInsufficientData:
        from game_market_intel.api.bff_direct_research_runtime import (
            PreparedDirectReport,
        )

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
        )
        if isinstance(value, JointInsufficientResult):
            return JointInsufficientData(outcomes=value.outcomes)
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
