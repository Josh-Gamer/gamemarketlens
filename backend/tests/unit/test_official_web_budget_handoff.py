"""Full receipt bridge with v2 policy and actual settlement services; no HTTP."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.official_web_accounting_handoff import (
    OwnedOfficialWebAccounting,
    VerifiedWebReceipts,
    _same_collection,
)
from game_market_intel.services.official_web_budget_completion import (
    WebBudgetPostingPending,
)
from game_market_intel.services.official_web_money_settlement import (
    WebMoneyPostingPending,
)

if TYPE_CHECKING:
    from test_official_web_budget_assessment import fresh
    from test_official_web_budget_completion import Probe as BudgetProbe
    from test_official_web_budget_daily import admitted
    from test_official_web_reconciliation import log_row, logs, verify
else:
    from tests.unit.test_official_web_budget_assessment import fresh
    from tests.unit.test_official_web_budget_completion import Probe as BudgetProbe
    from tests.unit.test_official_web_budget_daily import admitted
    from tests.unit.test_official_web_reconciliation import log_row, logs, verify


class Probe(BudgetProbe):
    def __init__(self, *, credits: int = 1) -> None:
        super().__init__()
        # Start before either ledger receipt has arrived.
        self.journal = fresh()
        self.verification = verify(self.journal, logs([log_row(credits=credits)]))
        original = self.journal
        assert original.dispatched_at is not None and original.completed_at is not None
        assert original.observation is not None and original.failure is not None
        value = OfficialWebCollectionRecord(
            version=original.version,
            binding=original.binding,
            revision=1,
            state="reserved",
            updated_at=original.binding.created_at,
        )
        rows = [value]
        value = value.dispatch(original.dispatched_at)
        rows.append(value)
        value = value.observe(original.observation, original.completed_at)
        rows.append(value)
        rows.append(original)
        self.attempt = admitted()
        for row in rows:
            self.attempt = apply_official_web_journal(
                self.attempt,
                row,
                policy_sha256=self.binding.policy_sha256,
                now=row.updated_at,
            )
        self.revision = 5
        self.lookups = 0
        self.check = Mock()
        self.receipts = VerifiedWebReceipts(credits=self.verification)
        self.unit.official_web_money.retain.side_effect = self.retain
        self.unit.official_web_money.read.side_effect = self.read
        self.unit.official_web_products.write.side_effect = self.write
        self.unit.commit.side_effect = self.commit_either

    def commit_either(self) -> None:
        if self.pending_credit is not None:
            self.credit_commit()
        else:
            self.commit()

    async def read_receipts(
        self, journal: OfficialWebCollectionRecord, *, check: Callable[[], None]
    ) -> VerifiedWebReceipts:
        assert not self.active and journal == self.journal
        check()
        self.lookups += 1
        return self.receipts

    async def complete(self) -> OfficialWebCollectionRecord:
        reader = Mock()
        reader.read = self.read_receipts
        return await OwnedOfficialWebAccounting(
            self.factory, self.executor, reader, clock=lambda: self.now
        ).complete(self.journal, check=self.check)


def test_credits_commit_before_assessment_and_replay_does_not_double_charge() -> None:
    probe = Probe()
    before = probe.attempt
    with probe.scope():
        first = asyncio.run(probe.complete())
        second = asyncio.run(probe.complete())
    assert first == second and first.budget_assessment is not None
    assert first.money is None and first.credits == probe.verification.evidence
    assert probe.writes == 2 and probe.revision == 7
    assert probe.attempt.spent_units == 0 and probe.attempt.assessed_units == 100
    assert probe.attempt.held_units + probe.attempt.assessed_units == before.held_units
    assert probe.attempt.stages == before.stages and probe.attempt.result is None


def test_missing_log_leaves_both_holds() -> None:
    probe = Probe()
    probe.receipts = VerifiedWebReceipts()
    with probe.scope():
        result = asyncio.run(probe.complete())
    assert result.budget_assessment is None and result.money is None
    assert result.credits is None and result.held_usd_nano == 100
    assert result.held_credits == 1 and probe.writes == 0


def test_over_bound_logged_usage_is_retained_but_not_assessed() -> None:
    probe = Probe(credits=2)
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.complete())
    assert probe.journal.credits == probe.verification.evidence
    assert probe.journal.budget_assessment is None
    assert probe.journal.held_usd_nano == 100 and probe.writes == 1


def test_previously_retained_actual_prevents_budget_fallback() -> None:
    probe = Probe()
    probe.pending_money = True
    with probe.scope(), pytest.raises(WebBudgetPostingPending):
        asyncio.run(probe.complete())
    assert probe.journal.credits is not None and probe.writes == 1
    assert probe.journal.budget_assessment is None
    assert probe.journal.held_usd_nano == 100


def test_known_actual_posting_failure_remains_failure_without_budget_fallback() -> None:
    probe = Probe()
    probe.receipts = replace(probe.receipts, money=probe.evidence)
    probe.fail = "posting"
    with probe.scope(), pytest.raises(WebMoneyPostingPending):
        asyncio.run(probe.complete())
    assert probe.receipt == probe.evidence
    assert probe.journal.credits is not None and probe.journal.money is None
    assert probe.journal.budget_assessment is None and probe.writes == 1
    probe.unit.official_web_budget.read.assert_not_called()


def test_late_actual_replaces_only_current_assessment_without_rewriting_audit() -> None:
    probe = Probe()
    with probe.scope():
        assessed = asyncio.run(probe.complete())
        probe.receipts = replace(probe.receipts, money=probe.evidence)
        reconciled = asyncio.run(probe.complete())
        replay = asyncio.run(probe.complete())
    assert assessed.budget_assessment is not None
    assert reconciled.budget_assessment == assessed.budget_assessment
    assert replay == reconciled and reconciled.money == probe.evidence
    assert probe.attempt.assessed_units == 0 and probe.attempt.spent_units == 140
    assert probe.attempt.result is None and not probe.attempt.successful_report
    assert len([s for _, s in probe.trace if s == "write"]) == 1


def test_existing_assessment_cannot_disappear_from_later_snapshot() -> None:
    probe = Probe()
    original = probe.journal
    with probe.scope():
        assessed = asyncio.run(probe.complete())
    erased = original.model_copy(
        update={"updated_at": assessed.updated_at, "revision": assessed.revision}
    )
    with pytest.raises(ResearchCostUnavailable):
        _same_collection(assessed, erased)
