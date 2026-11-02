"""Owned receipt handoff; real settlement services and synthetic durable state."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.services.official_web_accounting_handoff import (
    OwnedOfficialWebAccounting,
    VerifiedWebReceipts,
)
from game_market_intel.services.official_web_credit_settlement import (
    WebCreditPostingPending,
)
from game_market_intel.services.official_web_money_settlement import (
    WebMoneyPostingPending,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_official_web_credit_settlement import Probe as CreditProbe
else:
    from tests.unit.test_official_web_credit_settlement import Probe as CreditProbe


class Probe(CreditProbe):
    def __init__(self) -> None:
        super().__init__()
        self.lookups = 0
        self.after_lookup: Callable[[], None] = lambda: None
        self.receipts = VerifiedWebReceipts(self.evidence, self.verification)
        self.check = Mock()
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
        self.after_lookup()
        return self.receipts

    async def complete(self) -> OfficialWebCollectionRecord:
        reader = Mock()
        reader.read = self.read_receipts
        return await OwnedOfficialWebAccounting(
            self.factory, self.executor, reader, clock=lambda: self.now
        ).complete(self.journal, check=self.check)


@pytest.mark.parametrize(
    "money,credits", [(False, False), (True, False), (False, True), (True, True)]
)
def test_independent_amounts_never_default_to_zero_or_complete_success(
    money: bool, credits: bool
) -> None:
    probe = Probe()
    before = probe.journal
    probe.receipts = VerifiedWebReceipts(
        probe.evidence if money else None,
        probe.verification if credits else None,
    )
    with probe.scope():
        result = asyncio.run(probe.complete())
    assert result == probe.journal
    assert result.money == (probe.evidence if money else None)
    assert result.credits == (probe.verification.evidence if credits else None)
    assert result.snapshot == before.snapshot and result.failure == before.failure
    assert result.binding == before.binding
    assert result.held_usd_nano == (0 if money else 100)
    assert result.held_credits == (0 if credits else 1)
    assert probe.attempt.spent_units == (140 if money else 0)
    assert not probe.attempt.successful_report and probe.lookups == 1
    assert not probe.active


def test_already_settled_replay_has_no_lookup_or_write() -> None:
    probe = Probe()
    with probe.scope():
        first = asyncio.run(probe.complete())
        writes = probe.unit.commit.call_count
        second = asyncio.run(probe.complete())
    assert first == second and probe.lookups == 1
    assert probe.unit.commit.call_count == writes


@pytest.mark.parametrize(
    "field,value",
    [
        ("binding_sha256", "f" * 64),
        ("verified_at", "future"),
        ("actual_usd_nano", -1),
    ],
)
def test_bad_money_is_rejected_before_either_ledger_changes(
    field: str, value: object
) -> None:
    probe = Probe()
    if value == "future":
        value = probe.now + timedelta(seconds=1)
    bad = probe.evidence.model_copy(update={field: value})
    probe.receipts = replace(probe.receipts, money=bad)
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.complete())
    assert probe.receipt is None and probe.journal.credits is None
    probe.unit.commit.assert_not_called()


def test_foreign_credit_receipt_rejects_before_money_is_retained() -> None:
    probe = Probe()
    bad = replace(
        probe.verification,
        receipt=probe.verification.receipt.model_copy(
            update={"supplier_request_id": "foreign"}
        ),
    )
    probe.receipts = replace(probe.receipts, credits=bad)
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.complete())
    probe.unit.commit.assert_not_called()
    assert probe.receipt is None


@pytest.mark.parametrize("fault", ["posting", "posting-commit"])
@pytest.mark.parametrize("credits", [False, True])
def test_known_money_refusal_preserves_independent_credits_and_usd_liability(
    fault: str, credits: bool
) -> None:
    probe = Probe()
    probe.fail = fault
    before = probe.attempt
    original = probe.journal
    if not credits:
        probe.receipts = replace(probe.receipts, credits=None)
    with probe.scope(), pytest.raises(WebMoneyPostingPending) as caught:
        asyncio.run(probe.complete())
    assert probe.receipt == probe.evidence and probe.journal.money is None
    assert caught.value.snapshot.evidence == probe.evidence
    assert not caught.value.snapshot.posted
    assert probe.journal.credits == (probe.verification.evidence if credits else None)
    assert probe.journal.held_credits == (0 if credits else 1)
    assert probe.journal.held_usd_nano == 100
    assert probe.attempt.held_units == before.held_units
    assert probe.attempt.spent_units == before.spent_units
    assert probe.attempt.stages == before.stages and probe.attempt.result is None
    assert probe.attempt.dispatched == before.dispatched
    assert not probe.attempt.successful_report
    assert probe.journal.binding == original.binding
    assert probe.journal.snapshot == original.snapshot
    assert probe.lookups == 1 and probe.writes == int(credits)
    assert len([s for _, s in probe.trace if s == "write"]) == 1


@pytest.mark.parametrize("fault", ["receipt-commit", "readback"])
def test_unknown_money_custody_stops_before_credit_posting(fault: str) -> None:
    probe = Probe()
    if fault == "readback":
        probe.unit.official_web_money.read.side_effect = ResearchCostUncertain
    else:
        probe.fail = fault
    with probe.scope(), pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.complete())
    assert probe.journal.credits is None and probe.journal.held_credits == 1
    assert probe.journal.money is None and probe.journal.held_usd_nano == 100
    assert probe.writes == 0 and probe.lookups == 1
    assert probe.receipt == (probe.evidence if fault == "readback" else None)


@pytest.mark.parametrize("fault", ["write", "rollback"])
def test_independent_posting_failures_preserve_both_holds_and_failure_chain(
    fault: str,
) -> None:
    probe = Probe()
    probe.fail = fault
    probe.unit.official_web_products.write.side_effect = ValueError(
        "Synthetic money posting refusal"
    )
    with probe.scope(), pytest.raises(WebCreditPostingPending) as caught:
        asyncio.run(probe.complete())
    assert isinstance(caught.value.__cause__, WebMoneyPostingPending)
    assert probe.receipt == probe.evidence
    assert probe.journal.money is None and probe.journal.held_usd_nano == 100
    assert probe.journal.credits is None and probe.journal.held_credits == 1
    assert probe.attempt.spent_units == 0 and not probe.attempt.successful_report
    assert probe.lookups == 1 and probe.writes == 1
    probe.unit.official_web_products.write.assert_called_once()


def test_credit_commit_ack_loss_does_not_retry_the_failed_money_post() -> None:
    probe = Probe()
    probe.fail = "posting"
    probe.before_write = lambda: setattr(probe, "fail", "ack")
    with probe.scope(), pytest.raises(WebMoneyPostingPending):
        asyncio.run(probe.complete())
    assert probe.journal.credits == probe.verification.evidence
    assert probe.journal.held_credits == 0 and probe.journal.held_usd_nano == 100
    assert probe.receipt == probe.evidence and probe.journal.money is None
    assert probe.lookups == 1 and probe.writes == 1
    assert len([s for _, s in probe.trace if s == "write"]) == 1


def test_credit_authority_is_rechecked_after_known_money_refusal() -> None:
    probe = Probe()
    probe.fail = "posting"
    original_read = probe.credit_read

    def revoked(binding: Any) -> Any:
        if probe.receipt is not None:
            raise SessionAuthorizationRequired()
        return original_read(binding)

    probe.unit.official_web_credits.read.side_effect = revoked
    with probe.scope(), pytest.raises(SessionAuthorizationRequired) as caught:
        asyncio.run(probe.complete())
    assert isinstance(caught.value.__cause__, WebMoneyPostingPending)
    assert probe.receipt == probe.evidence and probe.journal.money is None
    assert probe.journal.credits is None and probe.journal.held_credits == 1
    assert probe.journal.held_usd_nano == 100 and probe.writes == 0


@pytest.mark.parametrize("fault", ["write", "rollback"])
def test_credit_failure_does_not_undo_already_verified_money(fault: str) -> None:
    probe = Probe()
    probe.fail = fault
    with probe.scope(), pytest.raises(WebCreditPostingPending):
        asyncio.run(probe.complete())
    assert probe.receipt == probe.evidence and probe.journal.money == probe.evidence
    assert probe.journal.credits is None and probe.journal.held_credits == 1
    assert probe.attempt.spent_units == 140 and not probe.attempt.successful_report
    assert probe.lookups == 1 and probe.writes == 1


def test_post_commit_ack_loss_is_independently_read_without_write_retry() -> None:
    probe = Probe()
    probe.fail = "ack"
    with probe.scope():
        result = asyncio.run(probe.complete())
    assert result.money == probe.evidence
    assert result.credits == probe.verification.evidence
    assert probe.writes == 1 and probe.lookups == 1


def test_authority_failure_prevents_lookup_and_writes() -> None:
    probe = Probe()
    probe.check.side_effect = SessionAuthorizationRequired
    with probe.scope(), pytest.raises(SessionAuthorizationRequired):
        asyncio.run(probe.complete())
    assert probe.lookups == 0
    probe.factory.assert_not_called()


@pytest.mark.parametrize("missing", [True, False])
def test_missing_original_worker_and_takeover_cannot_use_old_receipts(
    missing: bool,
) -> None:
    probe = Probe()
    if missing:
        with pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.complete())
    else:
        probe.lease = probe.lease.model_copy(update={"fence": probe.lease.fence + 1})
        with probe.scope(), pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.complete())
    assert probe.lookups == 0
    probe.factory.assert_not_called()


def test_expiry_after_lookup_still_retains_original_liability() -> None:
    probe = Probe()

    def expire() -> None:
        probe.now = probe.binding.deadline_at + timedelta(seconds=1)
        probe.check.side_effect = SessionAuthorizationRequired

    probe.after_lookup = expire
    with probe.scope():
        result = asyncio.run(probe.complete())
    assert (
        result.money == probe.evidence and result.credits == probe.verification.evidence
    )
    assert result.binding.deadline_at == probe.binding.deadline_at
    assert not probe.attempt.successful_report


def test_changed_saved_content_refuses_before_supplier_lookup() -> None:
    probe = Probe()
    before = canonical(probe.journal)
    original_read = probe.credit_read

    def changed(binding: Any) -> Any:
        saved = original_read(binding)
        return replace(
            saved, journal=saved.journal.model_copy(update={"failure": "web_timeout"})
        )

    probe.unit.official_web_credits.read.side_effect = changed
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.complete())
    assert canonical(probe.journal) == before and probe.lookups == 0
    probe.unit.commit.assert_not_called()


def test_final_read_uncertainty_does_not_claim_completion_or_redispatch() -> None:
    probe = Probe()
    original_read = probe.credit_read

    def unavailable(binding: Any) -> Any:
        if probe.journal.money is not None and probe.journal.credits is not None:
            raise ResearchCostUncertain()
        return original_read(binding)

    probe.unit.official_web_credits.read.side_effect = unavailable
    with probe.scope(), pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.complete())
    assert probe.journal.money == probe.evidence and probe.journal.credits is not None
    assert probe.lookups == 1 and probe.writes == 1
