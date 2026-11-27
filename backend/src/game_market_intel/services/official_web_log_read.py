"""Bounded authenticated log lookup, separate from paid content collection.

The integration owner must provide the original verified account credential,
its logs entitlement and current accounting-read authority. This adapter neither
grants them nor changes a journal. No public upload, search, retry or plan change.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Callable
from datetime import UTC, datetime

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WEB_LOG_BYTES,
    WEB_LOG_ROWS,
    WebCreditVerification,
    WebLogMissing,
    WebLogUnavailable,
    official_web_log_batch_parameters,
    official_web_log_dates,
    official_web_log_parameters,
    verify_web_log_identity,
    web_log_identity,
)
from game_market_intel.research_reports.web_log_identity import WebLogIdentity

WEB_LOG_SECONDS = 10.0


class OfficialWebLogRead:
    """One read per explicitly admitted reconciliation; no automatic polling.

    The deadline belongs to this accounting lookup, not the expired source call.
    Cancellation, missing/late logs or uncertainty cannot release source risk.
    A separate recovery owner may admit a later lookup with its own authority.
    """

    def __init__(
        self,
        journal: OfficialWebCollectionRecord
        | tuple[OfficialWebCollectionRecord, ...]
        | WebLogIdentity,
        *,
        authenticated_account_sha256: str,
        api_key: Callable[[], SecretStr],
        check: Callable[[], None],
        deadline: float,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if isinstance(journal, WebLogIdentity):
            identity = WebLogIdentity.model_validate_json(journal.model_dump_json())
            self._identities: tuple[WebLogIdentity, ...] = (identity,)
            first, last = official_web_log_dates(
                identity.dispatched_at, identity.completed_at
            )
            self._parameters: dict[str, object] = {
                "limit": WEB_LOG_ROWS,
                "start_date": first,
                "end_date": last,
                "endpoints": [identity.endpoint],
                "filter_by_api_key": True,
            }
        else:
            originals = journal if isinstance(journal, tuple) else (journal,)
            if not 1 <= len(originals) <= 2:
                raise WebLogUnavailable()
            self._parameters = (
                official_web_log_batch_parameters(originals)
                if isinstance(journal, tuple)
                else official_web_log_parameters(journal)
            )
            self._identities = tuple(web_log_identity(row) for row in originals)
        if not math.isfinite(deadline) or any(
            row.account_sha256 != authenticated_account_sha256
            or (row.synthetic and not isinstance(transport, httpx.MockTransport))
            for row in self._identities
        ):
            raise WebLogUnavailable()
        self._account = authenticated_account_sha256
        self._key = api_key
        self._check = check
        self._deadline, self._clock, self._utc = deadline, clock, utc_clock
        self._transport = transport
        self._attempted = False

    def _current(self) -> float:
        # A caller's authority error must not become an ordinary log omission.
        try:
            self._check()
        except httpx.HTTPError:
            raise RuntimeError(
                "Web accounting-read authority is unavailable."
            ) from None
        remaining = self._deadline - self._clock()
        if remaining <= 0:
            raise WebLogUnavailable()
        return min(WEB_LOG_SECONDS, remaining)

    async def read(self) -> WebCreditVerification:
        if len(self._identities) != 1:
            raise WebLogUnavailable()
        body = await self._body()
        result = verify_web_log_identity(
            self._identities[0],
            body,
            authenticated_account_sha256=self._account,
            retrieved_at=self._utc(),
        )
        self._current()
        return result

    async def read_many(self) -> tuple[WebCreditVerification | None, ...]:
        """One HTTP response, independent exact matching for each original call.

        Keep independently valid siblings. Return an all-absent result only
        when each request is missing from a readable log page.
        """
        body = await self._body()
        retrieved_at = self._utc()
        invalid = False
        results: list[WebCreditVerification | None] = []
        for journal in self._identities:
            self._current()
            try:
                result = verify_web_log_identity(
                    journal,
                    body,
                    authenticated_account_sha256=self._account,
                    retrieved_at=retrieved_at,
                )
            except WebLogMissing:
                results.append(None)
            except WebLogUnavailable:
                invalid = True
                results.append(None)
            else:
                results.append(result)
        self._current()
        if invalid and not any(results):
            raise WebLogUnavailable()
        return tuple(results)

    async def _body(self) -> bytes:
        if self._attempted:
            raise WebLogUnavailable()
        self._attempted = True
        self._deadline = min(self._deadline, self._clock() + WEB_LOG_SECONDS)
        seconds = self._current()
        key = self._key().get_secret_value()
        if not 1 <= len(key) <= 4096 or any(not 33 <= ord(c) <= 126 for c in key):
            raise WebLogUnavailable()
        transport = self._transport
        if transport is None:
            transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)
        budget = asyncio.timeout(seconds)
        try:
            async with budget:
                async with httpx.AsyncClient(
                    transport=transport, trust_env=False, follow_redirects=False
                ) as client:
                    self._current()
                    async with client.stream(
                        "POST",
                        "https://api.tavily.com/logs",
                        json=self._parameters,
                        headers={
                            "Authorization": "Bearer " + key,
                            "Accept": "application/json",
                            "Accept-Encoding": "identity",
                        },
                        timeout=seconds,
                    ) as response:
                        self._current()
                        length = response.headers.get("content-length")
                        if (
                            response.status_code != 200
                            or response.headers.get("content-type", "")
                            .split(";")[0]
                            .strip()
                            .lower()
                            != "application/json"
                            or response.headers.get("content-encoding", "identity")
                            .strip()
                            .lower()
                            != "identity"
                            or (
                                length is not None
                                and (
                                    not length.isascii()
                                    or not length.isdecimal()
                                    or len(length) > 10
                                    or int(length) > WEB_LOG_BYTES
                                )
                            )
                        ):
                            raise WebLogUnavailable()
                        body = bytearray()
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            self._current()
                            if len(body) + len(chunk) > WEB_LOG_BYTES:
                                raise WebLogUnavailable()
                            body.extend(chunk)
                        if length is not None and int(length) != len(body):
                            raise WebLogUnavailable()
                        self._current()
                        return bytes(body)
        except TimeoutError:
            if not budget.expired():
                raise
            raise WebLogUnavailable() from None
        except httpx.HTTPError:
            raise WebLogUnavailable() from None
