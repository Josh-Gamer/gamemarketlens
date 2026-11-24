"""Owned official-web discovery/extraction inside the existing C source phase.

This collector preserves individual outcomes; it does not publish report evidence,
settle supplier usage or advance the C checkpoint. Reviewed publication must
recapture its saved journals and resolve unused/unknown source holds separately.
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import UUID

import httpx
from pydantic import SecretStr

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_official_web_extract import (
    prepare_official_web_extract,
)
from game_market_intel.research_reports.automatic_official_web_search import (
    prepare_official_web_search,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.official_web_accounting_handoff import (
    OwnedOfficialWebAccounting,
)
from game_market_intel.services.official_web_collection import collect_official_web
from game_market_intel.services.official_web_registration import (
    OfficialWebRegistrationUnitOfWork,
    register_official_web_collection,
)
from game_market_intel.services.official_web_source_turns import OfficialWebSourceTurns
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.official_web_projection import (
    WebExtractSnapshot,
    WebSearchSnapshot,
)
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository


class OfficialWebPhaseUnitOfWork(OfficialWebRegistrationUnitOfWork, Protocol):
    @property
    def strategy(self) -> PostgresqlStrategyRepository: ...
    def __enter__(self) -> OfficialWebPhaseUnitOfWork: ...


type WebPhaseOmission = Literal[
    "metadata_unavailable",
    "base_game_only",
    "no_eligible_official_host",
    "search_unavailable",
    "no_candidates",
    "page_permission_unavailable",
    "extraction_unavailable",
]


@dataclass(frozen=True, slots=True, repr=False)
class CollectedOfficialWeb:
    """Acknowledged local outcomes, not evidence or permission to resume work."""

    search: OfficialWebCollectionRecord | None
    extraction: OfficialWebCollectionRecord | None
    omission: WebPhaseOmission | None


class OwnedOfficialWebPhase:
    def __init__(
        self,
        factory: Callable[[UUID], OfficialWebPhaseUnitOfWork],
        executor: ResearchReportSyncExecutor,
        gate: SourceAcquisitionGate,
        *,
        api_key: Callable[[], SecretStr],
        transport: httpx.AsyncBaseTransport | None = None,
        accounting: OwnedOfficialWebAccounting | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not gate.scheduled:
            raise ResearchCostUnavailable()
        self._factory, self._executor, self._gate = factory, executor, gate
        self._api_key, self._transport, self._clock = api_key, transport, clock
        self._accounting = accounting

    async def execute(
        self,
        execution: AutomaticResearchPlan,
        quote: ProductJobQuote,
        *,
        cancelled: Callable[[], bool],
        check: Callable[[], None],
    ) -> CollectedOfficialWeb:
        context = ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        )
        worker = current_product_job_execution(context.owner_user_id)
        if worker is None or worker.product != context:
            raise SessionAuthorizationRequired()

        def active() -> None:
            if (
                current_product_job_execution(context.owner_user_id) != worker
                or current_authorization() != worker.authorization
            ):
                raise SessionAuthorizationRequired()
            if cancelled():
                raise ResearchCostUnavailable()
            check()

        def capture() -> tuple[
            AutomaticNewsInput, UniformResearchPolicy, ProductJobCheckpoint, datetime
        ]:
            active()
            with self._factory(context.owner_user_id) as uow:
                raw, policy_bytes, checkpoint_bytes, stamp = (
                    uow.strategy.capture_automatic_news_phase(execution)
                )
            # Parse after the read transaction closes. Registration independently
            # recaptures the same policy, saved root, checkpoint, lease and holds.
            before = AutomaticNewsInput.capture(raw)
            policy = UniformResearchPolicy.model_validate_json(policy_bytes)
            checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
            if before.execution != execution:
                raise ResearchCostUnavailable()
            active()
            return before, policy, checkpoint, stamp

        async def acquire(
            before: AutomaticNewsInput, binding: OfficialWebCollectionBinding
        ) -> OfficialWebCollectionRecord:
            accounting = await register_official_web_collection(
                self._factory,
                self._executor,
                before.attempt,
                binding,
                check=active,
                clock=self._clock,
            )
            await collect_official_web(
                accounting,
                turns=OfficialWebSourceTurns(self._gate, binding, clock=self._clock),
                api_key=self._api_key,
                transport=self._transport,
                utc_clock=self._clock,
            )
            journal = accounting.journal
            web_policy = execution.policy.official_web
            if (
                self._accounting is not None
                and journal.state == "finished"
                and web_policy is not None
                and web_policy.accounting_wait is None
            ):
                journal = await self._accounting.complete(journal, check=active)
            # The explicit waiting successor seals both one-shot collections
            # first. Its durable accounting owner claims a joint lookup later;
            # no Logs delay may consume the original extraction window.
            active()
            return journal

        before, policy, checkpoint, stamp = await self._executor.run(capture)
        discovery = prepare_official_web_search(
            before, context, policy, quote, checkpoint, worker, now=stamp
        )
        if discovery.selection is not None:
            gaps = Counter(gap.reason for gap in discovery.selection.verification_gaps)
            for reason, count in sorted(gaps.items()):
                logging.getLogger(__name__).info(
                    "Official site selection request=%s reason=%s declarations=%d",
                    context.attempt_id,
                    reason,
                    count,
                )
        if discovery.binding is None:
            assert discovery.omission is not None
            return CollectedOfficialWeb(None, None, discovery.omission)
        search = await acquire(before, discovery.binding)
        if search.snapshot is None:
            return CollectedOfficialWeb(search, None, "search_unavailable")
        if not isinstance(search.snapshot, WebSearchSnapshot):
            raise ResearchCostUnavailable()
        if not search.snapshot.candidates:
            return CollectedOfficialWeb(search, None, "no_candidates")

        # Preserve supplier order, at most three saved exact-host candidates.
        # Selection is discovery only; subject/date/authorship need later review.
        selected = tuple(page.ordinal for page in search.snapshot.candidates[:3])
        before, policy, checkpoint, stamp = await self._executor.run(capture)
        prepared = prepare_official_web_extract(
            before,
            context,
            policy,
            quote,
            checkpoint,
            worker,
            search,
            selected,
            now=stamp,
        )
        if prepared.binding is None:
            assert prepared.omission is not None
            return CollectedOfficialWeb(search, None, prepared.omission)
        extracted = await acquire(before, prepared.binding)
        snapshot = extracted.snapshot
        if snapshot is not None and not isinstance(snapshot, WebExtractSnapshot):
            raise ResearchCostUnavailable()
        usable = snapshot is not None and any(
            page.status == "extracted" for page in snapshot.pages
        )
        return CollectedOfficialWeb(
            search, extracted, None if usable else "extraction_unavailable"
        )
