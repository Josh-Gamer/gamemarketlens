"""Assessment completion preserves ownership, cancellation and uncertain commits."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.official_web_budget_completion import (
    WebBudgetPosted,
    WebBudgetPostingPending,
    complete_official_web_budget,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    WebBudgetSnapshot,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_official_web_budget_daily import admitted, source
    from test_official_web_credit_settlement import Probe as CreditProbe
    from test_official_web_reconciliation import logs, verify
else:
    from tests.unit.test_official_web_budget_daily import admitted, source
    from tests.unit.test_official_web_credit_settlement import Probe as CreditProbe
    from tests.unit.test_official_web_reconciliation import logs, verify


class Probe(CreditProbe):
    def __init__(self) -> None:
        super().__init__()
        self.attempt, self.journal = source(admitted(), assess=False)
        self.binding = self.journal.binding
        self.verification = verify(self.journal, logs())
        self.evidence = self.evidence.model_copy(
            update={"binding_sha256": self.binding.sha256}
        )
        self.revision = 6
        self.pending_money = False
        self.unit.official_web_budget.read.side_effect = self.budget_read
        self.unit.official_web_budget.write.side_effect = self.budget_write

    def budget_read(self, binding: Any) -> WebBudgetSnapshot:
        return WebBudgetSnapshot(self.credit_read(binding), self.pending_money)

    def budget_write(
        self, attempt: Any, revision: int, journal: Any, **options: Any
    ) -> WebProductCommit:
        assert self.active and attempt == self.attempt and revision == self.revision
        assert options["action"] == "assessment"
        self.writes += 1
        self.before_write()
        if self.fail == "write" or self.pending_money:
            raise ValueError("Synthetic guarded assessment refused")
        after = apply_official_web_journal(
            attempt, journal, policy_sha256=options["policy_sha256"], now=self.now
        )
        self.pending_credit = WebProductCommit(journal, after, revision + 1)
        return self.pending_credit

    async def assess(self) -> WebBudgetPosted:
        return await complete_official_web_budget(
            self.factory,
            self.executor,
            self.binding,
            self.verification,
            clock=lambda: self.now,
        )


@pytest.mark.parametrize("late", [False, True])
def test_one_assessment_preserves_budget_binding_and_unknown_actual(late: bool) -> None:
    probe = Probe()
    original = probe.attempt
    journal = probe.journal
    if late:
        probe.now = probe.binding.deadline_at + timedelta(days=1)
    with probe.scope():
        result = asyncio.run(probe.assess())
        replay = asyncio.run(probe.assess())
    assert result.snapshot == replay.snapshot
    assert probe.writes == 1 and probe.revision == 7
    assert probe.journal.money is None
    assert probe.journal.binding == journal.binding
    assert probe.journal.snapshot == journal.snapshot
    assert probe.journal.failure == journal.failure
    assert probe.journal.credits == journal.credits
    assert probe.journal.held_usd_nano == 0
    assert probe.journal.assessed_usd_nano == 100
    assert probe.attempt.assessed_units == 100 and probe.attempt.spent_units == 0
    assert (
        probe.attempt.held_units + probe.attempt.assessed_units == original.held_units
    )
    assert probe.attempt.stages == original.stages
    assert probe.attempt.attempt_id == original.attempt_id
    assert probe.attempt.result is None and not probe.attempt.successful_report
    assert not result.reconciled_after_error


@pytest.mark.parametrize("fault", ["write", "rollback", "ack", "readback"])
def test_one_attempt_then_independent_readback(fault: str) -> None:
    probe = Probe()
    before = canonical(probe.journal)
    probe.fail = fault
    with probe.scope():
        if fault in {"write", "rollback"}:
            with pytest.raises(WebBudgetPostingPending) as error:
                asyncio.run(probe.assess())
            assert canonical(error.value.snapshot.journal) == before
        elif fault == "readback":
            with pytest.raises(ResearchCostUncertain):
                asyncio.run(probe.assess())
        else:
            result = asyncio.run(probe.assess())
            assert result.reconciled_after_error
            assert result.snapshot.journal.budget_assessment is not None
    assert probe.writes == 1 and probe.transaction == 2
    assert probe.journal.money is None
    assert probe.journal.held_usd_nano + probe.journal.assessed_usd_nano == 100


@pytest.mark.parametrize("during_write", [False, True])
def test_retained_actual_receipt_cannot_be_bypassed(during_write: bool) -> None:
    probe = Probe()
    if during_write:
        probe.before_write = lambda: setattr(probe, "pending_money", True)
    else:
        probe.pending_money = True
    with probe.scope(), pytest.raises(WebBudgetPostingPending):
        asyncio.run(probe.assess())
    assert probe.writes == int(during_write)
    assert probe.journal.held_usd_nano == 100
    assert probe.journal.budget_assessment is None
    assert probe.attempt.assessed_units == 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("account_sha256", "b" * 64),
        ("binding_sha256", "a" * 64),
        ("supplier_request_id", "foreign"),
        ("source_response_sha256", "c" * 64),
        ("endpoint", "extract"),
    ],
)
def test_changed_independent_receipt_has_no_write(field: str, value: str) -> None:
    probe = Probe()
    probe.verification = replace(
        probe.verification,
        receipt=probe.verification.receipt.model_copy(update={field: value}),
    )
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.assess())
    assert probe.writes == 0 and probe.journal.budget_assessment is None


@pytest.mark.parametrize(
    "fault", ["missing_worker", "fence", "session", "owner", "worker"]
)
def test_original_execution_identity_is_required(fault: str) -> None:
    probe = Probe()
    if fault == "missing_worker":
        with pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.assess())
    else:
        from uuid import UUID

        if fault == "fence":
            probe.binding = probe.binding.model_copy(
                update={"fence": probe.binding.fence + 1}
            )
        else:
            field = {
                "session": "session_id",
                "owner": "owner_user_id",
                "worker": "worker_id",
            }[fault]
            probe.binding = probe.binding.model_copy(update={field: UUID(int=999)})
        with probe.scope(), pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.assess())
    probe.factory.assert_not_called()


def test_cancel_during_write_drains_once_then_replay_reads() -> None:
    async def scenario() -> None:
        probe = Probe()
        started, release = Event(), Event()
        probe.executor = BffWorkerExecutor()

        def pending() -> None:
            started.set()
            assert release.wait(3)

        probe.before_write = pending
        with probe.scope():
            task = asyncio.create_task(probe.assess())
            assert await asyncio.to_thread(started.wait, 3)
            task.cancel()
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert probe.journal.budget_assessment is not None
            replay = await probe.assess()
        assert replay.snapshot.journal == probe.journal and probe.writes == 1
        assert probe.journal.money is None and probe.attempt.assessed_units == 100

    asyncio.run(scenario())
