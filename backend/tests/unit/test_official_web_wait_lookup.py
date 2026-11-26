"""Real bounded Logs parser, shared scheduler and fee completion; no live I/O."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebLogUnavailable,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.official_web_wait_lookup import (
    run_official_web_wait_lookup,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.source_scheduling import SourceTurnResult, SourceWork
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebResponseObservation

if TYPE_CHECKING:
    from test_official_web_reconciliation import log_row, logs
    from test_official_web_wait_completion import Store
else:
    from tests.unit.test_official_web_reconciliation import log_row, logs
    from tests.unit.test_official_web_wait_completion import Store


class Lookup:
    def __init__(self, fees: Store) -> None:
        self.fees = fees
        self.actions: list[str] = []
        self.finished: OfficialWebAccountingWait | None = None
        self.source_active = False
        self.fault = ""
        self.sent: list[httpx.Request] = []
        self.key_reads = 0
        self.include = set(fees.rows)
        self.http_status = 200
        self.credits = 1
        self.fees.before_post = self.no_source_held

    def no_source_held(self) -> None:
        assert not self.source_active

    def check(self, claim: WebAccountingClaim) -> None:
        assert claim == self.fees.claim
        self.actions.append("check")

    def source_command(
        self,
        claim: WebAccountingClaim,
        work: SourceWork,
        action: Literal["enter", "claim", "dispatch", "finish", "cancel"],
    ) -> SourceTurnResult:
        assert claim == self.fees.claim
        assert work.request == work.operation == claim.lookup.lookup_id
        assert work.owner == claim.wait.owner_user_id
        assert (work.provider, work.purpose, work.step) == (
            "tavily",
            "report",
            "official-web-logs",
        )
        assert work.service_seconds == 10.0
        self.actions.append(action)
        if action in {"enter", "claim"}:
            self.source_active = True
            return SourceTurnResult("running", 10_000)
        if action == "dispatch":
            assert self.source_active
            if self.fault == "dispatch":
                raise PermissionError("Synthetic revoked dispatch")
            return SourceTurnResult("authorized")
        self.source_active = False
        if self.fault == "cleanup":
            raise RuntimeError("Synthetic source cleanup unavailable")
        if self.fault == "cancel_after_read":
            task = asyncio.current_task()
            assert task is not None
            task.cancel()
        if self.fault == "late_cleanup":
            self.fees.now = claim.lookup.lease_expires_at + timedelta(seconds=1)
        return SourceTurnResult("closed")

    def finish(
        self,
        claim: WebAccountingClaim,
        outcome: Literal["missing", "matched", "unavailable"],
        *,
        response_sha256: str | None = None,
        matched: tuple[UUID, ...] = (),
    ) -> OfficialWebAccountingWait:
        assert not self.source_active
        data = claim.wait.model_dump()
        data["lookups"][-1].update(
            finished_at=self.fees.now,
            outcome=outcome,
            log_response_sha256=response_sha256,
            matched_operations=matched,
        )
        self.finished = OfficialWebAccountingWait.model_validate(data)
        self.actions.append("acknowledge")
        return self.finished

    def key(self) -> SecretStr:
        assert self.source_active and "dispatch" in self.actions
        self.key_reads += 1
        return SecretStr("synthetic-private-key")

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert self.source_active and self.actions[-1] == "dispatch"
        assert str(request.url) == "https://api.tavily.com/logs"
        self.sent.append(request)
        rows: list[object] = []
        for journal in self.fees.claim.journals:
            if journal.binding.operation_id not in self.include:
                continue
            assert isinstance(journal.observation, WebResponseObservation)
            assert journal.completed_at is not None
            rows.append(
                log_row(
                    request_id=journal.observation.receipt.request_id,
                    endpoint="search"
                    if isinstance(journal.binding.request, OfficialWebSearch)
                    else "extract",
                    timestamp=journal.completed_at.isoformat(),
                    credits=self.credits,
                )
            )
        return httpx.Response(
            self.http_status,
            content=logs(rows),
            headers={"content-type": "application/json"},
        )

    async def run(self) -> OfficialWebAccountingWait:
        return await run_official_web_wait_lookup(
            self,
            self.fees,
            InlineResearchReportExecutor(),
            self.fees.claim,
            authenticated_account_sha256=self.fees.journal.binding.supplier_quote.account_sha256,
            api_key=self.key,
            clock=lambda: self.fees.now,
            transport=httpx.MockTransport(self.handle),
        )


def test_one_shared_turn_and_one_http_for_both_original_calls() -> None:
    fees = Store()
    service = Lookup(fees)
    before = fees.attempt
    result = asyncio.run(service.run())
    assert len(fees.rows) == 2
    assert service.actions == ["check", "enter", "dispatch", "finish", "acknowledge"]
    assert len(service.sent) == service.key_reads == 1
    assert result.lookups[-1].outcome == "matched"
    assert set(result.lookups[-1].matched_operations) == set(fees.rows)
    assert fees.actions == ["credits", "assessment", "credits", "assessment"]
    assert all(
        row.money is None and row.budget_assessment is not None
        for row in fees.rows.values()
    )
    assert fees.attempt.held_units + fees.attempt.assessed_units == before.held_units
    assert fees.attempt.spent_units == before.spent_units
    assert not fees.attempt.successful_report
    assert result.closed_at is None  # Only database recovery may declare readiness.


@pytest.mark.parametrize("present", [0, 1])
def test_missing_log_does_not_settle_sibling_or_retry(present: int) -> None:
    fees = Store()
    service = Lookup(fees)
    service.include = set(tuple(fees.rows)[:present])
    result = asyncio.run(service.run())
    assert len(service.sent) == 1
    assert len(result.lookups[-1].matched_operations) == present
    assert result.lookups[-1].outcome == ("matched" if present else "missing")
    for operation, row in fees.rows.items():
        assert (row.credits is not None) == (operation in service.include)
        if operation not in service.include:
            assert row.held_usd_nano > 0 and row.budget_assessment is None
    assert result.next_lookup_at is not None
    assert result.next_lookup_at >= fees.now + timedelta(seconds=300)


@pytest.mark.parametrize("first", ["search", "extract", "both"])
def test_restart_only_reads_the_unmatched_endpoint(first: str) -> None:
    fees = Store()
    by_endpoint = {
        "search"
        if isinstance(row.binding.request, OfficialWebSearch)
        else "extract": row.binding.operation_id
        for row in fees.rows.values()
    }
    service = Lookup(fees)
    service.include = set(fees.rows) if first == "both" else {by_endpoint[first]}
    initial = asyncio.run(service.run())
    due = initial.next_lookup_at
    assert due is not None
    data = initial.model_dump()
    data["lookups"] += (
        {
            "ordinal": 2,
            "lookup_id": UUID(int=953),
            "worker_id": UUID(int=954),
            "claimed_at": due,
            "lease_expires_at": due + timedelta(seconds=120),
        },
    )
    fees.claim = WebAccountingClaim.model_validate(
        {"wait": data, "journals": tuple(fees.rows.values())}
    )
    fees.now = due + timedelta(seconds=1)
    recovered = Lookup(fees)
    result = asyncio.run(recovered.run())

    remaining = set() if first == "both" else set(by_endpoint) - {first}
    assert len(recovered.sent) == recovered.key_reads == int(bool(remaining))
    if remaining:
        assert set(json.loads(recovered.sent[0].content)["endpoints"]) == remaining
        assert set(result.lookups[-1].matched_operations) == {
            by_endpoint[k] for k in remaining
        }
    assert fees.actions == ["credits", "assessment", "credits", "assessment"]
    assert all(r.held_usd_nano == 0 for r in fees.rows.values())
    assert not fees.attempt.successful_report


def test_source_cleanup_error_preserves_receipts_and_the_error() -> None:
    fees = Store()
    service = Lookup(fees)
    service.fault = "cleanup"
    with pytest.raises(RuntimeError, match="cleanup unavailable"):
        asyncio.run(service.run())
    assert len(service.sent) == 1
    assert service.finished is not None
    assert service.finished.lookups[-1].outcome == "matched"
    assert all(row.credits is not None for row in fees.rows.values())


def test_cancellation_after_read_drains_both_receipts_and_then_propagates() -> None:
    fees = Store()
    service = Lookup(fees)
    service.fault = "cancel_after_read"
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(service.run())
    assert len(service.sent) == 1
    assert service.finished is not None
    assert all(row.credits is not None for row in fees.rows.values())
    assert fees.actions == ["credits", "assessment", "credits", "assessment"]


def test_late_cleanup_only_completes_receipts_obtained_within_lease() -> None:
    fees = Store()
    service = Lookup(fees)
    service.fault = "late_cleanup"
    result = asyncio.run(service.run())
    assert result.lookups[-1].outcome == "matched"
    assert len(service.sent) == 1
    assert all(row.budget_assessment is not None for row in fees.rows.values())


def test_revoked_dispatch_never_reads_key_or_calls_http() -> None:
    fees = Store()
    service = Lookup(fees)
    service.fault = "dispatch"
    with pytest.raises(PermissionError):
        asyncio.run(service.run())
    assert service.sent == [] and service.key_reads == 0
    assert fees.actions == []
    assert service.finished is not None
    assert service.finished.lookups[-1].outcome == "unavailable"


def test_http_failure_remains_unavailable_not_zero_and_has_no_retry() -> None:
    fees = Store()
    service = Lookup(fees)
    service.http_status = 503
    before = fees.attempt
    with pytest.raises(WebLogUnavailable):
        asyncio.run(service.run())
    assert len(service.sent) == 1
    assert fees.attempt == before and fees.actions == []
    assert service.finished is not None
    assert service.finished.lookups[-1].outcome == "unavailable"


def test_invalid_supplier_credits_keep_both_holds_and_mark_lookup_unavailable() -> None:
    fees = Store()
    service = Lookup(fees)
    service.credits = -1
    before = fees.attempt
    with pytest.raises(WebLogUnavailable):
        asyncio.run(service.run())
    assert len(service.sent) == 1
    assert fees.attempt == before and fees.actions == []
    assert service.finished is not None
    lookup = service.finished.lookups[-1]
    assert lookup.outcome == "unavailable" and not lookup.matched_operations
    assert all(
        row.held_usd_nano > 0 and row.credits is None for row in fees.rows.values()
    )


def test_observed_receipts_with_refused_writes_are_unavailable() -> None:
    fees = Store()
    fees.fault = "write"
    service = Lookup(fees)
    before = fees.attempt
    with pytest.raises(ExceptionGroup, match="unconfirmed"):
        asyncio.run(service.run())
    assert len(service.sent) == 1
    assert fees.actions == ["credits", "credits"]
    assert fees.attempt == before
    assert all(
        row.credits is None and row.held_usd_nano > 0 for row in fees.rows.values()
    )
    assert service.finished is not None
    lookup = service.finished.lookups[-1]
    assert lookup.outcome == "unavailable" and not lookup.matched_operations
    assert lookup.log_response_sha256 is None


def test_pending_money_keeps_holds_but_records_both_known_credits() -> None:
    fees = Store()
    service = Lookup(fees)
    fees.pending_money = True
    before = fees.attempt
    with pytest.raises(ExceptionGroup, match="unconfirmed"):
        asyncio.run(service.run())
    assert fees.actions == ["credits", "credits"]
    assert all(
        row.credits is not None and row.budget_assessment is None
        for row in fees.rows.values()
    )
    assert fees.attempt.held_units == before.held_units
    assert service.finished is not None
    assert set(service.finished.lookups[-1].matched_operations) == set(fees.rows)
    assert service.finished.closed_at is None, "Pending money cannot declare ready."


def test_verified_overage_keeps_risk_without_repolling_known_usage() -> None:
    fees = Store()
    service = Lookup(fees)
    service.credits = 2
    before = fees.attempt
    with pytest.raises(ExceptionGroup, match="unconfirmed"):
        asyncio.run(service.run())
    assert len(service.sent) == 1
    assert fees.actions == ["credits", "credits"]
    assert all(
        row.credits is not None and row.credits.charged_credits == 2
        for row in fees.rows.values()
    )
    assert all(
        row.budget_assessment is None and row.held_usd_nano > 0
        for row in fees.rows.values()
    )
    assert fees.attempt.held_units == before.held_units
    assert service.finished is not None
    assert set(service.finished.lookups[-1].matched_operations) == set(fees.rows)
    assert service.finished.close_reason is None
