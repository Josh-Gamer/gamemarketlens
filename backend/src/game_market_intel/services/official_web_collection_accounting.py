"""Owned, short-transaction accounting for one already-reserved web call.

This inactive adapter composes the HTTP collector with the atomic journal/day/
money repository. Fresh admission and restricted runtime SQL wiring remain owned
by the product phase; an in-memory binding is never a dispatch authorization.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebReleaseReason,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    WebFailure,
    WebObservation,
    WebSnapshot,
)
from game_market_intel.storage.postgresql.official_web_owned import (
    PostgresqlOfficialWebCollectionRepository,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)


class OfficialWebCollectionUnitOfWork(Protocol):
    @property
    def official_web_collection(self) -> PostgresqlOfficialWebCollectionRepository: ...
    def __enter__(self) -> OfficialWebCollectionUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


type CollectionAction = Literal["dispatch", "observe", "project", "fail", "release"]


class DurableOfficialWebCollection:
    """One original worker, serial transitions, no SQL transaction over HTTP.

    Initial reservation must already have an acknowledged owning commit. Product
    revision conflicts stop rather than silently rebasing another stage's result.
    Verified money/credit settlement uses its separate recovery owners after this
    collection; response usage never settles either ledger.

    The draining executor updates local custody after successful commit even if
    its caller is cancelled. Any ambiguous commit poisons this owner permanently:
    it cannot replay dispatch, free reservations or retry publication.
    """

    def __init__(
        self,
        factory: Callable[[UUID], OfficialWebCollectionUnitOfWork],
        executor: ResearchReportSyncExecutor,
        initial: WebProductCommit,
        *,
        check: Callable[[], None],
        clock: Callable[[], datetime],
    ) -> None:
        journal = OfficialWebCollectionRecord.model_validate_json(
            initial.journal.model_dump_json()
        )
        attempt = ProductAttempt.model_validate_json(initial.attempt.model_dump_json())
        if (
            journal.state != "reserved"
            or journal.revision != 1
            or type(initial.product_revision) is not int
            or not 2 <= initial.product_revision < 64
            or apply_official_web_journal(
                attempt,
                journal,
                policy_sha256=journal.binding.policy_sha256,
                now=journal.updated_at,
            )
            != attempt
        ):
            raise ResearchCostUnavailable()
        self._saved = WebProductCommit(journal, attempt, initial.product_revision)
        self._worker = current_product_job_execution(journal.binding.owner_user_id)
        self._factory, self._executor = factory, executor
        self._check, self._clock = check, clock
        self._lock = asyncio.Lock()
        self._uncertain = False
        self._require_worker()

    @property
    def journal(self) -> OfficialWebCollectionRecord:
        return self._saved.journal

    def _require_worker(self) -> None:
        binding = self.journal.binding
        worker = current_product_job_execution(binding.owner_user_id)
        if (
            worker is None
            or worker != self._worker
            or worker.product != binding.context
            or worker.worker_id != binding.worker_id
            or worker.fence != binding.fence
            or worker.authorization.session != binding.session_id
            or worker.authorization != current_authorization()
        ):
            raise SessionAuthorizationRequired()

    def require_current(self) -> None:
        if self._uncertain:
            raise ResearchCostUncertain()
        self._require_worker()
        if self._clock() >= self.journal.binding.deadline_at:
            raise OfficialWebExecutionExpired()
        self._check()

    async def _mutate(
        self,
        action: CollectionAction,
        transition: Callable[
            [OfficialWebCollectionRecord, datetime], OfficialWebCollectionRecord
        ],
        *,
        completing: bool,
    ) -> None:
        def write() -> None:
            if self._uncertain:
                raise ResearchCostUncertain()
            self._require_worker()
            if not completing:
                self.require_current()
            worker = self._worker
            assert worker is not None
            prior = self._saved
            journal = transition(prior.journal, self._clock())
            expected = WebProductCommit(
                journal,
                apply_official_web_journal(
                    prior.attempt,
                    journal,
                    policy_sha256=journal.binding.policy_sha256,
                    now=journal.updated_at,
                ),
                prior.product_revision + 1,
            )
            committing = False
            try:
                with (
                    authorization_scope(worker.authorization),
                    completion_scope(completing),
                    self._factory(journal.binding.owner_user_id) as uow,
                ):
                    received = uow.official_web_collection.write(
                        prior.attempt,
                        prior.product_revision,
                        journal,
                        action=action,
                        policy_sha256=journal.binding.policy_sha256,
                        now=journal.updated_at,
                    )
                    if received != expected:
                        raise ResearchCostUnavailable()
                    self._require_worker()
                    if not completing:
                        self.require_current()
                    committing = True
                    uow.commit()
                self._saved = received
            except Exception:
                if committing:
                    self._uncertain = True
                    raise ResearchCostUncertain() from None
                raise

        async with self._lock:
            await self._executor.run(operation=write)

    async def dispatch(self) -> None:
        await self._mutate(
            "dispatch", lambda prior, now: prior.dispatch(now), completing=False
        )

    async def observe(self, observation: WebObservation) -> None:
        await self._mutate(
            "observe",
            lambda prior, now: prior.observe(observation, now),
            completing=True,
        )

    async def project(self, snapshot: WebSnapshot) -> None:
        await self._mutate(
            "project", lambda prior, now: prior.project(snapshot, now), completing=False
        )

    async def fail(self, reason: WebFailure) -> None:
        await self._mutate(
            "fail", lambda prior, now: prior.fail(reason, now), completing=True
        )

    async def release(self, reason: WebReleaseReason) -> None:
        await self._mutate(
            "release", lambda prior, now: prior.release(reason, now), completing=True
        )
