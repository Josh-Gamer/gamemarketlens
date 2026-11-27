"""Exact request-log correlation; no real logs, source calls or USD inference."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WEB_LOG_BYTES,
    WEB_LOG_ROWS,
    WebCreditVerification,
    WebLogMissing,
    WebLogPageIncomplete,
    WebLogUnavailable,
    official_web_log_parameters,
    verify_official_web_credit_log,
)
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import WEB_SEARCH_BYTES
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_official_web_accounting import reserved, response
    from test_official_web_projection import NOW, discovery, search
    from test_official_web_response import REQUEST_ID, body
else:
    from tests.unit.test_official_web_accounting import reserved, response
    from tests.unit.test_official_web_projection import NOW, discovery, search
    from tests.unit.test_official_web_response import REQUEST_ID, body


def journal(
    *, success: bool = False, extract: bool = False
) -> OfficialWebCollectionRecord:
    request = discovery().extraction((0,)) if extract else search()
    raw = body()
    observation = WebResponseObservation(
        status_code=200,
        received_bytes=len(raw),
        body_complete=True,
        elapsed_ms=2,
        receipt=observe_web_response(raw, WEB_SEARCH_BYTES),
    )
    value = (
        reserved(request).dispatch(NOW).observe(observation, NOW + timedelta(seconds=2))
    )
    if success:
        return value.project(
            project_web_search(raw, search(), NOW + timedelta(seconds=1)),
            NOW + timedelta(seconds=2),
        )
    return value.fail("web_response_invalid", NOW + timedelta(seconds=2))


def log_row(**values: object) -> dict[str, object]:
    return {
        "request_id": REQUEST_ID,
        "endpoint": "search",
        "depth": "basic",
        "timestamp": (NOW + timedelta(seconds=1)).isoformat(),
        "credits": 1,
        "api_key": "MASKED_PRIVATE_KEY",
        "response_time": 0.5,
        **values,
    }


def logs(rows: list[object] | None = None, **values: object) -> bytes:
    selected = [log_row()] if rows is None else rows
    return json.dumps(
        {
            "request_id": "separate-log-query",
            "count": len(selected),
            "logs": selected,
            **values,
        }
    ).encode()


def verify(
    saved: OfficialWebCollectionRecord,
    raw: bytes,
    *,
    account: str = "4" * 64,
    at: datetime = NOW + timedelta(seconds=3),
) -> WebCreditVerification:
    return verify_official_web_credit_log(
        saved,
        raw,
        authenticated_account_sha256=account,
        retrieved_at=at,
    )


@pytest.mark.parametrize("success", [False, True])
def test_matched_log_preserves_content_money_and_original_binding(
    success: bool,
) -> None:
    saved = journal(success=success)
    before = canonical(saved)
    raw = logs([log_row(request_id="unrelated", credits=80), log_row()])
    verified = verify(saved, raw)
    assert verified.receipt.binding_sha256 == saved.binding.sha256
    assert verified.evidence.evidence_sha256 == verified.receipt.sha256
    assert verified.log_response_sha256 == hashlib.sha256(raw).hexdigest()
    assert verified.reported_usage_matches is True
    assert "PRIVATE" not in verified.receipt.model_dump_json()
    assert canonical(saved) == before
    settled = saved.verify_credits(verified.evidence, verified.evidence.verified_at)
    assert settled.snapshot == saved.snapshot and settled.failure == saved.failure
    assert settled.actual_usd_nano is None and settled.held_usd_nano == 100
    assert settled.held_credits == 0 and settled.credits is not None


@pytest.mark.parametrize("success", [False, True])
def test_delayed_log_matches_original_dispatch_without_inferring_money(
    success: bool,
) -> None:
    saved = journal(success=success)
    before = canonical(saved)
    assert saved.completed_at is not None
    # A real log carried a timestamp 63.394878s after the local response.
    logged_at = saved.completed_at + timedelta(seconds=63, microseconds=394878)
    verified = verify(
        saved, logs([log_row(timestamp=logged_at.isoformat())]), at=logged_at
    )
    assert verified.receipt.logged_at == logged_at
    assert verified.receipt.supplier_request_id == REQUEST_ID
    assert verified.evidence.binding_sha256 == saved.binding.sha256
    assert canonical(saved) == before
    settled = saved.verify_credits(verified.evidence, logged_at)
    assert settled.snapshot == saved.snapshot and settled.failure == saved.failure
    assert settled.held_credits == 0 and settled.credits is not None
    assert settled.actual_usd_nano is None and settled.held_usd_nano == 100


@pytest.mark.parametrize("mismatch", ["account", "request", "endpoint", "duplicate"])
def test_delayed_log_still_requires_exact_dispatch_identity(mismatch: str) -> None:
    saved = journal()
    before = canonical(saved)
    at = NOW + timedelta(seconds=66)
    row = log_row(timestamp=(at - timedelta(seconds=1)).isoformat())
    if mismatch == "request":
        row["request_id"] = "another-dispatch"
    elif mismatch == "endpoint":
        row["endpoint"] = "extract"
    rows: list[object] = [row, row] if mismatch == "duplicate" else [row]
    account = "a" * 64 if mismatch == "account" else "4" * 64
    with pytest.raises(WebLogUnavailable):
        verify(saved, logs(rows), account=account, at=at)
    assert canonical(saved) == before
    assert saved.credits is None and saved.held_credits == 1
    assert saved.actual_usd_nano is None and saved.held_usd_nano == 100


@pytest.mark.parametrize("credits", [0, 0.2, 1, 2])
def test_zero_fraction_and_overage_are_exact_and_never_usd(
    credits: int | float,
) -> None:
    saved = journal()
    result = verify(saved, logs([log_row(credits=credits)]))
    assert result.evidence.charged_credits == Decimal(str(credits))
    updated = saved.verify_credits(result.evidence, result.evidence.verified_at)
    assert updated.exceeded_quote == (credits > 1)
    assert updated.money is None and updated.actual_usd_nano is None
    assert result.reported_usage_matches == (credits == 1)


def test_identical_log_recovery_does_not_retime_or_duplicate_settlement() -> None:
    first = verify(journal(), logs())
    saved = journal().verify_credits(first.evidence, first.evidence.verified_at)
    later = verify(
        saved,
        logs([log_row(credits=1.0)], request_id="later-query"),
        at=NOW + timedelta(days=2),
    )
    assert later.evidence == first.evidence
    assert later.receipt.sha256 == first.receipt.sha256
    assert saved.verify_credits(later.evidence, NOW + timedelta(days=2)) == saved
    with pytest.raises(WebLogUnavailable):
        verify(saved, logs([log_row(credits=0)]), at=NOW + timedelta(days=2))


def test_lookup_is_key_scoped_finite_and_reuses_original_date_after_expiry() -> None:
    saved = journal(extract=True)
    assert official_web_log_parameters(saved) == {
        "limit": 100,
        "start_date": NOW.date().isoformat(),
        "end_date": (NOW + timedelta(days=1)).date().isoformat(),
        "endpoints": ["extract"],
        "filter_by_api_key": True,
    }
    result = verify(
        saved, logs([log_row(endpoint="extract")]), at=NOW + timedelta(days=2)
    )
    assert result.receipt.endpoint == "extract"
    assert result.evidence.binding_sha256 == saved.binding.sha256


@pytest.mark.parametrize(
    "changes",
    [
        {"request_id": "wrong"},
        {"endpoint": "extract"},
        {"depth": "advanced"},
        {"credits": None},
        {"credits": True},
        {"credits": "1"},
        {"credits": -1},
        {"credits": 1001},
        {"credits": float("nan")},
        {"credits": float("inf")},
        {"timestamp": None},
        {"timestamp": NOW.replace(tzinfo=None).isoformat()},
        {"timestamp": (NOW - timedelta(seconds=1)).isoformat()},
        {"timestamp": (NOW + timedelta(seconds=3, microseconds=1)).isoformat()},
    ],
)
def test_untrusted_or_mismatched_row_cannot_release_unknown_hold(
    changes: dict[str, object],
) -> None:
    saved = journal()
    before = canonical(saved)
    with pytest.raises(WebLogUnavailable, match="Exact supplier request"):
        verify(saved, logs([log_row(**changes)]))
    assert canonical(saved) == before
    assert saved.credits is None and saved.held_credits == 1


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{",
        b"[]",
        b'{"logs":[],"logs":[]}',
        logs([]),
        logs([log_row(), log_row()]),
        logs(count=True),
        logs(count=2),
        logs(request_id=REQUEST_ID),
        logs(request_id="bad\nID"),
        logs([log_row()] * (WEB_LOG_ROWS + 1)),
        b"x" * (WEB_LOG_BYTES + 1),
    ],
    ids=[
        "empty",
        "malformed",
        "array",
        "duplicate-key",
        "missing-row",
        "duplicate-row",
        "boolean-count",
        "wrong-count",
        "original-call-id",
        "invalid-log-id",
        "too-many-rows",
        "oversize",
    ],
)
def test_missing_duplicate_truncated_or_invalid_logs_are_not_zero(raw: bytes) -> None:
    with pytest.raises(WebLogUnavailable):
        verify(journal(), raw)


@pytest.mark.parametrize(
    ("page", "error"),
    [
        (logs([]), WebLogMissing),
        (logs([], count=2), WebLogPageIncomplete),
        (logs(has_more=True), WebLogPageIncomplete),
        (logs(next_cursor="next"), WebLogPageIncomplete),
        (logs([log_row()] * WEB_LOG_ROWS), WebLogPageIncomplete),
        (logs(count=0), WebLogUnavailable),
    ],
)
def test_readback_distinguishes_absence_from_partial_page(
    page: bytes, error: type[WebLogUnavailable]
) -> None:
    with pytest.raises(error) as caught:
        verify(journal(), page)
    assert type(caught.value) is error


def test_wrong_account_or_stale_observation_is_refused() -> None:
    with pytest.raises(WebLogUnavailable):
        verify(journal(), logs(), account="a" * 64)
    with pytest.raises(WebLogUnavailable):
        verify(journal(), logs(), at=NOW)
    with pytest.raises(WebLogUnavailable):
        verify(journal(), logs(), at=NOW.replace(tzinfo=None))


@pytest.mark.parametrize("state", ["reserved", "dispatched", "legacy", "tampered"])
def test_no_invented_correlation_for_old_or_invalid_records(state: str) -> None:
    saved = reserved()
    if state == "dispatched":
        saved = saved.dispatch(NOW)
    elif state == "legacy":
        saved = saved.dispatch(NOW).observe(response(200, size=2, complete=True), NOW)
    elif state == "tampered":
        saved = journal().model_copy(update={"dispatched_at": None})
    for operation in (
        lambda: official_web_log_parameters(saved),
        lambda: verify(saved, logs()),
    ):
        with pytest.raises(WebLogUnavailable):
            operation()


def test_missing_request_id_is_not_recovered_by_matching_time_or_usage() -> None:
    saved = journal()
    observation = saved.observation
    assert isinstance(observation, WebResponseObservation)
    missing = observation.receipt.model_copy(
        update={"request_id": None, "request_id_status": "not_reported"}
    )
    saved = OfficialWebCollectionRecord.model_validate_json(
        canonical(
            saved.model_copy(
                update={
                    "observation": observation.model_copy(update={"receipt": missing}),
                }
            )
        )
    )
    with pytest.raises(WebLogUnavailable):
        verify(saved, logs())
