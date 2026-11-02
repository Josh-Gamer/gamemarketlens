"""Independent fictional invoices/logs for a full-worker accounting proof.

Only isolated fixtures import this module. Zero USD below is explicit sample
invoice data, not a conclusion from quotes, usage, public pricing or production.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.official_web_accounting_handoff import (
    VerifiedWebReceipts,
)
from game_market_intel.services.official_web_log_read import OfficialWebLogRead
from tools.verification.event_product_pipeline_fixture import EventSources


class AccountedEventSources(EventSources):
    delayed_log_timestamps = False
    assessed_budget = False

    def __init__(self):
        super().__init__()
        self.invoices = {}
        self.receipt_reads = []

    def transport(self, stream):
        original = super().transport(stream)
        if stream != "official_web":
            return original

        async def response(request):
            result = await original.handle_async_request(request)
            assert result.status_code == 200
            request_id = "fictional-" + uuid4().hex
            body = result.json()
            body["request_id"] = request_id
            self.invoices[request_id] = dict(
                request_id=request_id,
                account_sha256="4" * 64,
                endpoint=request.url.path.strip("/"),
                timestamp=datetime.now(UTC).isoformat(),
                charged_credits=1,
                actual_usd_nano=0,
                invoice_id="fictional-invoice-" + request_id,
            )
            return httpx.Response(200, json=body)

        return httpx.MockTransport(response)

    async def read(self, journal, *, check):
        check()
        assert journal.state == "finished" and journal.observation is not None
        request_id = journal.observation.receipt.request_id
        assert request_id in self.invoices and request_id not in self.receipt_reads
        invoice = self.invoices[request_id]
        assert (
            invoice["account_sha256"] == journal.binding.supplier_quote.account_sha256
        )
        self.receipt_reads.append(request_id)

        def logs(request):
            assert request.url == "https://api.tavily.com/logs"
            assert request.headers["authorization"] == "Bearer synthetic-web-key"
            query = json.loads(request.content)
            assert query["filter_by_api_key"] is True and query["limit"] == 100
            assert query["endpoints"] == [invoice["endpoint"]]
            log_stamp = (
                datetime.now(UTC).isoformat()
                if self.delayed_log_timestamps
                else invoice["timestamp"]
            )
            if self.delayed_log_timestamps:
                assert datetime.fromisoformat(log_stamp) > journal.completed_at
            return httpx.Response(
                200,
                json=dict(
                    request_id="fictional-log-query",
                    count=1,
                    logs=[
                        dict(
                            request_id=request_id,
                            endpoint=invoice["endpoint"],
                            depth="basic",
                            timestamp=log_stamp,
                            credits=invoice["charged_credits"],
                            api_key="synthetic-masked",
                        )
                    ],
                ),
            )

        verification = await OfficialWebLogRead(
            journal,
            authenticated_account_sha256=invoice["account_sha256"],
            api_key=lambda: SecretStr("synthetic-web-key"),
            check=check,
            deadline=monotonic() + 10,
            transport=httpx.MockTransport(logs),
        ).read()
        return VerifiedWebReceipts(
            # The assessed case supplies only independent Logs, never USD.
            money=(
                None
                if self.assessed_budget
                else WebMoneyEvidence(
                    binding_sha256=journal.binding.sha256,
                    evidence_sha256=fingerprint(invoice),
                    actual_usd_nano=invoice["actual_usd_nano"],
                    verified_at=datetime.now(UTC),
                )
            ),
            credits=verification,
        )
