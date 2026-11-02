"""Receipt custody, separate commits and original execution isolation; no HTTP."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID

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
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.official_web_money_settlement import (
    WebMoneyPosted,
    WebMoneyPostingPending,
    settle_official_web_money,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.official_web_money_repository import (
    WebMoneySnapshot,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_daily import product
    from test_official_web_projection import NOW
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_daily import product
    from tests.unit.test_official_web_projection import NOW


class Probe:
    def __init__(self) -> None:
        self.now = NOW + timedelta(seconds=2)
        self.journal = reserved().dispatch(NOW + timedelta(seconds=1))
        self.binding = self.journal.binding
        self.attempt = apply_official_web_journal(
            apply_official_web_journal(
                product(), reserved(), policy_sha256="3" * 64, now=NOW
            ),
            self.journal,
            policy_sha256="3" * 64,
            now=self.now,
        )
        self.revision = 3
        self.evidence = WebMoneyEvidence(
            binding_sha256=self.binding.sha256,
            evidence_sha256="a" * 64,
            actual_usd_nano=140,
            verified_at=self.now,
        )
        self.receipt: WebMoneyEvidence | None = None
        self.pending: WebMoneyEvidence | WebProductCommit | None = None
        self.transaction = 0
        self.active = False
        self.trace: list[tuple[int, str]] = []
        self.fail = ""
        self.ack_lost = False
        self.before_commit: Callable[[], None] = lambda: None
        self.unit = MagicMock()
        self.unit.__enter__.side_effect = self.enter
        self.unit.__exit__.side_effect = self.leave
        self.unit.commit.side_effect = self.commit
        self.unit.official_web_money.retain.side_effect = self.retain
        self.unit.official_web_money.read.side_effect = self.read
        self.unit.official_web_products.write.side_effect = self.write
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

    def scope(self) -> AbstractContextManager[ProductJobExecution]:
        return product_job_execution_scope(self.lease, self.authorization, now=NOW)

    async def settle(self) -> WebMoneyPosted:
        return await settle_official_web_money(
            self.factory,
            self.executor,
            self.binding,
            self.evidence,
            clock=lambda: self.now,
        )

    def enter(self) -> Any:
        assert not self.active and completing_only()
        self.active = True
        self.transaction += 1
        self.pending = None
        self.trace.append((self.transaction, "enter"))
        return self.unit

    def leave(self, *_args: object) -> bool:
        self.pending = None
        self.active = False
        self.trace.append((self.transaction, "exit"))
        return False

    def retain(self, binding: Any, evidence: WebMoneyEvidence) -> WebMoneyEvidence:
        assert self.active and binding == self.binding and evidence == self.evidence
        self.trace.append((self.transaction, "retain"))
        if self.receipt not in (None, evidence):
            raise ValueError("Synthetic receipt conflict")
        self.pending = evidence
        return evidence

    def read(self, binding: Any) -> WebMoneySnapshot:
        assert self.active and binding == self.binding
        self.trace.append((self.transaction, "read"))
        if self.receipt is None or self.fail == "readback" and self.transaction == 3:
            raise ValueError("Synthetic unavailable receipt")
        return WebMoneySnapshot(self.journal, self.attempt, self.revision, self.receipt)

    def write(self, attempt: Any, revision: int, journal: Any, **options: Any) -> Any:
        assert self.active and self.receipt == self.evidence
        assert attempt == self.attempt and revision == self.revision
        assert options["action"] == "money"
        self.trace.append((self.transaction, "write"))
        if self.fail == "posting":
            raise ValueError("Synthetic finite ledger refusal")
        after = apply_official_web_journal(
            attempt, journal, policy_sha256=options["policy_sha256"], now=self.now
        )
        self.pending = WebProductCommit(journal, after, revision + 1)
        return self.pending

    def commit(self) -> None:
        assert self.active
        phase = "receipt" if isinstance(self.pending, WebMoneyEvidence) else "posting"
        self.before_commit()
        self.trace.append((self.transaction, "commit-" + phase))
        fails = self.fail == phase + "-commit"
        if not fails or self.ack_lost:
            if isinstance(self.pending, WebMoneyEvidence):
                self.receipt = self.pending
            elif isinstance(self.pending, WebProductCommit):
                self.journal = self.pending.journal
                self.attempt = self.pending.attempt
                self.revision = self.pending.product_revision
        if fails:
            raise RuntimeError("Synthetic commit acknowledgement failure")


def test_receipt_commit_precedes_post_and_fresh_readback() -> None:
    probe = Probe()
    with probe.scope():
        result = asyncio.run(probe.settle())
        repeated = asyncio.run(probe.settle())
    assert result.snapshot.posted and repeated.snapshot == result.snapshot
    assert not result.reconciled_after_error and not repeated.reconciled_after_error
    assert probe.attempt.dispatched and probe.attempt.spent_units == 140
    assert probe.attempt.result is None
    assert [step for step in probe.trace if step[1] == "write"] == [(2, "write")]
    assert (1, "commit-receipt") in probe.trace and (2, "commit-posting") in probe.trace
    assert (3, "read") in probe.trace and not probe.active


@pytest.mark.parametrize("failure", ["posting", "posting-commit"])
def test_posting_refusal_preserves_verified_receipt_and_original_hold(
    failure: str,
) -> None:
    probe = Probe()
    before = probe.attempt
    probe.fail = failure
    with probe.scope(), pytest.raises(WebMoneyPostingPending) as caught:
        asyncio.run(probe.settle())
    assert caught.value.snapshot.evidence == probe.evidence
    assert not caught.value.snapshot.posted
    assert probe.receipt == probe.evidence and probe.attempt == before
    assert probe.journal.money is None and probe.revision == 3
    assert len([s for _, s in probe.trace if s == "write"]) == 1
    probe.fail = ""
    with probe.scope():
        assert asyncio.run(probe.settle()).snapshot.posted
    assert probe.revision == 4 and probe.attempt.spent_units == 140


@pytest.mark.parametrize("phase", ["receipt", "posting"])
@pytest.mark.parametrize("ack_lost", [False, True])
def test_commit_uncertainty_gets_read_only_reconciliation(
    phase: str, ack_lost: bool
) -> None:
    probe = Probe()
    probe.fail, probe.ack_lost = phase + "-commit", ack_lost
    with probe.scope():
        if phase == "posting" and ack_lost:
            result = asyncio.run(probe.settle())
            assert result.snapshot.posted and result.reconciled_after_error
        else:
            error = (
                ResearchCostUncertain
                if phase == "receipt" and not ack_lost
                else WebMoneyPostingPending
            )
            with pytest.raises(error):
                asyncio.run(probe.settle())
    writes = [s for _, s in probe.trace if s == "write"]
    assert len(writes) == (phase == "posting")
    assert not probe.active


def test_unavailable_readback_never_claims_success() -> None:
    probe = Probe()
    probe.fail = "readback"
    with probe.scope(), pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.settle())
    assert probe.journal.money == probe.evidence and probe.receipt == probe.evidence
    assert probe.attempt.spent_units == 140


@pytest.mark.parametrize(
    "changed", ["missing", "worker", "fence", "request", "session"]
)
def test_other_execution_cannot_settle_this_call(changed: str) -> None:
    probe = Probe()
    if changed == "missing":
        with pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.settle())
    else:
        field = {"worker": "worker_id", "fence": "fence", "request": "request_sha256"}
        if changed == "session":
            probe.authorization = BusinessSessionAuthorization(
                probe.binding.owner_user_id,
                UUID(int=999),
                b"x" * 32,
                probe.binding.deadline_at,
            )
        else:
            value: object = (
                2
                if changed == "fence"
                else ("f" * 64 if changed == "request" else UUID(int=999))
            )
            probe.lease = ProductJobLease.model_validate(
                {**probe.lease.model_dump(), field[changed]: value}
            )
        with probe.scope(), pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.settle())
    probe.factory.assert_not_called()


def test_late_known_cost_does_not_extend_execution_or_count_success() -> None:
    probe = Probe()
    deadline = probe.attempt.expires_at
    probe.now = deadline + timedelta(seconds=1)
    with probe.scope():
        result = asyncio.run(probe.settle())
    assert result.snapshot.posted
    assert result.snapshot.attempt.expires_at == deadline
    assert result.snapshot.attempt.result is None


def test_cancelled_caller_drains_commit_and_keeps_accounting() -> None:
    probe = Probe()
    entered, release = Event(), Event()
    probe.executor = BffWorkerExecutor()

    def pause() -> None:
        if probe.transaction == 1:
            entered.set()
            assert release.wait(5)

    probe.before_commit = pause

    async def run() -> None:
        with probe.scope():
            task = asyncio.create_task(probe.settle())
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
        assert not probe.active
        assert probe.receipt == probe.evidence and probe.journal.money == probe.evidence
        assert probe.attempt.spent_units == 140

    asyncio.run(run())
