"""Separate content, supplier credits and money; no live calls or SQL claims."""

import asyncio
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
    WebMoneyEvidence,
)
from game_market_intel.sources.official_web_projection import (
    WebExtractSnapshot,
    project_web_search,
)
from game_market_intel.sources.official_web_source import (
    OfficialWebSource,
    WebFailure,
    WebObservation,
    WebRequest,
)

if TYPE_CHECKING:
    from test_official_web_binding import DEADLINE, binding, require_current
    from test_official_web_projection import NOW, discovery, search, wire
else:
    from tests.unit.test_official_web_binding import DEADLINE, binding, require_current
    from tests.unit.test_official_web_projection import NOW, discovery, search, wire


def reserved(request: WebRequest | None = None) -> OfficialWebCollectionRecord:
    return OfficialWebCollectionRecord(
        binding=binding(request), revision=1, state="reserved", updated_at=NOW
    )


def response(
    status: int = 200, *, size: int = 0, complete: bool = False
) -> WebObservation:
    return WebObservation(
        status_code=status, received_bytes=size, body_complete=complete, elapsed_ms=1
    )


def money(value: OfficialWebCollectionRecord, amount: int = 60) -> WebMoneyEvidence:
    return WebMoneyEvidence(
        binding_sha256=value.binding.sha256,
        evidence_sha256="a" * 64,
        actual_usd_nano=amount,
        verified_at=DEADLINE + timedelta(seconds=1),
    )


def credits(
    value: OfficialWebCollectionRecord, amount: Decimal = Decimal(1)
) -> WebCreditEvidence:
    return WebCreditEvidence(
        binding_sha256=value.binding.sha256,
        evidence_sha256="b" * 64,
        charged_credits=amount,
        verified_at=DEADLINE + timedelta(seconds=2),
    )


@pytest.mark.parametrize("usage", (None, {"credits": 0}, {"credits": "invalid"}))
def test_returned_content_does_not_settle_money_or_credits(usage: object) -> None:
    payload: dict[str, object] = {"query": search().query, "results": []}
    if usage is not None:
        payload["usage"] = usage
    snapshot = project_web_search(wire(payload), search(), NOW)
    value = (
        reserved()
        .dispatch(NOW)
        .observe(response(size=snapshot.response_bytes, complete=True), NOW)
        .project(snapshot, NOW)
    )
    assert value.actual_usd_nano is None
    assert value.held_usd_nano == 100 and value.held_credits == 1
    assert value.model_validate_json(value.model_dump_json()) == value
    persisted = value.model_dump()
    assert all(
        key not in persisted
        for key in (
            "actual_usd_nano",
            "held_usd_nano",
            "held_credits",
            "exceeded_quote",
        )
    )


def test_late_settlements_preserve_valid_saved_content_and_distinct_ledgers() -> None:
    snapshot = discovery()
    saved = (
        reserved()
        .dispatch(NOW)
        .observe(response(size=snapshot.response_bytes, complete=True), NOW)
        .project(snapshot, NOW)
    )
    paid = saved.verify_money(money(saved), DEADLINE + timedelta(seconds=1))
    assert paid.actual_usd_nano == 60 and paid.held_usd_nano == 0
    assert paid.held_credits == 1
    settled = paid.verify_credits(credits(paid), DEADLINE + timedelta(seconds=2))
    assert settled.held_credits == 0
    assert settled.snapshot == saved.snapshot
    assert settled.completed_at == NOW
    assert settled.binding == saved.binding
    assert settled.verify_money(money(settled), settled.updated_at) == settled
    with pytest.raises(ValueError, match="replace"):
        settled.verify_money(money(settled, 61), settled.updated_at)


def test_credit_verification_does_not_invent_money() -> None:
    value = reserved().dispatch(NOW).fail("web_timeout", NOW)
    verified = value.verify_credits(credits(value), DEADLINE + timedelta(seconds=2))
    assert verified.held_credits == 0
    assert verified.held_usd_nano == 100 and verified.actual_usd_nano is None
    assert verified.failure == "web_timeout"


def test_actual_overage_is_preserved_and_flagged_not_clamped() -> None:
    value = reserved().dispatch(NOW)
    paid = value.verify_money(money(value, 101), DEADLINE + timedelta(seconds=1))
    assert paid.actual_usd_nano == 101 and paid.exceeded_quote
    supplier = value.verify_credits(
        credits(value, Decimal(2)), DEADLINE + timedelta(seconds=2)
    )
    assert supplier.exceeded_quote and supplier.credits is not None
    assert supplier.credits.charged_credits == 2
    assert supplier.held_usd_nano == 100


@pytest.mark.parametrize("reason", ("web_timeout", "web_upstream"))
def test_dispatched_no_response_keeps_both_reservations(reason: WebFailure) -> None:
    failed = reserved().dispatch(NOW).fail(reason, DEADLINE)
    assert failed.actual_usd_nano is None
    assert failed.held_usd_nano == 100 and failed.held_credits == 1
    with pytest.raises(ValueError):
        failed.release("cancelled_before_dispatch", DEADLINE)
    with pytest.raises(ValueError):
        failed.dispatch(DEADLINE)


