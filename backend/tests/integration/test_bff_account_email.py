"""Current-account email is private, authorized, bounded and never guessed."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from game_market_intel.storage.account_records import ExternalIdentityRecord

if TYPE_CHECKING:
    from test_bff_session_api import (
        NOW,
        ORIGIN,
        OWNER_A,
        OWNER_B,
        _headers,
        _Memory,
        _safe,
        _Uow,
    )
else:
    from tests.integration.test_bff_session_api import (
        NOW,
        ORIGIN,
        OWNER_A,
        OWNER_B,
        _headers,
        _Memory,
        _safe,
        _Uow,
    )


def identity(
    owner: UUID, email: str | None, *, verified: bool = True
) -> ExternalIdentityRecord:
    return ExternalIdentityRecord(
        UUID(int=owner.int + 1000),
        owner,
        "https://identity.example.test",
        "private-subject",
        email,
        verified,
        NOW,
        NOW,
    )


def test_current_owner_email_has_no_identity_or_credential_leaks() -> None:
    memory = _Memory()
    a, b = memory.seed(OWNER_A, 1), memory.seed(OWNER_B, 2)
    memory.identities[OWNER_A] = (identity(OWNER_A, "first@example.test"),)
    memory.identities[OWNER_B] = (identity(OWNER_B, "second@example.test"),)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        for token, expected, forbidden in (
            (a, "first@example.test", "second@example.test"),
            (b, "second@example.test", "first@example.test"),
        ):
            response = client.get("/api/v1/session", headers=_headers(token))
            _safe(response, a, b, forbidden, "private-subject", "identity.example.test")
            assert response.status_code == 200
            assert response.json()["data"]["account_email"] == expected
            assert all(
                expected not in value for _, value in response.headers.multi_items()
            )
        client.cookies.clear()
        anonymous = client.get("/api/v1/session", headers=_headers())
        _safe(anonymous, a, b, "first@example.test", "second@example.test")
        assert anonymous.json()["data"] == {
            "authenticated": False,
            "session": None,
            "csrf_token": None,
        }


@pytest.mark.parametrize("binding", ["missing", "unverified", "empty", "ambiguous"])
def test_unavailable_or_ambiguous_email_is_not_invented(binding: str) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    value = identity(OWNER_A, "first@example.test")
    memory.identities[OWNER_A] = {
        "missing": (),
        "unverified": (replace(value, email_verified=False),),
        "empty": (replace(value, normalized_email=None),),
        "ambiguous": (value, replace(value, external_identity_id=UUID(int=42))),
    }[binding]
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        response = client.get("/api/v1/session", headers=_headers(token))
        _safe(response, token, "first@example.test")
        assert response.status_code == 200
        assert response.json()["data"]["account_email"] is None


def test_foreign_identity_repository_result_is_refused() -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    memory.identities[OWNER_A] = (identity(OWNER_B, "foreign@example.test"),)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        response = client.get("/api/v1/session", headers=_headers(token))
        _safe(response, token, "foreign@example.test")
        assert response.status_code == 401
        assert "Max-Age=0" in response.headers["set-cookie"]


def test_revocation_between_bootstrap_and_identity_read_blocks_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    memory.identities[OWNER_A] = (identity(OWNER_A, "first@example.test"),)
    original = _Uow.__enter__

    def revoke_before_read(uow: _Uow) -> _Uow:
        if uow.family == "inventory":
            row = memory.rows[UUID(int=1)]
            row.projection = replace(row.projection, revoked_at=NOW)
        return original(uow)

    monkeypatch.setattr(_Uow, "__enter__", revoke_before_read)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        response = client.get("/api/v1/session", headers=_headers(token))
        _safe(response, token, "first@example.test")
        assert response.status_code == 401
        assert not any(event == "inventory.identity" for _, event, _ in memory.calls)


@pytest.mark.parametrize("rotate", [False, True])
def test_identity_read_failure_preserves_rotation_disposition(rotate: bool) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    memory.identities[OWNER_A] = (identity(OWNER_A, "first@example.test"),)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        before = client.get("/api/v1/session", headers=_headers(token))
        csrf = before.json()["data"]["csrf_token"]
        memory.fault = ("inventory", "identity")
        response = client.request(
            "POST" if rotate else "GET",
            "/api/v1/session/rotate" if rotate else "/api/v1/session",
            headers=_headers(token, csrf if rotate else None),
            content=b"{}" if rotate else None,
        )
        _safe(response, token, "first@example.test")
        assert response.status_code == (401 if rotate else 503)
        assert ("set-cookie" in response.headers) is rotate
        assert response.json()["data"] is None
