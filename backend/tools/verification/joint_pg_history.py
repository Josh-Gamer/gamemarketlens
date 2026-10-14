"""Joint parent denials and shared last-slot races on independent PG connections."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from typing import Any

import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.joint_pg_admission import make_case
from tools.verification.offline_isolation import installed_offline_cli_guards
from tools.verification.opencritic_fixtures import KEY
from tools.verification.password_revalidation_joint import MockModel


def verify(admin: Any, runtime: Any, gates: list[str]) -> None:
    case = make_case(admin, runtime, 160, 15, 15 * 262144)
    other = make_case(admin, runtime, 161, 0, 0)
    history = OwnedAutomaticReportHistoryService(
        case.factory, clock=lambda: datetime.now(UTC)
    )

    async def candidate() -> AutomaticReportHistorySaveRequest:
        fixture, sdk = JointFixtures(), MockModel()
        costs = ResearchCostAdmission(case.factory)
        operation = costs.reserve(case.owner, current_cost_policy(synthetic=True).model)
        run = JointRun(
            case.owner,
            operation.operation_id,
            case.manifest.manifest_id,
            case.manifest.scope.sha256,
        )
        service = JointGameEvidenceService(
            JointSourceAdmission(case.factory),
            JointCollectorResources(
                ("opencritic",),
                critic_key=lambda: SecretStr(KEY),
                synthetic=True,
                transport_factory=fixture.transport,
            ),
        )
        try:
            result = await service.generate(
                run,
                case.manifest,
                {"opencritic": case.grant.grant_id},
                CostBoundOpenAIClient(sdk, costs, operation),
                operation.policy.model,
            )
            assert isinstance(result, JointReportExport)
            return AutomaticReportHistorySaveRequest(
                operation=result.descriptor.operation,
                rendered_markdown=result.markdown,
                json_export=result,
                run_metadata=joint_run_metadata(result),
                operation_metadata=JointOperationMetadata(
                    run_id=run.run_id,
                    manifest_id=run.manifest_id,
                    scope_sha256=run.scope_sha256,
                ),
                regeneration_descriptor=result.descriptor,
            )
        finally:
            costs.close(operation)
            sdk.close()

    with installed_offline_cli_guards(), authorization_scope(case.proof):
        requests = [asyncio.run(candidate()) for _ in range(5)]
        legacy = pg._publication_request(160)
        legacy_id = history.publish(case.owner, legacy).report.report_id
        root = history.publish(case.owner, requests[0]).report.report_id
        before = history.read(case.owner, root)
        for parent in ("report-ffffffffffff", legacy_id):
            invalid = requests[1].model_copy(
                update={
                    "lineage": AutomaticReportHistoryLineageRequest(
                        refinement_kind="rerun_same_scope",
                        parent_report_id=parent,
                    ),
                }
            )
            with pytest.raises(PersistenceConflictError):
                history.publish(case.owner, invalid)
        with authorization_scope(other.proof):
            with pytest.raises(PersistenceNotFoundError):
                history.read(other.owner, root)
            cross_owner = requests[1].model_copy(
                update={
                    "lineage": AutomaticReportHistoryLineageRequest(
                        refinement_kind="rerun_same_scope",
                        parent_report_id=root,
                    ),
                }
            )
            with pytest.raises(PersistenceConflictError):
                history.publish(other.owner, cross_owner)
        assert len(history.list(case.owner)) == 2
        assert history.read(case.owner, root) == before
        gates.append("joint_absent_other_owner_wrong_family_parent_denied_unchanged")
        print(gates[-1] + ": PASS", flush=True)
        for request in requests[1:3]:
            history.publish(case.owner, request)
        existing = {row.report_id for row in history.list(case.owner)}
        assert len(existing) == 4
        barrier = Barrier(2, timeout=5)

        def publish(request: AutomaticReportHistorySaveRequest) -> str:
            with authorization_scope(case.proof):
                barrier.wait()
                try:
                    return history.publish(case.owner, request).outcome
                except AutomaticReportCapacityFullError:
                    return "full"

        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs = [workers.submit(publish, request) for request in requests[3:]]
            results = [job.result(timeout=10) for job in jobs]
        assert sorted(results) == ["created", "full"]
        after = {row.report_id for row in history.list(case.owner)}
        assert len(after) == 5 and existing < after
        assert history.read(case.owner, root) == before
        gates.append("joint_and_legacy_shared_last_slot_observed_race_no_eviction")
        print(gates[-1] + ": PASS", flush=True)
