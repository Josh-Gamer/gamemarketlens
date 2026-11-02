"""Bound credit commit/readback, original authority, cancellation and USD isolation."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.official_web_credit_settlement import (
    WebCreditPosted,
    WebCreditPostingPending,
    settle_official_web_credits,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_daily import product
    from test_official_web_money_settlement import Probe as MoneyProbe
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import journal, log_row, logs, verify
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_daily import product
    from tests.unit.test_official_web_money_settlement import Probe as MoneyProbe
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import (
        journal,
        log_row,
        logs,
        verify,
    )


class Probe(MoneyProbe):
    def __init__(self) -> None:
        super().__init__()
        self.journal = journal()
        self.verification = verify(self.journal, logs())
        value = reserved()
        assert self.journal.observation is not None
        rows = [
            value,
            value.dispatch(NOW),
            value.dispatch(NOW).observe(
                self.journal.observation, NOW + timedelta(seconds=2)
            ),
            self.journal,
        ]
        self.attempt = product()
        for row in rows:
            self.attempt = apply_official_web_journal(
                self.attempt,
                row,
                policy_sha256=self.binding.policy_sha256,
                now=row.updated_at,
            )
        self.revision = 5
        self.now = NOW + timedelta(seconds=4)
        self.pending_credit: WebProductCommit | None = None
        self.writes = 0
        self.before_write: Callable[[], None] = lambda: None
        self.unit = MagicMock()
        self.unit.__enter__.side_effect = self.enter
        self.unit.__exit__.side_effect = self.leave
        self.unit.commit.side_effect = self.credit_commit
        self.unit.official_web_credits.read.side_effect = self.credit_read
        self.unit.official_web_credits.write.side_effect = self.credit_write
        self.factory = Mock(return_value=self.unit)

    async def credit_settle(self) -> WebCreditPosted:
        return await settle_official_web_credits(
            self.factory,
            self.executor,
            self.binding,
            self.verification,
            clock=lambda: self.now,
        )

    def credit_read(self, binding: Any) -> WebProductCommit:
        assert self.active and completing_only() and binding == self.binding
        if self.fail == "readback" and self.transaction == 2:
            raise ValueError("Synthetic readback unavailable")
        return WebProductCommit(self.journal, self.attempt, self.revision)

    def credit_write(
        self, attempt: Any, revision: int, journal: Any, **options: Any
    ) -> Any:
        assert self.active and attempt == self.attempt and revision == self.revision
        assert options["action"] == "credits"
        self.writes += 1
        self.before_write()
        if self.fail == "write":
            raise ValueError("Synthetic write refused")
        after = apply_official_web_journal(
            attempt,
            journal,
            policy_sha256=options["policy_sha256"],
            now=self.now,
        )
        self.pending_credit = WebProductCommit(journal, after, revision + 1)
        return self.pending_credit

    def credit_commit(self) -> None:
        assert self.active and self.pending_credit is not None
        if self.fail == "rollback":
            self.pending_credit = None
            raise ValueError("Synthetic commit refused")
        saved = self.pending_credit
        self.journal, self.attempt, self.revision = (
            saved.journal,
            saved.attempt,
            saved.product_revision,
        )
        self.pending_credit = None
        if self.fail == "ack":
            raise ValueError("Synthetic commit acknowledgement lost")


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("delayed_log", [False, True])
def test_credit_completion_preserves_unknown_money_content_and_product(
    late: bool,
    delayed_log: bool,
) -> None:
    probe = Probe()
    original = probe.journal
    if delayed_log:
        probe.now = NOW + timedelta(seconds=66)
        probe.verification = verify(
            original,
            logs([log_row(timestamp=(probe.now - timedelta(seconds=1)).isoformat())]),
            at=probe.now,
        )
    if late:
        probe.now = probe.binding.deadline_at + timedelta(days=1)
    with probe.scope():
        result = asyncio.run(probe.credit_settle())
        replay = asyncio.run(probe.credit_settle())
    assert result.snapshot == replay.snapshot
    assert probe.writes == 1 and probe.revision == 6
    assert probe.journal.credits == probe.verification.evidence
    assert probe.journal.held_credits == 0
    assert probe.journal.money is None and probe.journal.held_usd_nano == 100
    assert (
        probe.journal.snapshot == original.snapshot
        and probe.journal.failure == original.failure
    )
    assert probe.attempt.attempt_id == original.binding.attempt_id
    assert not probe.attempt.successful_report
    assert probe.attempt.spent_units == 0
    assert not result.reconciled_after_error


@pytest.mark.parametrize("fault", ["write", "rollback", "ack", "readback"])
def test_commit_failure_has_one_write_and_independent_readback(fault: str) -> None:
    probe = Probe()
    before = canonical(probe.journal)
    probe.fail = fault
    with probe.scope():
        if fault in {"write", "rollback"}:
            with pytest.raises(WebCreditPostingPending) as error:
                asyncio.run(probe.credit_settle())
            assert canonical(error.value.snapshot.journal) == before
        elif fault == "readback":
            with pytest.raises(ResearchCostUncertain):
                asyncio.run(probe.credit_settle())
        else:
            result = asyncio.run(probe.credit_settle())
            assert result.reconciled_after_error
            assert result.snapshot.journal.credits == probe.verification.evidence
    assert probe.writes == 1 and probe.transaction == 2
    assert probe.journal.money is None and probe.journal.held_usd_nano == 100


@pytest.mark.parametrize(
    "field,value",
    [
        ("binding_sha256", "a" * 64),
        ("account_sha256", "b" * 64),
        ("source_response_sha256", "c" * 64),
        ("supplier_request_id", "other"),
        ("endpoint", "extract"),
        ("depth", "advanced"),
        ("logged_at", NOW - timedelta(seconds=1)),
    ],
)
def test_substituted_verified_receipt_cannot_change_a_record(
    field: str, value: object
) -> None:
    probe = Probe()
    receipt = probe.verification.receipt.model_copy(update={field: value})
    probe.verification = replace(probe.verification, receipt=receipt)
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.credit_settle())
    assert probe.writes == 0 and probe.journal.credits is None


def test_missing_original_worker_or_different_fence_has_no_database_access() -> None:
    probe = Probe()
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(probe.credit_settle())
    probe.factory.assert_not_called()
    probe.lease = probe.lease.model_copy(update={"fence": probe.lease.fence + 1})
    with probe.scope(), pytest.raises(SessionAuthorizationRequired):
        asyncio.run(probe.credit_settle())
    probe.factory.assert_not_called()


def test_cancellation_drains_one_committed_write_without_replay() -> None:
    async def scenario() -> None:
        probe = Probe()
        started, release = Event(), Event()
        probe.executor = BffWorkerExecutor()

        def pending() -> None:
            started.set()
            assert release.wait(3)

        probe.before_write = pending
        with probe.scope():
            task = asyncio.create_task(probe.credit_settle())
            assert await asyncio.to_thread(started.wait, 3)
            task.cancel()
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert probe.journal.credits == probe.verification.evidence
            await probe.credit_settle()
        assert probe.writes == 1 and probe.journal.money is None

    asyncio.run(scenario())
