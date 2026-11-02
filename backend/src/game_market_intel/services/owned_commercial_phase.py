"""Run either commercial phase from saved custody, then return its sealed result.

Ordinary supplier failures are retained by collection. Cancellation, changed
authority and uncertain accounting propagate. No model permit is acquired here;
the enclosing coordinator advances only after an exact durable seal is returned.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

import httpx
from pydantic import SecretStr

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    bind_gamalytic_comparisons,
)
from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.expired_commercial_input import (
    reconstruct_expired_commercial_scope,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticSourceWindowExpired,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.gamalytic_collection_accounting import (
    GamalyticCollectionUnitOfWork,
)
from game_market_intel.services.owned_gamalytic_phase import (
    collect_owned_gamalytic_phase,
)
from game_market_intel.services.owned_gamalytic_result import (
    publish_owned_gamalytic_result,
)
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository


class CommercialPhaseUnitOfWork(GamalyticCollectionUnitOfWork, Protocol):
    @property
    def strategy(self) -> PostgresqlStrategyRepository: ...
    def __enter__(self) -> CommercialPhaseUnitOfWork: ...


class OwnedCommercialPhase:
    def __init__(
        self,
        factory: Callable[[UUID], CommercialPhaseUnitOfWork],
        executor: ResearchReportSyncExecutor,
        gate: SourceAcquisitionGate,
        *,
        api_key: SecretStr | Callable[[], SecretStr],
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory, self._executor, self._gate = factory, executor, gate
        self._key, self._transport, self._clock = api_key, transport, clock

    async def execute(
        self,
        claim: ProductJobClaim,
        progress: ProductPhaseProgress,
        *,
        cancelled: Callable[[], bool],
        check: Callable[[], None],
    ) -> GamalyticPhaseResult:
        execution, checkpoint = progress.execution, progress.checkpoint
        phase = checkpoint.current
        worker = current_product_job_execution(claim.context.owner_user_id)
        if (
            (execution.version, claim.quote.version)
            not in {
                ("automatic-research-plan-v6", "product-job-quote-v3"),
                ("automatic-research-plan-v7", "product-job-quote-v4"),
            }
            or phase is None
            or phase.phase not in {"commercial_target", "commercial_comparisons"}
            or progress.released_worker is not None
        ):
            raise ResearchCostUnavailable()
        checkpoint.require_bound(
            claim.context, claim.quote, execution, progress.attempt
        )

        def owned() -> None:
            if (
                worker is None
                or worker.product != claim.context
                or worker.worker_id != claim.lease.worker_id
                or worker.fence != claim.lease.fence
                or worker.authorization != claim.authorization
                or current_product_job_execution(claim.context.owner_user_id) != worker
                or current_authorization() != claim.authorization
            ):
                raise SessionAuthorizationRequired()
            stamp = self._clock()
            if stamp >= claim.authorization.admission_deadline:
                raise SessionAuthorizationRequired()
            if (
                cancelled()
                or not phase.started_at <= stamp < checkpoint.execution_deadline
            ):
                raise ResearchCostUnavailable()
            check()

        def active() -> None:
            owned()
            if self._clock() >= phase.deadline_at:
                raise GamalyticSourceWindowExpired(
                    "The original commercial phase window expired."
                )

        def write_expiry(
            reconstructed: GamalyticPhaseBinding | None,
        ) -> GamalyticPhaseResult | None:
            owned()
            committing = False
            try:
                with self._factory(claim.context.owner_user_id) as work:
                    saved = (
                        work.gamalytic_collection.expire_phase(execution, phase)
                        if reconstructed is None
                        else work.gamalytic_collection.seal_unstarted(reconstructed)
                    )
                    if saved is None and reconstructed is None:
                        # Explicit absence, not a swallowed SQL or parse failure.
                        return None
                    if (
                        type(saved) is not GamalyticPhaseResult
                        or saved.binding.preview.phase != phase
                        or GamalyticPhaseBinding.bind(execution, saved.binding.preview)
                        != saved.binding
                        or saved.completed_at >= checkpoint.execution_deadline
                    ):
                        raise PersistenceConflictError()
                    owned()
                    committing = True
                    work.commit()
            except Exception:
                if committing:
                    raise ResearchCostUncertain() from None
                raise
            owned()
            return saved

        def expire() -> GamalyticPhaseResult:
            saved = write_expiry(None)
            if saved is not None:
                return saved
            owned()
            with self._factory(claim.context.owner_user_id) as work:
                raw, policy_bytes, stamp = work.gamalytic_collection.capture_expired(
                    execution, phase
                )
                if phase.phase == "commercial_comparisons":
                    news, news_policy, checkpoint_bytes, news_stamp = (
                        work.strategy.capture_automatic_news_phase(execution)
                    )
            # Reconstruction never holds the database locks or grants a call.
            fixed = AutomaticGamalyticTargetInput.capture(raw)
            if (
                fixed.execution != execution
                or fixed.attempt != progress.attempt
                or fixed.quote != claim.quote
                or fixed.checkpoint != checkpoint
                or fixed.stored != claim.stored
            ):
                raise PersistenceConflictError()
            if phase.phase == "commercial_comparisons":
                if (
                    news_policy != policy_bytes
                    or ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
                    != checkpoint
                    or news_stamp < stamp
                ):
                    raise PersistenceConflictError()
                raw, stamp = news, news_stamp
            owned()
            reconstructed = reconstruct_expired_commercial_scope(
                raw,
                execution,
                progress.attempt,
                checkpoint,
                claim.context,
                claim.quote,
                claim.stored,
                UniformResearchPolicy.model_validate_json(policy_bytes),
                authorization=claim.authorization,
                now=stamp,
            )
            saved = write_expiry(reconstructed)
            if saved is None:
                raise PersistenceConflictError()
            return saved

        owned()
        if self._clock() >= phase.deadline_at:
            # No credential lookup, new source claim or provider request. SQL
            # checks existing journals, or atomically seals untouched inventory.
            return await self._executor.run(expire)

        def capture() -> GamalyticPhaseBinding:
            active()
            if phase.phase == "commercial_target":
                with self._factory(claim.context.owner_user_id) as work:
                    raw, policy_bytes, stamp = work.gamalytic_collection.capture_target(
                        execution
                    )
                # Decode only after the read transaction has closed.
                target = AutomaticGamalyticTargetInput.capture(raw)
                if (
                    target.execution != execution
                    or target.attempt != progress.attempt
                    or target.quote != claim.quote
                    or target.checkpoint != checkpoint
                    or target.stored != claim.stored
                ):
                    raise PersistenceConflictError()
                preview = target.prepare(
                    claim.context,
                    UniformResearchPolicy.model_validate_json(policy_bytes),
                    authorization=claim.authorization,
                    now=stamp,
                )
                binding = GamalyticPhaseBinding.bind(execution, preview)
            else:
                with self._factory(claim.context.owner_user_id) as work:
                    raw, policy_bytes, checkpoint_bytes, stamp = (
                        work.strategy.capture_automatic_news_phase(execution)
                    )
                saved = AutomaticNewsInput.capture(raw)
                if (
                    saved.execution != execution
                    or saved.attempt != progress.attempt
                    or ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
                    != checkpoint
                ):
                    raise PersistenceConflictError()
                comparisons = bind_gamalytic_comparisons(
                    saved,
                    claim.context,
                    UniformResearchPolicy.model_validate_json(policy_bytes),
                    claim.quote,
                    checkpoint,
                    authorization=claim.authorization,
                    now=stamp,
                )
                binding = GamalyticPhaseBinding.bind(execution, comparisons)
            active()
            return binding

        def read_seal() -> GamalyticPhaseResult | None:
            active()
            committing = False
            try:
                with self._factory(claim.context.owner_user_id) as work:
                    # The strict reader needs an existing owned phase. Binding
                    # rechecks current custody; it reserves no supplier call and
                    # is idempotent for an already registered or sealed phase.
                    if work.gamalytic_collection.bind_phase(binding) != binding:
                        raise PersistenceConflictError()
                    saved = work.gamalytic_collection.read_phase_result(binding)
                    active()
                    committing = True
                    work.commit()
            except Exception:
                if committing:
                    raise ResearchCostUncertain() from None
                raise
            active()
            return saved

        try:
            active()
            binding = await self._executor.run(capture)
            result = await self._executor.run(read_seal)
            if result is None:
                # Terminal per-call journals can be sealed after takeover; an
                # ambiguous send/commit remains unknown and is never redispatched.
                collected = await collect_owned_gamalytic_phase(
                    self._factory,
                    self._executor,
                    binding,
                    self._gate,
                    api_key=self._key,
                    check=active,
                    transport=self._transport,
                    clock=self._clock,
                    recovered_before=claim.lease.claimed_at
                    if claim.lease.fence > 1
                    else None,
                )
                active()
                result = await publish_owned_gamalytic_result(
                    self._factory,
                    self._executor,
                    collected,
                    check=active,
                    clock=self._clock,
                )
            if type(result) is not GamalyticPhaseResult or result.binding != binding:
                raise PersistenceConflictError()
            active()
            return result
        except GamalyticSourceWindowExpired:
            # Only the original source clock may finish here. SQL independently
            # rechecks authority and journals; uncertain writes remain hard stops.
            return await self._executor.run(expire)
