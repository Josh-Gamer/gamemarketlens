"""SC12-compatible strategy route uses only existing owner-bound report reads."""

from __future__ import annotations

import asyncio
import hashlib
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


def test_closed_strategy_preserves_owner_reads_and_never_executes(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        path = BASE + "/" + REPORT + "/strategy"
        async with report_client(memory, provider) as client:
            assert (await client.get(path, headers=SAME_ORIGIN)).status_code == 401
            owner, csrf = await signed_in(client, provider)
            stored = memory.add(owner)
            assert memory.report_runtime is not None
            assert memory.report_runtime.strategy is None
            calls = len(provider.calls)
            response = await client.get(path, headers=SAME_ORIGIN)
            assert response.status_code == 200
            secure(response)
            data = response.json()["data"]
            assert data["state"] == "closed"
            assert data["analysis"] is None and data["cost"] is None
            assert data["execution_available"] is False
            original = hashlib.sha256(stored.report_json_bytes).hexdigest()
            assert data["original_sha256"] == original
            request = {
                "request": {
                    "purpose": "Synthetic closed-path proof",
                    "as_of": "2026-10-05T18:00:00Z",
                    "platform": "Windows",
                    "region": "US",
                    "selections": [
                        {
                            "report_id": REPORT,
                            "original_sha256": original,
                            "role": "target",
                            "selection_reason": "Explicit synthetic target",
                        }
                    ],
                },
                "prior_attempt": None,
            }
            rejected = await client.post(
                path, json=request, headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            )
            assert rejected.status_code == 503
            secure(rejected)
            assert len(provider.calls) == calls
            assert memory.saved[(owner, REPORT)] == stored
            await signed_in(client, provider, "synthetic-b")
            assert (await client.get(path, headers=SAME_ORIGIN)).status_code == 404

    asyncio.run(run())
