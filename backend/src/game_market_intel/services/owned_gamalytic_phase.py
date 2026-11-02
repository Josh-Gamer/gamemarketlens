"""Collect one owned commercial phase without a model permit or batch source lock.

Registration independently recaptures the saved plan and worker in PostgreSQL.
Each call reserves on demand. Ordinary failures preserve earlier projections and
allow later independent calls; ambiguous journals never authorize another send.
No runtime factory, checkpoint advancement or production activation occurs here.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

import httpx
from pydantic import SecretStr

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticSourceWindowExpired,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.gamalytic_collection import collect_gamalytic_detail
from game_market_intel.services.gamalytic_collection_accounting import (
    GamalyticCollectionUnitOfWork,
    reserve_gamalytic_collection,
)
from game_market_intel.services.gamalytic_source_turns import GamalyticSourceTurns
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate


async def collect_owned_gamalytic_phase(
    factory: Callable[[UUID], GamalyticCollectionUnitOfWork],
    executor: ResearchReportSyncExecutor,
    phase: GamalyticPhaseBinding,
    gate: SourceAcquisitionGate,
    *,
    api_key: SecretStr | Callable[[], SecretStr],
    check: Callable[[], None],
    transport: httpx.AsyncBaseTransport | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    recovered_before: datetime | None = None,
) -> GamalyticPhaseResult:
    phase = GamalyticPhaseBinding.model_validate_json(phase.model_dump_json())
    context = ProductExecutionContext(
        phase.owner_user_id, phase.attempt_id, phase.request_sha256
    )
    worker = current_product_job_execution(context.owner_user_id)
    if worker is None or worker.product != context or not gate.scheduled:
        raise SessionAuthorizationRequired()
    if recovered_before is not None and (
        worker.fence <= 1 or recovered_before > clock()
    ):
        raise SessionAuthorizationRequired()

    def active() -> None:
        if (
            current_product_job_execution(context.owner_user_id) != worker
            or current_authorization() != worker.authorization
        ):
            raise SessionAuthorizationRequired()
        check()
        window = phase.preview.phase
        if clock() < window.started_at:
            raise ResearchCostUnavailable()
        if clock() >= window.deadline_at:
            raise GamalyticSourceWindowExpired(
                "The original Gamalytic phase window expired."
            )

    def register() -> None:
        active()
        committing = False
        try:
            with (
                authorization_scope(worker.authorization),
                completion_scope(False),
                factory(context.owner_user_id) as uow,
            ):
                # Even a zero-call omission needs independent stored authority.
                if uow.gamalytic_collection.bind_phase(phase) != phase:
                    raise ResearchCostUnavailable()
                active()
                committing = True
                uow.commit()
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    active()
    await executor.run(register)
    records: list[GamalyticCollectionRecord] = []
    for call in phase.calls:
        active()
        accounting = await reserve_gamalytic_collection(
            factory, executor, phase, call.operation_id, check=active
        )
        state = accounting.receipt.state
        if state == "reserved":
            await collect_gamalytic_detail(
                accounting,
                turns=GamalyticSourceTurns(gate, call, clock=clock),
                api_key=api_key,
                transport=transport,
                utc_clock=clock,
            )
        elif state == "dispatched" and recovered_before is not None:
            # Only a previously owned, included-price dispatch can be omitted.
            # SQL independently checks this cutoff against the current claim.
            # Preserve the unknown receipt/quota; never replay or settle it here.
            if accounting.receipt.updated_at >= recovered_before:
                raise ResearchCostUncertain()
        elif state not in {"settled", "released"}:
            # A returned response may be a permission rejection. Do not turn
            # unknown commits or observed hard failures into ordinary gaps.
            raise ResearchCostUncertain()
        active()
        saved = accounting.journal
        if saved.binding != call or saved.receipt.state not in {
            "settled",
            "released",
            "dispatched",
        }:
            raise ResearchCostUncertain()
        records.append(saved)
    active()
    return GamalyticPhaseResult(
        version="gamalytic-phase-result-v2"
        if any(row.receipt.state == "dispatched" for row in records)
        else "gamalytic-phase-result-v1",
        binding=phase,
        records=tuple(records),
        completed_at=clock(),
    )