def test_only_known_undispatched_request_releases_without_unknown_cost() -> None:
    value = reserved().release("source_wait_expired", DEADLINE)
    assert value.actual_usd_nano == value.held_usd_nano == value.held_credits == 0
    assert value.dispatched_at is None
    with pytest.raises(ValueError):
        value.verify_money(money(value, 0), DEADLINE + timedelta(seconds=1))
    with pytest.raises(ValueError):
        reserved().dispatch(NOW).release("cancelled_before_dispatch", NOW)


@pytest.mark.parametrize(
    ("status", "code"),
    (
        (401, "web_permission"),
        (429, "web_rate_limited"),
        (432, "web_allowance"),
        (400, "web_request_rejected"),
        (500, "web_upstream"),
        (302, "web_response_invalid"),
    ),
)
def test_http_refusal_cannot_be_misclassified_as_ordinary_timeout(
    status: int, code: WebFailure
) -> None:
    returned = reserved().dispatch(NOW).observe(response(status), NOW)
    assert returned.fail(code, NOW).failure == code
    with pytest.raises(ValueError, match="classification"):
        returned.fail("web_timeout", NOW)


@pytest.mark.parametrize("case", ("wrong_call", "future", "before_dispatch"))
def test_settlement_requires_exact_call_and_verified_time(case: str) -> None:
    value = reserved().dispatch(NOW)
    evidence = money(value).model_dump()
    if case == "wrong_call":
        evidence["binding_sha256"] = "f" * 64
    elif case == "future":
        evidence["verified_at"] = DEADLINE + timedelta(seconds=10)
    else:
        evidence["verified_at"] = NOW - timedelta(seconds=1)
    with pytest.raises(ValueError, match="settlement"):
        value.verify_money(
            WebMoneyEvidence.model_validate(evidence),
            DEADLINE + timedelta(seconds=1),
        )


def test_late_response_is_recordable_but_cannot_publish_or_redispatch() -> None:
    snapshot = discovery()
    sent = reserved().dispatch(NOW)
    returned = sent.observe(
        response(size=snapshot.response_bytes, complete=True), DEADLINE
    )
    assert returned.state == "returned" and returned.held_usd_nano == 100
    with pytest.raises(ValueError, match="clock"):
        returned.project(snapshot, DEADLINE)
    with pytest.raises(ValueError, match="repeated"):
        sent.dispatch(NOW)
    with pytest.raises(ValueError, match="clock"):
        sent.observe(response(), NOW - timedelta(seconds=1))


@pytest.mark.parametrize("case", ("bytes", "partial_body", "request", "late_content"))
def test_projection_requires_matching_received_content(case: str) -> None:
    snapshot = discovery()
    observation = response(size=snapshot.response_bytes, complete=True)
    if case == "bytes":
        observation = response(size=1, complete=True)
    elif case == "partial_body":
        observation = response(size=snapshot.response_bytes)
    elif case == "request":
        original = search()
        other = original.model_validate(
            {
                **original.model_dump(),
                "scope": {**original.scope.model_dump(), "subject_id": "comparison"},
            }
        )
        snapshot = project_web_search(
            wire({"query": other.query, "results": []}), other, NOW
        )
        observation = response(size=snapshot.response_bytes, complete=True)
    else:
        snapshot = project_web_search(
            wire({"query": search().query, "results": []}), search(), DEADLINE
        )
        observation = response(size=snapshot.response_bytes, complete=True)
    returned = reserved().dispatch(NOW).observe(observation, NOW)
    with pytest.raises(ValueError, match="projection"):
        returned.project(snapshot, NOW)


def test_mock_extract_preserves_independent_page_and_unknown_accounting() -> None:
    request = discovery().extraction((0, 1))
    journal = reserved(request)
    calls = 0

    async def dispatch(value: WebRequest) -> None:
        nonlocal journal
        assert value == journal.binding.request
        journal = journal.dispatch(NOW)

    async def observe(value: WebObservation) -> None:
        nonlocal journal
        journal = journal.observe(value, NOW)

    def check(value: WebRequest) -> None:
        require_current(journal.binding, request=value)

    def handle(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert journal.state == "dispatched"
        return httpx.Response(
            200,
            json={
                "results": [{"url": request.pages[0].url, "raw_content": "Update."}],
                "failed_results": [
                    {"url": request.pages[1].url, "error": "Unavailable"}
                ],
                "usage": {"credits": 0},
            },
        )

    source = OfficialWebSource(
        request,
        api_key=SecretStr("synthetic-no-authority"),
        deadline=60,
        check=check,
        before_dispatch=dispatch,
        on_response=observe,
        synthetic=True,
        transport=httpx.MockTransport(handle),
        clock=lambda: 0,
        utc_clock=lambda: NOW,
    )
    snapshot = asyncio.run(source.acquire())
    journal = journal.project(snapshot, NOW)
    assert isinstance(journal.snapshot, WebExtractSnapshot)
    assert [page.status for page in journal.snapshot.pages] == [
        "extracted",
        "provider_failed",
    ]
    assert journal.actual_usd_nano is None and journal.held_credits == 1
    with pytest.raises(ValueError, match="replayed"):
        asyncio.run(source.acquire())
    assert calls == 1
