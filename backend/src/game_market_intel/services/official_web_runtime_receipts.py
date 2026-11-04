"""Explicit-account, bounded Logs receipts for the existing owned handoff.

The configured account is independently verified deployment authority, never a
hash copied from a request or a journal. One key-scoped read per completion;
missing logs preserve liability. This adapter grants no collection or USD value.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from datetime import UTC, datetime

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebLogUnavailable,
)
from game_market_intel.services.official_web_accounting_handoff import (
    VerifiedWebReceipts,
)
from game_market_intel.services.official_web_log_read import (
    WEB_LOG_SECONDS,
    OfficialWebLogRead,
)


class BoundedOfficialWebReceipts:
    def __init__(
        self,
        *,
        account_sha256: str,
        api_key: Callable[[], SecretStr],
        transport: Callable[[], httpx.AsyncBaseTransport] | None = None,
        clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if re.fullmatch(r"[0-9a-f]{64}", account_sha256) is None:
            raise ResearchCostUnavailable()
        self._account, self._key = account_sha256, api_key
        self._transport, self._clock, self._utc = transport, clock, utc_clock

    async def read(
        self,
        journal: OfficialWebCollectionRecord,
        *,
        check: Callable[[], None],
    ) -> VerifiedWebReceipts:
        check()
        if (
            journal.binding.supplier_quote.account_sha256 != self._account
            or journal.binding.supplier_quote.synthetic != (self._transport is not None)
        ):
            raise ResearchCostUnavailable()
        try:
            reader = OfficialWebLogRead(
                journal,
                authenticated_account_sha256=self._account,
                api_key=self._key,
                check=check,
                deadline=self._clock() + WEB_LOG_SECONDS,
                transport=self._transport() if self._transport is not None else None,
                clock=self._clock,
                utc_clock=self._utc,
            )
            credits = await reader.read()
        except WebLogUnavailable:
            # Absent, delayed or conflicting accounting never means zero USD or
            # zero credits. The caller retains the exact existing reservation.
            check()
            return VerifiedWebReceipts()
        check()
        return VerifiedWebReceipts(credits=credits)
