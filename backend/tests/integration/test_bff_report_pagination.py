"""Authenticated bounded report paging; no providers, SQL or real accounts."""

from __future__ import annotations

import asyncio
import base64
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_report_cursor import decode_cursor
from game_market_intel.product_policy import AccountProductPolicy

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        fixture_detail,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        fixture_detail,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


def seed(memory: ReportMemory, owner: UUID, count: int) -> None:
    sample = fixture_detail()
    for index in range(count):
        identifier = f"report-{index:012x}"
        memory.add(
            owner,
            replace(
                sample,
                report=replace(
                    sample.report, report_id=identifier, root_report_id=identifier
                ),
            ),
        )


def test_pages_capacity_deleted_position_revocation_and_other_owner(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.product_policies[owner] = AccountProductPolicy(owner, True, True)
            seed(memory, owner, 12)  # Same timestamps exercise the report-ID tie break.
            provider_calls = len(provider.calls)
            capacity = await client.get(BASE + "?view=capacity", headers=SAME_ORIGIN)
            assert capacity.status_code == 200
            assert set(capacity.json()["data"]) == {"active_count", "retention"}
            assert capacity.json()["data"]["active_count"] == 12
            assert capacity.json()["data"]["retention"]["retention_limit"] is None
            response = await client.get(BASE, headers=SAME_ORIGIN)
            first = response.json()["data"]
            secure(response)
            assert len(first["reports"]) == 5 and first["active_count"] == 12
            cursor = first["next_cursor"]
            assert decode_cursor(cursor).report_id == first["reports"][-1]["report_id"]
            deleted = await client.request(
                "DELETE",
                BASE + "/" + decode_cursor(cursor).report_id,
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json={},
            )
            assert deleted.status_code == 200
            second = await client.get(BASE + "?after=" + cursor, headers=SAME_ORIGIN)
            assert second.status_code == 200
            data = second.json()["data"]
            assert len(data["reports"]) == 5 and data["active_count"] == 11
            final = await client.get(
                BASE + "?after=" + data["next_cursor"], headers=SAME_ORIGIN
            )
            last = final.json()["data"]
            assert len(last["reports"]) == 2 and last["next_cursor"] is None
            identifiers = [
                r["report_id"] for page in (first, data, last) for r in page["reports"]
            ]
            assert identifiers == [f"report-{index:012x}" for index in range(12)]
            assert len(provider.calls) == provider_calls
            memory.product_policies[owner] = AccountProductPolicy(owner, False, True)
            revoked = await client.get(BASE + "?view=capacity", headers=SAME_ORIGIN)
            assert revoked.json()["data"]["active_count"] == 11
            assert revoked.json()["data"]["retention"]["retention_limit"] == 5
            assert (await client.get(BASE, headers=SAME_ORIGIN)).status_code == 200
            other, _ = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            isolated = await client.get(BASE + "?after=" + cursor, headers=SAME_ORIGIN)
            assert isolated.status_code == 200
            assert isolated.json()["data"]["reports"] == []
            assert isolated.json()["data"]["active_count"] == 0
            assert isolated.json()["data"]["retention"]["retention_limit"] == 5

    asyncio.run(run())


def test_malformed_paging_never_reaches_authentication_or_report_repository(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            await signed_in(client, provider)
            invalid_id = (
                base64.urlsafe_b64encode(
                    b"1|2026-10-03T01:02:03.000000+00:00|../private"
                )
                .decode()
                .rstrip("=")
            )
            queries = (
                "after=",
                "after=a",
                "after=" + "a" * 81,
                "after=abc=",
                "after=abc&after=def",
                "view=capacity&after=abc",
                "after=%2Fprivate",
                "after=" + invalid_id,
            )
            before = (len(memory.calls), len(memory.report_calls), len(provider.calls))
            for query in queries:
                response = await client.get(BASE + "?" + query, headers=SAME_ORIGIN)
                assert response.status_code == 400
                assert response.json()["errors"] == [{"code": "invalid_request"}]
                secure(response)
            assert (
                len(memory.calls),
                len(memory.report_calls),
                len(provider.calls),
            ) == before

    asyncio.run(run())
