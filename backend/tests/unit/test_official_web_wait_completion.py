"""Delayed receipts keep fee ownership without recreating the old execution scope."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from threading import Event
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_accounting_wait import (
    prepare_event_accounting_wait,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.official_web_budget_completion import (
    WebBudgetPostingPending,
)
from game_market_intel.services.official_web_credit_settlement import (
    WebCreditPostingPending,
)
from game_market_intel.services.official_web_wait_completion import (
    WebWaitReceiptPosted,
    complete_wait_web_receipt,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    WebBudgetSnapshot,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_event_accounting_wait import probe
    from test_event_model_input import acquire, prepared
    from test_official_web_reconciliation import log_row, logs, verify
else:
    from tests.unit.test_event_accounting_wait import probe
    from tests.unit.test_event_model_input import acquire, prepared
    from tests.unit.test_official_web_reconciliation import log_row, logs, verify


class Store:
    def __init__(self, *, credits: int = 1) -> None:
        source = probe(assessed_budget=True)
        value = prepared(source, acquire(source))
        wait = prepare_event_accounting_wait(
            source.captured, source.quote, source.checkpoint, value, now=source.now()
        )
        assert wait is not None
        data = wait.model_dump()
        data["lookups"] = (
            {
                "ordinal": 1,
                "lookup_id": UUID(int=951),
                "worker_id": UUID(int=952),
                "claimed_at": source.now(),
                "lease_expires_at": source.now() + timedelta(seconds=120),
            },
        )
        self.claim = WebAccountingClaim.model_validate(
            {"wait": data, "journals": value.web}
        )
        self.attempt, self.revision = source.attempt, source.revision
        self.rows = {row.binding.operation_id: row for row in value.web}
        self.journal = value.web[0]
        self.operation = self.journal.binding.operation_id
        self.now = source.now() + timedelta(seconds=1)
        self.verification = self.verified(self.journal, credits)
        self.actions: list[str] = []
        self.reads = 0
        self.fault = ""
        self.failed_action = "credits"
        self.pending_money = False
        self.before_post: Callable[[], None] = lambda: None
        self.executor: ResearchReportSyncExecutor = InlineResearchReportExecutor()

    def verified(
        self, journal: OfficialWebCollectionRecord, credits: int = 1
    ) -> WebCreditVerification:
        assert isinstance(journal.observation, WebResponseObservation)
        return verify(
            journal,
            logs(
                [
                    log_row(
                        request_id=journal.observation.receipt.request_id,
                        endpoint="search"
                        if isinstance(journal.binding.request, OfficialWebSearch)
                        else "extract",
                        credits=credits,
                        timestamp=journal.completed_at.isoformat()
                        if journal.completed_at
                        else "",
                    )
                ]
            ),
            account=journal.binding.supplier_quote.account_sha256,
            at=self.now,
        )

    def read(self, claim: WebAccountingClaim, operation: UUID) -> WebBudgetSnapshot:
        assert claim == self.claim
        assert current_authorization() is None
        assert current_product_job_execution(claim.wait.owner_user_id) is None
        self.reads += 1
        if self.fault == "readback" and self.failed_action in self.actions:
            raise RuntimeError("Synthetic unavailable readback")
        return WebBudgetSnapshot(
            WebProductCommit(self.rows[operation], self.attempt, self.revision),
            self.pending_money,
        )

    def post(
        self,
        claim: WebAccountingClaim,
        before: WebProductCommit,
        journal: OfficialWebCollectionRecord,
        *,
        action: Literal["credits", "assessment"],
        now: datetime,
    ) -> WebProductCommit:
        assert claim == self.claim and before.attempt == self.attempt
        assert before.product_revision == self.revision
        self.actions.append(action)
        self.before_post()
        if action == self.failed_action and self.fault == "write":
            raise RuntimeError("Synthetic refused write")
        after = apply_official_web_journal(
            self.attempt, journal, policy_sha256=journal.binding.policy_sha256, now=now
        )
        self.rows[journal.binding.operation_id] = journal
        self.attempt, self.revision = after, self.revision + 1
        if action == self.failed_action and self.fault == "ack":
            raise RuntimeError("Synthetic lost acknowledgement")
        return WebProductCommit(journal, after, self.revision)

    async def complete(self) -> WebWaitReceiptPosted:
        return await complete_wait_web_receipt(
            self,
            self.executor,
            self.claim,
            self.operation,
            self.verification,
            clock=lambda: self.now,
        )


def test_one_post_per_receipt_independent_reads_and_no_old_worker() -> None:
    state = Store()
    before = state.attempt
    result = asyncio.run(state.complete())
    replay = asyncio.run(state.complete())
    assert state.actions == ["credits", "assessment"]
    assert result.snapshot.journal == replay.snapshot.journal
    assert result.snapshot.journal.money is None
    assert result.snapshot.journal.budget_assessment is not None
    assert result.snapshot.journal.held_usd_nano == 0
    assert state.attempt.held_units + state.attempt.assessed_units == before.held_units
    assert state.attempt.spent_units == before.spent_units
    assert (
        state.attempt.stages == before.stages and state.attempt.result == before.result
    )
    assert state.attempt.attempt_id == before.attempt_id
    assert not state.attempt.successful_report
    assert state.reads == 6


@pytest.mark.parametrize("action", ["credits", "assessment"])
@pytest.mark.parametrize("fault", ["write", "ack", "readback"])
def test_each_write_is_single_and_its_unknown_result_is_not_zero(
    action: str, fault: str
) -> None:
    state = Store()
    state.failed_action, state.fault = action, fault
    before = state.attempt
    if fault == "ack":
        assert asyncio.run(state.complete()).reconciled_after_error
    elif fault == "readback":
        with pytest.raises(ResearchCostUncertain):
            asyncio.run(state.complete())
    elif action == "credits":
        with pytest.raises(WebCreditPostingPending):
            asyncio.run(state.complete())
    else:
        with pytest.raises(WebBudgetPostingPending):
            asyncio.run(state.complete())
    assert state.actions.count(action) <= 1
    assert state.attempt.held_units + state.attempt.assessed_units == before.held_units
    assert all(row.money is None for row in state.rows.values())
    assert not state.attempt.successful_report


def test_overage_is_recorded_and_does_not_assess_or_release_dollar_hold() -> None:
    state = Store(credits=2)
    before = state.attempt
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(state.complete())
    assert state.actions == ["credits"]
    assert state.rows[state.operation].credits == state.verification.evidence
    assert state.rows[state.operation].budget_assessment is None
    assert state.attempt.held_units == before.held_units


def test_retained_unposted_actual_money_blocks_assessment_but_not_credit_evidence() -> (
    None
):
    state = Store()
    state.pending_money = True
    with pytest.raises(WebBudgetPostingPending):
        asyncio.run(state.complete())
    assert state.actions == ["credits"]
    assert state.rows[state.operation].credits is not None
    assert state.rows[state.operation].budget_assessment is None
    assert state.rows[state.operation].held_usd_nano > 0


def test_foreign_operation_or_changed_account_receipt_has_no_write() -> None:
    state = Store()
    state.operation = UUID(int=998)
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(state.complete())
    assert state.reads == 0 and state.actions == []
    state.operation = state.journal.binding.operation_id
    state.verification = replace(
        state.verification,
        receipt=state.verification.receipt.model_copy(
            update={"account_sha256": "f" * 64}
        ),
    )
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(state.complete())
    assert state.reads == 0 and state.actions == []


def test_new_receipt_obtained_after_lookup_expiry_cannot_be_posted() -> None:
    state = Store()
    state.now = state.claim.lookup.lease_expires_at + timedelta(seconds=1)
    state.verification = state.verified(state.journal)
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(state.complete())
    assert state.actions == [] and state.rows[state.operation].credits is None


def test_late_completion_keeps_ended_product_closed() -> None:
    state = Store()
    state.now = state.claim.wait.deadline_at + timedelta(seconds=1)
    state.attempt = state.attempt.fail_after_fencing(state.now)
    before = state.attempt
    result = asyncio.run(state.complete())
    assert result.snapshot.journal.budget_assessment is not None
    assert state.attempt.closed_at == before.closed_at
    assert (
        state.attempt.original == before.original
        and state.attempt.result == before.result
    )
    assert not state.attempt.successful_report


def test_cancellation_drains_the_already_received_receipt_then_replay_reads_only() -> (
    None
):
    state = Store()

    async def scenario() -> None:
        state.executor = BffWorkerExecutor()
        started, release = Event(), Event()

        def block() -> None:
            started.set()
            assert release.wait(3)

        state.before_post = block
        task = asyncio.create_task(state.complete())
        assert await asyncio.to_thread(started.wait, 3)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        replay = await state.complete()
        assert state.actions == ["credits", "assessment"]
        assert replay.snapshot.journal.money is None
        assert replay.snapshot.journal.budget_assessment is not None

    asyncio.run(scenario())
