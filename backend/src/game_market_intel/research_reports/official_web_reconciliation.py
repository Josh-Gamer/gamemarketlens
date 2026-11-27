"""Match a separate authenticated supplier log to one saved web dispatch.

This is an internal accounting boundary, not an upload or public API. The caller
must obtain the body from the documented Logs endpoint using the original
verified supplier account/key and key-scoped query below. Raw response usage,
public pricing and caller-supplied log files are not accounting authority.
No HTTP, database mutation, USD settlement or execution permission occurs here.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal, cast

from pydantic import Field, field_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.web_log_identity import WebLogIdentity
from game_market_intel.sources.itad_prices import bounded_json
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebResponseObservation

WEB_LOG_BYTES = 131_072
WEB_LOG_ROWS = 100


class WebLogUnavailable(ValueError):
    def __init__(self) -> None:
        super().__init__("Exact supplier request accounting is unavailable.")


class WebLogMissing(WebLogUnavailable):
    """The complete returned page contains no row for the original request."""


class WebLogPageIncomplete(WebLogUnavailable):
    """The bounded page cannot establish absence or a unique match."""


class WebRequestLogReceipt(Closed):
    """Only the matched accounting row; unrelated keys/logs are not retained."""

    version: Literal["official-web-request-log-v1"] = "official-web-request-log-v1"
    binding_sha256: Hash
    account_sha256: Hash
    source_response_sha256: Hash
    supplier_request_id: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$"
    )
    endpoint: Literal["search", "extract"]
    depth: Literal["basic"] = "basic"
    logged_at: datetime
    charged_credits: Decimal = Field(ge=0, le=1000, allow_inf_nan=False)
    _utc = field_validator("logged_at")(utc)

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))


@dataclass(frozen=True, slots=True, repr=False)
class WebCreditVerification:
    receipt: WebRequestLogReceipt
    evidence: WebCreditEvidence
    log_response_sha256: str
    reported_usage_matches: bool | None


def _call(
    journal: OfficialWebCollectionRecord,
) -> tuple[OfficialWebCollectionRecord, WebResponseObservation]:
    try:
        checked = OfficialWebCollectionRecord.model_validate_json(
            journal.model_dump_json()
        )
        observation = checked.observation
        if (
            checked.dispatched_at is None
            or not isinstance(observation, WebResponseObservation)
            or observation.receipt.request_id_status != "reported"
        ):
            raise WebLogUnavailable()
        return checked, observation
    except (ValueError, TypeError):
        raise WebLogUnavailable() from None


def official_web_log_dates(start: datetime, end: datetime) -> tuple[str, str]:
    """Cover the whole dispatch day; date filters are not accounting authority."""
    first, last = utc(start), utc(end)
    if first > last:
        raise WebLogUnavailable()
    try:
        through = last.date() + timedelta(days=1)
    except OverflowError:
        raise WebLogUnavailable() from None
    return first.date().isoformat(), through.isoformat()


def official_web_log_parameters(
    journal: OfficialWebCollectionRecord,
) -> dict[str, object]:
    """One finite query, not an endless scan or a request to recollect a page."""
    checked, _ = _call(journal)
    assert checked.dispatched_at is not None
    first, last = official_web_log_dates(
        checked.dispatched_at, checked.completed_at or checked.updated_at
    )
    return {
        "limit": WEB_LOG_ROWS,
        "start_date": first,
        "end_date": last,
        "endpoints": [
            "search"
            if isinstance(checked.binding.request, OfficialWebSearch)
            else "extract"
        ],
        "filter_by_api_key": True,
    }


def official_web_log_batch_parameters(
    journals: tuple[OfficialWebCollectionRecord, ...],
) -> dict[str, object]:
    """Read one product's search/extract logs together, never an account scan.

    The original source clocks and holds remain unchanged. A later durable
    accounting owner must separately authorize each bounded lookup.
    """
    if not 1 <= len(journals) <= 2:
        raise WebLogUnavailable()
    checked = tuple(_call(row)[0] for row in journals)
    first = checked[0].binding
    identities = set()
    operations = set()
    endpoints: list[str] = []
    starts: list[str] = []
    ends: list[str] = []
    for row in checked:
        binding = row.binding
        if (
            row.state != "finished"
            or binding.context != first.context
            or binding.parent_execution_sha256 != first.parent_execution_sha256
            or binding.policy_sha256 != first.policy_sha256
            or binding.supplier_quote.account_sha256
            != first.supplier_quote.account_sha256
            or binding.supplier_quote.synthetic != first.supplier_quote.synthetic
            or (binding.session_id, binding.worker_id, binding.fence)
            != (first.session_id, first.worker_id, first.fence)
        ):
            raise WebLogUnavailable()
        _, observation = _call(row)
        parameters = official_web_log_parameters(row)
        endpoint = (
            "search" if isinstance(binding.request, OfficialWebSearch) else "extract"
        )
        identity = observation.receipt.request_id
        if (
            identity in identities
            or binding.operation_id in operations
            or endpoint in endpoints
        ):
            raise WebLogUnavailable()
        identities.add(identity)
        operations.add(binding.operation_id)
        endpoints.append(endpoint)
        starts.append(str(parameters["start_date"]))
        ends.append(str(parameters["end_date"]))
    return {
        "limit": WEB_LOG_ROWS,
        "start_date": min(starts),
        "end_date": max(ends),
        "endpoints": sorted(endpoints),
        "filter_by_api_key": True,
    }


def verify_official_web_credit_log(
    journal: OfficialWebCollectionRecord,
    body: bytes,
    *,
    authenticated_account_sha256: str,
    retrieved_at: datetime,
) -> WebCreditVerification:
    """Verify exact ID/account/endpoint/time, without inferring actual money.

    Unavailable, truncated or conflicting logs leave the old hold untouched.
    A verified zero applies only to credits. Supplier overages are retained rather
    than clamped to the quote. Re-reading an identical row reuses the original
    verification timestamp; it cannot rewrite an existing settlement.
    """
    return verify_web_log_identity(
        web_log_identity(journal),
        body,
        authenticated_account_sha256=authenticated_account_sha256,
        retrieved_at=retrieved_at,
    )


def web_log_identity(journal: OfficialWebCollectionRecord) -> WebLogIdentity:
    checked, observation = _call(journal)
    assert checked.dispatched_at is not None
    assert observation.receipt.request_id is not None
    return WebLogIdentity(
        binding_sha256=checked.binding.sha256,
        account_sha256=checked.binding.supplier_quote.account_sha256,
        source_response_sha256=observation.receipt.response_sha256,
        supplier_request_id=observation.receipt.request_id,
        endpoint=(
            "search"
            if isinstance(checked.binding.request, OfficialWebSearch)
            else "extract"
        ),
        synthetic=checked.binding.supplier_quote.synthetic,
        updated_at=checked.updated_at,
        dispatched_at=checked.dispatched_at,
        completed_at=checked.completed_at or checked.updated_at,
        credits=checked.credits,
        reported_credits=observation.receipt.usage.reported_credits,
    )


def verify_web_log_identity(
    identity: WebLogIdentity,
    body: bytes,
    *,
    authenticated_account_sha256: str,
    retrieved_at: datetime,
) -> WebCreditVerification:
    try:
        if (
            authenticated_account_sha256 != identity.account_sha256
            or utc(retrieved_at) < identity.updated_at
            or type(body) is not bytes
            or not 0 < len(body) <= WEB_LOG_BYTES
        ):
            raise WebLogUnavailable()
        payload = bounded_json(
            body,
            maximum_items=WEB_LOG_ROWS,
            maximum_nodes=2048,
            maximum_string_characters=2048,
        )
        if type(payload) is not dict:
            raise WebLogUnavailable()
        rows, count, log_id = (
            payload.get("logs"),
            payload.get("count"),
            payload.get("request_id"),
        )
        if (
            type(rows) is not list
            or len(rows) > WEB_LOG_ROWS
            or type(count) is not int
            or count < len(rows)
            or type(log_id) is not str
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", log_id) is None
            or log_id == identity.supplier_request_id
        ):
            raise WebLogUnavailable()
        if (
            count > len(rows)
            or len(rows) == WEB_LOG_ROWS
            or payload.get("has_more") not in (None, False)
            or payload.get("next_cursor") not in (None, "")
            or payload.get("next_page") not in (None, False)
        ):
            raise WebLogPageIncomplete()
        matches = [
            entry
            for entry in rows
            if type(entry) is dict
            and entry.get("request_id") == identity.supplier_request_id
        ]
        if not matches and all(
            isinstance(item, dict)
            and isinstance(item.get("request_id"), str)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", item["request_id"])
            for item in rows
        ):
            raise WebLogMissing()
        if len(matches) != 1:
            raise WebLogUnavailable()
        row = matches[0]
        endpoint = identity.endpoint
        amount, stamp = row.get("credits"), row.get("timestamp")
        if (
            row.get("endpoint") != endpoint
            or row.get("depth") != "basic"
            or type(amount) not in (int, Decimal)
            or type(stamp) is not str
        ):
            raise WebLogUnavailable()
        logged_at = utc(datetime.fromisoformat(stamp))
        # Supplier log timestamps can follow the local HTTP completion. Match
        # the exact dispatch identity above and bound both clocks by retrieval.
        if not (
            identity.dispatched_at <= identity.completed_at <= retrieved_at
            and identity.dispatched_at <= logged_at <= retrieved_at
        ):
            raise WebLogUnavailable()
        receipt = WebRequestLogReceipt(
            binding_sha256=identity.binding_sha256,
            account_sha256=authenticated_account_sha256,
            source_response_sha256=identity.source_response_sha256,
            supplier_request_id=identity.supplier_request_id,
            endpoint=endpoint,
            logged_at=logged_at,
            charged_credits=Decimal(cast(int | Decimal, amount)).normalize(),
        )
        evidence = WebCreditEvidence(
            binding_sha256=identity.binding_sha256,
            evidence_sha256=receipt.sha256,
            charged_credits=receipt.charged_credits,
            verified_at=retrieved_at,
        )
        if identity.credits is not None:
            previous = identity.credits
            if (
                previous.evidence_sha256 != evidence.evidence_sha256
                or previous.charged_credits != evidence.charged_credits
            ):
                raise WebLogUnavailable()
            evidence = previous
        reported = identity.reported_credits
        return WebCreditVerification(
            receipt,
            evidence,
            hashlib.sha256(body).hexdigest(),
            None if reported is None else reported == receipt.charged_credits,
        )
    except (WebLogMissing, WebLogPageIncomplete):
        raise
    except (ValueError, TypeError, OverflowError):
        raise WebLogUnavailable() from None
