"""Normal session and CSRF binding for the local reservation review."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH

if TYPE_CHECKING:
    from test_bff_administration_http import key as key
    from test_bff_administration_incidents import administrator, auth, enabled
else:
    from tests.unit.test_bff_administration_http import key as key
    from tests.unit.test_bff_administration_incidents import (
        administrator,
        auth,
        enabled,
    )

REQUEST = UUID(int=73)
PAGE = {"request_id": str(REQUEST), "page": 1}
STATUS = "risk-review-status"
WRITE = "risk-review"
RECEIPT = {
    **PAGE,
    "state": "complete",
    "started_at": "2026-10-11T01:00:00Z",
    "observed_at": "2026-10-11T01:00:01Z",
    "reviewed": 2,
    "posted": 1,
    "exceptions": 0,
    "remaining": 1,
    "cap": 4000,
    "held": 100,
    "available": 3900,
    "released": 80,
}


@pytest.mark.parametrize(
    "case,operation,status",
    [
        ("posting", WRITE, 200),
        ("missing", STATUS, 200),
        ("bound", STATUS, 200),
        ("latest", STATUS, 200),
        ("predecessor", WRITE, 404),
        ("predecessor", STATUS, 404),
        ("ordinary", WRITE, 403),
        ("ordinary", STATUS, 403),
        ("csrf", WRITE, 403),
        ("origin", WRITE, 403),
        ("invalid_page", WRITE, 400),
        ("forged_amount", WRITE, 400),
        ("forged_actor", STATUS, 400),
        ("different_request", STATUS, 503),
        ("different_page", WRITE, 503),
        ("missing_release", WRITE, 503),
    ],
)
def test_reservation_review_boundary(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    case: str,
    operation: str,
    status: int,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(
            monkeypatch, key, risk_inventory=case != "predecessor"
        )
        data: dict[str, object] = dict(PAGE) if operation == WRITE else {}
        data["request_id"] = str(REQUEST)
        saved = dict(RECEIPT)
        if case == "latest":
            data.clear()
        elif case == "invalid_page":
            data["page"] = 0
        elif case == "forged_amount":
            data["released"] = 99
        elif case == "forged_actor":
            data["owner"] = str(UUID(int=42))
        elif case == "different_request":
            saved["request_id"] = str(UUID(int=81))
        elif case == "different_page":
            saved["page"] = 2
        elif case == "missing_release":
            del saved["released"]
        factory.return_value.scalar.return_value = None if case == "missing" else saved
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            if case != "ordinary":
                administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            if case == "csrf":
                del headers["X-GMI-CSRF"]
            if case == "origin":
                headers["Origin"] = "https://foreign.example.invalid"
            before = [row.projection for row in memory.rows.values()]
            provider_calls = len(provider.calls)
            result = await client.post(
                f"{INCIDENT_PATH}/{operation}", headers=headers, json=data
            )
            assert result.status_code == status, result.text
            assert result.headers["cache-control"] == "no-store"
            assert "set-cookie" not in result.headers
            assert [row.projection for row in memory.rows.values()] == before
            assert len(provider.calls) == provider_calls
            if status in {400, 403, 404}:
                factory.assert_not_called()
                return
            factory.assert_called_once()
            statement, bound = factory.return_value.scalar.call_args.args
            assert bound["owner"] == before[0].user_id
            assert bound["request"] == (None if case == "latest" else REQUEST)
            if operation == WRITE:
                assert bound["page"] == 1
                assert "gmi.review_administration_risk(" in str(statement)
            else:
                assert "gmi.read_administration_risk_review(" in str(statement)
            if status == 200:
                assert result.json()["data"] == {
                    "receipt": None if case == "missing" else RECEIPT
                }
            else:
                scope = factory.return_value.begin.return_value
                assert scope.__exit__.call_args.args[0] is not None

    asyncio.run(run())
