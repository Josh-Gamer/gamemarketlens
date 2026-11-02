"""Mock transport and transactional fault injection through the real collector.

The product projections and worker executor are real; SQL authority is separately
tested by the native verifier. This fixture is not runtime admission evidence.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import datetime, timedelta
from threading import Event
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID

import httpx
import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.product_job_execution import (
    ProductJobExecution,
    product_job_execution_scope,
)
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.official_web_collection import collect_official_web
from game_market_intel.services.official_web_collection_accounting import (
    DurableOfficialWebCollection,
)
from game_market_intel.services.official_web_money_settlement import (
    WebMoneyPostingPending,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.source_scheduling import SourceWaitRejected
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    WebObservation,
    WebSnapshot,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_official_web_collection import Probe as HttpProbe
    from test_official_web_daily import product
    from test_official_web_money_settlement import Probe as MoneyProbe
    from test_official_web_projection import NOW, discovery
else:
    from tests.unit.test_official_web_collection import Probe as HttpProbe
    from tests.unit.test_official_web_daily import product
    from tests.unit.test_official_web_money_settlement import Probe as MoneyProbe
    from tests.unit.test_official_web_projection import NOW, discovery


class Probe(HttpProbe):
    def __init__(self) -> None:
        super().__init__()
        self.attempt = apply_official_web_journal(
            product(), self.journal, policy_sha256=self.binding.policy_sha256, now=NOW
        )
        self.revision = 2
        self.active = False
        self.pending: WebProductCommit | None = None
        self.action = ""
        self.fail_commit = ""
        self.commit_applies = False
        self.before_commit: Callable[[], None] = lambda: None
        self.after_write: Callable[[], None] = lambda: None
        self.trace: list[tuple[str, bool]] = []
        self.unit = MagicMock()
        self.unit.__enter__.side_effect = self.enter
        self.unit.__exit__.side_effect = self.leave
        self.unit.official_web_collection.write.side_effect = self.write
        self.unit.commit.side_effect = self.commit
        self.factory = Mock(return_value=self.unit)
        self.executor: ResearchReportSyncExecutor = InlineResearchReportExecutor()
        self.authorization = BusinessSessionAuthorization(
            self.binding.owner_user_id,
            self.binding.session_id,
            b"x" * 32,
            self.binding.deadline_at,
        )
        self.lease = ProductJobLease(
            owner_user_id=self.binding.owner_user_id,
            request_id=self.binding.attempt_id,
            request_sha256=self.binding.request_sha256,
            worker_id=self.binding.worker_id,
            fence=self.binding.fence,
            claimed_at=NOW,
            expires_at=self.binding.deadline_at,
        )

    def now(self) -> datetime:
        return NOW + timedelta(seconds=self.seconds)

    def scope(self) -> AbstractContextManager[ProductJobExecution]:
        return product_job_execution_scope(self.lease, self.authorization, now=NOW)

    def owner(self) -> DurableOfficialWebCollection:
        return DurableOfficialWebCollection(
            self.factory,
            self.executor,
            WebProductCommit(self.journal, self.attempt, self.revision),
            check=self.require_current,
            clock=self.now,
        )

    def enter(self) -> Any:
        assert not self.active
        self.active = True
        self.pending = None
        return self.unit

    def leave(self, *_args: object) -> bool:
        self.active = False
        self.pending = None
        return False

    def write(self, attempt: Any, revision: int, journal: Any, **options: Any) -> Any:
        assert self.active
        if attempt != self.attempt or revision != self.revision:
            raise ResearchCostUnavailable()
        self.action = options["action"]
        self.trace.append((self.action, completing_only()))
        after = apply_official_web_journal(
            attempt, journal, policy_sha256=options["policy_sha256"], now=self.now()
        )
        self.pending = WebProductCommit(journal, after, revision + 1)
        self.after_write()
        return self.pending

    def commit(self) -> None:
        assert self.active and self.pending is not None
        self.before_commit()
        fails = self.action == self.fail_commit
        if not fails or self.commit_applies:
            self.journal = self.pending.journal
            self.attempt = self.pending.attempt
            self.revision = self.pending.product_revision
        if fails:
            raise RuntimeError("Synthetic commit acknowledgement failure")

    async def handle(self, request: httpx.Request) -> httpx.Response:
        assert not self.active
        return await super().handle(request)

    async def run(self, owner: DurableOfficialWebCollection) -> WebSnapshot | None:
        return await collect_official_web(
            owner,
            turns=self,
            api_key=self.key,
            transport=httpx.MockTransport(self.handle),
            utc_clock=self.now,
            monotonic=lambda: self.seconds,
        )


def test_collector_commits_before_http_and_releases_sql_between_transitions() -> None:
    probe = Probe()
    with probe.scope():
        owner = probe.owner()
        result = asyncio.run(probe.run(owner))
        with pytest.raises(ResearchCostUnavailable):
            asyncio.run(probe.run(owner))
    assert result is not None and probe.journal.snapshot == result
    assert owner.journal == probe.journal and probe.revision == 5
    assert probe.trace == [("dispatch", False), ("observe", True), ("project", False)]
    assert probe.events.count("http") == 1 and not probe.active
    assert probe.attempt.dispatched and probe.attempt.result is None
    assert probe.attempt.spent_units == 0 and probe.journal.actual_usd_nano is None
    assert probe.journal.held_usd_nano == 100 and probe.journal.held_credits == 1


@pytest.mark.parametrize(
    "action", ["dispatch", "observe", "project", "fail", "release"]
)
@pytest.mark.parametrize("committed", [False, True])
def test_ambiguous_commit_never_retries_releases_or_sends_after_unknown_dispatch(
    action: str, committed: bool
) -> None:
    probe = Probe()
    probe.fail_commit, probe.commit_applies = action, committed
    if action == "fail":
        probe.status = 502
    if action == "release":
        probe.queue_error = SourceWaitRejected("source_queue_full")
    with probe.scope():
        owner = probe.owner()
        with pytest.raises(ResearchCostUncertain):
            asyncio.run(probe.run(owner))
        before = (probe.revision, len(probe.trace))
        with pytest.raises(ResearchCostUncertain):
            owner.require_current()
        with pytest.raises(ResearchCostUncertain):
            asyncio.run(owner.release("cancelled_before_dispatch"))
        with pytest.raises(ResearchCostUncertain):
            asyncio.run(owner.dispatch())
    assert (probe.revision, len(probe.trace)) == before
    assert probe.events.count("http") == (0 if action in {"dispatch", "release"} else 1)
    assert not probe.active and probe.attempt.result is None
    if not (action == "release" and committed):
        assert probe.journal.held_usd_nano == 100
        assert probe.journal.actual_usd_nano is None


def test_revoked_authority_before_commit_rolls_back_without_http() -> None:
    probe = Probe()
    probe.after_write = lambda: setattr(probe, "revoked", True)
    with probe.scope():
        owner = probe.owner()
        before = owner.journal
        with pytest.raises(PermissionError):
            asyncio.run(probe.run(owner))
    assert owner.journal == probe.journal == before
    assert probe.revision == 2 and "http" not in probe.events and not probe.active
    probe.unit.commit.assert_not_called()


def test_product_revision_conflict_is_not_silently_rebased() -> None:
    probe = Probe()
    with probe.scope():
        owner = probe.owner()
        probe.revision += 1
        with pytest.raises(ResearchCostUnavailable):
            asyncio.run(probe.run(owner))
    assert probe.journal.state == "reserved" and "http" not in probe.events
    probe.unit.commit.assert_not_called()


@pytest.mark.parametrize("change", ["worker", "fence", "session", "digest"])
def test_different_execution_cannot_complete_or_dispatch(change: str) -> None:
    probe = Probe()
    with probe.scope():
        owner = probe.owner()
        asyncio.run(owner.dispatch())
    if change == "worker":
        probe.lease = probe.lease.model_copy(update={"worker_id": UUID(int=99)})
    elif change == "fence":
        probe.lease = probe.lease.model_copy(update={"fence": probe.lease.fence + 1})
    elif change == "session":
        probe.authorization = replace(probe.authorization, session=UUID(int=99))
    else:
        probe.authorization = replace(probe.authorization, credential_digest=b"y" * 32)
    with probe.scope(), pytest.raises(SessionAuthorizationRequired):
        asyncio.run(owner.fail("web_timeout"))
    assert probe.revision == 3 and probe.journal.state == "dispatched"


def test_late_observation_preserves_unknown_cost_without_new_publication() -> None:
    probe = Probe()
    observation = WebObservation(
        status_code=200, received_bytes=10, body_complete=False, elapsed_ms=30000
    )
    with probe.scope():
        owner = probe.owner()
        asyncio.run(owner.dispatch())
        probe.seconds = (probe.binding.deadline_at - NOW).total_seconds() + 1
        probe.revoked = True
        asyncio.run(owner.observe(observation))
        with pytest.raises(OfficialWebExecutionExpired):
            asyncio.run(owner.project(discovery()))
        asyncio.run(owner.fail("web_timeout"))
    assert owner.journal == probe.journal and probe.journal.observation == observation
    assert probe.journal.snapshot is None and probe.journal.failure == "web_timeout"
    assert probe.journal.money is None and probe.journal.held_usd_nano == 100
    assert probe.attempt.result is None and probe.attempt.expires_at > NOW
    assert probe.trace == [("dispatch", False), ("observe", True), ("fail", True)]


def test_only_known_unsent_call_can_release_after_expiry() -> None:
    probe = Probe()
    with probe.scope():
        owner = probe.owner()
        probe.seconds = (probe.binding.deadline_at - NOW).total_seconds() + 1
        probe.revoked = True
        asyncio.run(owner.release("cancelled_before_dispatch"))
    assert probe.journal.state == "released" and probe.journal.actual_usd_nano == 0
    assert not probe.attempt.dispatched and probe.attempt.result is None
    assert probe.trace == [("release", True)] and "http" not in probe.events


def test_parallel_dispatch_attempts_cannot_duplicate_the_send_permit() -> None:
    probe = Probe()

    async def run() -> None:
        with probe.scope():
            owner = probe.owner()
            results = await asyncio.gather(
                owner.dispatch(), owner.dispatch(), return_exceptions=True
            )
            assert results[0] is None and isinstance(results[1], ValueError)

    asyncio.run(run())
    assert probe.trace == [("dispatch", False)] and probe.revision == 3


@pytest.mark.parametrize("phase", ["dispatch", "observe", "project"])
def test_cancellation_drains_commit_and_preserves_custody(phase: str) -> None:
    probe = Probe()
    probe.executor = BffWorkerExecutor()
    entered, release = Event(), Event()

    def pause() -> None:
        if probe.action == phase:
            entered.set()
            assert release.wait(5)

    probe.before_commit = pause

    async def run() -> None:
        with probe.scope():
            owner = probe.owner()
            task = asyncio.create_task(probe.run(owner))
            try:
                for _ in range(100):
                    if entered.is_set():
                        break
                    await asyncio.sleep(0.01)
                assert entered.is_set()
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert owner.journal == probe.journal
            expected = {
                "dispatch": "dispatched",
                "observe": "returned",
                "project": "finished",
            }
            assert owner.journal.state == expected[phase]
            with pytest.raises(ValueError):
                await owner.release("cancelled_before_dispatch")
        assert not probe.active
        assert probe.events.count("http") == (0 if phase == "dispatch" else 1)
        assert probe.journal.held_usd_nano == 100 and probe.journal.money is None

    asyncio.run(run())


def test_collected_content_survives_failed_cost_post_with_verified_receipt() -> None:
    probe = Probe()
    with probe.scope():
        owner = probe.owner()
        snapshot = asyncio.run(probe.run(owner))
    assert snapshot is not None
    money = MoneyProbe()
    money.journal, money.attempt = probe.journal, probe.attempt
    money.revision = probe.revision
    money.fail = "posting"
    with money.scope(), pytest.raises(WebMoneyPostingPending) as caught:
        asyncio.run(money.settle())
    saved = caught.value.snapshot
    assert saved.journal.snapshot == snapshot and saved.journal.money is None
    assert saved.evidence == money.evidence and money.receipt == money.evidence
    assert saved.journal.held_usd_nano == 100 and saved.attempt.result is None
    assert saved.journal.actual_usd_nano is None and not saved.posted
    assert probe.events.count("http") == 1
    # A separate read/settlement owner may finish the known fee without collection.
    money.fail = ""
    with money.scope():
        result = asyncio.run(money.settle())
    assert result.snapshot.posted and result.snapshot.journal.snapshot == snapshot
    assert result.snapshot.journal.money == money.evidence
    assert result.snapshot.attempt.spent_units == 140
    assert result.snapshot.attempt.result is None and probe.events.count("http") == 1


def test_only_registered_unsent_call_can_construct_a_sender() -> None:
    probe = Probe()
    with probe.scope():
        initial = WebProductCommit(probe.journal, product(), 2)
        with pytest.raises(ResearchCostUnavailable):
            DurableOfficialWebCollection(
                probe.factory,
                probe.executor,
                initial,
                check=probe.require_current,
                clock=probe.now,
            )
        probe.journal = probe.journal.dispatch(NOW)
        with pytest.raises(ResearchCostUnavailable):
            probe.owner()
    probe.factory.assert_not_called()
