"""C read route preserves protected HTTP boundaries on pre-C runtimes."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from cryptography.hazmat.primitives.asymmetric import rsa

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


def test_news_read_without_c_schema_has_no_acquisition_or_foreign_access(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        path = BASE + "/" + REPORT + "/news"
        async with report_client(memory, provider) as client:
            assert (await client.get(path, headers=SAME_ORIGIN)).status_code == 401
            owner, _ = await signed_in(client, provider)
            stored = memory.add(owner)
            calls = len(provider.calls)
            response = await client.get(path, headers=SAME_ORIGIN)
            assert response.status_code == 200
            secure(response)
            assert response.json()["data"]["news"] is None
            assert memory.saved[(owner, REPORT)] == stored
            for headers, query in (
                ({**SAME_ORIGIN, "Range": "bytes=0-10"}, ""),
                (SAME_ORIGIN, "?owner=another"),
                ({**SAME_ORIGIN, "Origin": "https://foreign.invalid"}, ""),
                ({**SAME_ORIGIN, "Content-Type": "application/json"}, ""),
            ):
                denied = await client.get(path + query, headers=headers)
                assert denied.status_code in (400, 403)
                secure(denied)
                assert "data" not in denied.json() or denied.json()["data"] is None
            body = await client.request("GET", path, headers=SAME_ORIGIN, content=b"{}")
            assert body.status_code == 400
            assert (await client.post(path, headers=SAME_ORIGIN)).status_code == 405
            assert len(provider.calls) == calls
            await signed_in(client, provider, "synthetic-b")
            foreign = await client.get(path, headers=SAME_ORIGIN)
            assert foreign.status_code == 404
            secure(foreign)

    asyncio.run(run())
