"""Opted-in event analysis can use terminal sources at their original full risk."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.official_web_accounting import WebCreditEvidence
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.saved_events import (
    SavedEventWeb,
    require_saved_web_receipts,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformOfficialWebPolicy,
)

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_event_accounting_wait import ReceiptProbe
    from test_event_model_input import acquire, prepared
    from test_official_web_page_permission import permission
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_event_accounting_wait import ReceiptProbe
    from tests.unit.test_event_model_input import acquire, prepared
    from tests.unit.test_official_web_page_permission import permission


class Source(ReceiptProbe):
    usage: object = 1
    duplicate_id: bool = False

    async def handle(self, request: httpx.Request) -> httpx.Response:
        response = await super().handle(request)
        body = response.json()
        if self.duplicate_id:
            body["request_id"] = "same"
        if self.usage is None:
            del body["usage"]
        else:
            body["usage"] = {"credits": self.usage}
        return httpx.Response(response.status_code, json=body)


def source(*, funded: bool = True) -> Source:
    return Source(
        case(
            assessed_budget=True,
            accounting_wait=True,
            fund_events=funded,
            page_permission=permission(retention_until=None),
        )
    )


@pytest.mark.parametrize("usage", [None, 0, 1])
def test_full_reservations_allow_event_roles_without_posting_usage(
    usage: int | None,
) -> None:
    p = source()
    p.usage = usage
    value = prepared(p, acquire(p))
    current = replace(p.captured, attempt=p.attempt)
    before = p.attempt.model_dump_json()
    funded = value.with_source_reservations(current, p.execution.policy, p.now())
    funded.require_model_wait(p.now())
    assert funded.model_binding(UUID(int=877), now=p.now()).scope == value.scope
    assert len(funded.funded_journal_hashes) == 2
    assert p.attempt.model_dump_json() == before
    assert all(r.credits is None and r.money is None for r in funded.web)
    assert all(
        s.held_units == s.reservation.reserved_units > 0
        for s in p.attempt.source_charges
    )
    assert p.attempt.result is None


@pytest.mark.parametrize(
    "issue",
    [
        "old_policy",
        "stale_ledger",
        "overrun",
        "invalid_usage",
        "duplicate_id",
        "unposted_credit",
        "credit_without_money_or_assessment",
        "other_owner",
    ],
)
def test_unverified_or_changed_custody_never_funds_news(issue: str) -> None:
    p = source(funded=issue != "old_policy")
    if issue == "overrun":
        p.usage = 2
    elif issue == "invalid_usage":
        p.usage = "corrupt"
    p.duplicate_id = issue == "duplicate_id"
    value = prepared(p, acquire(p))
    current = replace(p.captured, attempt=p.attempt)
    if issue == "other_owner":
        current = case(
            owner=2, assessed_budget=True, accounting_wait=True, fund_events=True
        )[0]
    elif issue == "stale_ledger":
        current = p.captured
    elif issue in {"unposted_credit", "credit_without_money_or_assessment"}:
        row = value.web[0]
        row = row.verify_credits(
            WebCreditEvidence(
                binding_sha256=row.binding.sha256,
                evidence_sha256="e" * 64,
                charged_credits=Decimal(0),
                verified_at=p.now(),
            ),
            p.now(),
        )
        value = replace(value, web=(row, *value.web[1:]))
        if issue == "credit_without_money_or_assessment":
            current = replace(
                current,
                attempt=apply_official_web_journal(
                    current.attempt,
                    row,
                    policy_sha256=p.execution.policy.sha256,
                    now=p.now(),
                ),
            )
    with pytest.raises(ValueError):
        value.with_source_reservations(current, p.execution.policy, p.now())


def test_complete_invalid_web_response_keeps_the_full_hold_and_steam_evidence() -> None:
    class Malformed(Source):
        async def handle(self, request: httpx.Request) -> httpx.Response:
            await super().handle(request)
            return httpx.Response(
                200, content=b"{", headers={"content-type": "application/json"}
            )

    p = Malformed(case(assessed_budget=True, accounting_wait=True, fund_events=True))
    value = prepared(p, acquire(p), usable=True)
    current = replace(p.captured, attempt=p.attempt)
    before = p.attempt.model_dump_json()
    funded = value.with_source_reservations(current, p.execution.policy, p.now())
    funded.require_model_wait(p.now())
    assert funded.records and len(p.calls) == 1
    assert all(row.version == "retained-news-excerpt-v1" for row in funded.records)
    (web,) = funded.web
    assert web.uncorrelatable_event_response and web.actual_usd_nano is None
    saved = SavedEventWeb.capture(web, funding=True)
    assert not saved.pages and saved.reservation_at_review is not None
    assert saved.reservation_at_review.log_lookup == "unavailable"
    assert (
        saved.reservation_at_review.reserved_usd_nano
        == web.binding.supplier_quote.reserve_usd_nano
    )
    require_saved_web_receipts((saved,), p.attempt)
    assert before == p.attempt.model_dump_json()
    with pytest.raises(ValueError):
        value.with_source_reservations(p.captured, p.execution.policy, p.now())


def test_original_projected_hash_is_checked_while_money_is_still_held() -> None:
    # The normal, identifiable receipt continues to support lookup.
    p = source()
    value = prepared(p, acquire(p))
    web = tuple(SavedEventWeb.capture(row, funding=True) for row in value.web)
    require_saved_web_receipts(web, p.attempt)
    proof = web[0].reservation_at_review
    assert proof is not None
    altered = web[0].model_copy(
        update={
            "reservation_at_review": proof.model_copy(
                update={"journal_sha256": "0" * 64}
            )
        }
    )
    with pytest.raises(ValueError):
        require_saved_web_receipts((altered, *web[1:]), p.attempt)


def test_policy_requires_existing_reconciliation_and_caps_each_quote() -> None:
    web = source().execution.policy.official_web
    assert web is not None
    for kind in ("search_quote", "extract_quote"):
        data = web.model_dump()
        data[kind]["reserve_usd_nano"] = 8_000_001
        with pytest.raises(ValueError, match="bounded"):
            UniformOfficialWebPolicy.model_validate(data)
    with pytest.raises(ValueError, match="bounded"):
        UniformOfficialWebPolicy.model_validate(
            {**web.model_dump(), "accounting_wait": None}
        )
    old = source(funded=False).execution.policy.official_web
    assert old is not None and "event_model_funding" not in old.model_dump()
