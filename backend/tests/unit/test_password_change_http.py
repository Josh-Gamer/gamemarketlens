"""ASGI authentication before persistence, exact route and disabled composition."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from game_market_intel.api.bff_application_config import (
    BffApplicationConfigurationError,
    load_bff_application_configuration,
)
from game_market_intel.api.bff_password_change_http import build_password_change_router
from game_market_intel.api.bff_password_config import password_configuration
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.password_recovery_security import (
    PATH,
    PasswordChangeConfiguration,
    VerifiedPasswordChange,
    signing_bytes,
)
from game_market_intel.storage.postgresql.password_recovery_gateway import (
    PasswordRecoveryGateway,
    PasswordRecoveryUnavailable,
)

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
else:
    from tests.unit.test_bff_application_config import synthetic_configuration

NOW = datetime(2026, 9, 21, 12, tzinfo=UTC)
CONFIG = PasswordChangeConfiguration(
    "https://provider.example.invalid/",
    "https://gmi.example.invalid",
    "tenant",
    "connection",
    "key1",
    b"P" * 32,
)


def signed() -> tuple[bytes, dict[str, str]]:
    body = json.dumps(
        {
            "v": 1,
            "issuer": CONFIG.issuer,
            "tenant": CONFIG.tenant,
            "connection_id": CONFIG.connection_id,
            "connection_strategy": "auth0",
            "subject": "auth0|synthetic",
            "last_password_reset": None,
        },
        separators=(",", ":"),
    ).encode()
    delivery = str(uuid4())
    sent = str(int(NOW.timestamp()))
    signature = hmac.new(
        CONFIG.key,
        signing_bytes(
            origin=CONFIG.target_origin,
            key_id=CONFIG.key_id,
            sent_at=sent,
            delivery_id=delivery,
            digest=hashlib.sha256(body).hexdigest(),
        ),
        hashlib.sha256,
    ).hexdigest()
    return body, {
        "content-type": "application/json",
        "content-length": str(len(body)),
        "x-gmi-delivery-id": delivery,
        "x-gmi-sent-at": sent,
        "x-gmi-key-id": CONFIG.key_id,
        "x-gmi-signature": "v1=" + signature,
    }


class Gateway:
    def __init__(self, outcome: str = "applied") -> None:
        self.outcome = outcome
        self.calls: list[VerifiedPasswordChange] = []
        self.acquisitions = 0

    def get(self) -> PasswordRecoveryGateway:
        self.acquisitions += 1
        return cast(PasswordRecoveryGateway, self)

    async def apply(self, event: VerifiedPasswordChange, deadline: float) -> str:
        assert 0 < deadline - asyncio.get_running_loop().time() <= 8
        self.calls.append(event)
        if self.outcome == "unavailable":
            raise PasswordRecoveryUnavailable()
        return self.outcome


def app_for(gateway: Gateway) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(
        build_password_change_router(
            CONFIG,
            gateway.get,
            clock=lambda: NOW,
        )
    )
    return app


@pytest.mark.parametrize(
    "outcome,status",
    [
        ("applied", 200),
        ("stale", 200),
        ("unknown_identity", 200),
        ("unorderable", 200),
        ("account_unavailable", 200),
        ("conflict", 409),
        ("inactive", 503),
        ("unavailable", 503),
    ],
)
def test_notification_receipts_have_generic_nonprivate_response(
    outcome: str,
    status: int,
) -> None:
    gateway = Gateway(outcome)

    async def run() -> None:
        body, headers = signed()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app_for(gateway)),
            base_url=CONFIG.target_origin,
        ) as client:
            response = await client.post(PATH, content=body, headers=headers)
        assert response.status_code == status
        assert response.json() == {
            "status": "received" if status == 200 else "unavailable",
        }
        assert "set-cookie" not in response.headers
        assert response.headers["cache-control"] == "no-store"

    asyncio.run(run())
    assert gateway.acquisitions == len(gateway.calls) == 1


@pytest.mark.parametrize(
    "kind",
    [
        "signature",
        "host",
        "path",
        "method",
        "query",
        "body",
        "cookie",
        "duplicate_signature",
        "duplicate_length",
        "transfer_encoding",
        "oversize",
    ],
)
def test_invalid_http_never_acquires_database_gateway(kind: str) -> None:
    gateway = Gateway()

    async def run() -> None:
        body, values = signed()
        headers = list(values.items())
        path, method = PATH, "POST"
        if kind == "signature":
            headers = [
                (k, "v1=" + "0" * 64 if k == "x-gmi-signature" else v)
                for k, v in headers
            ]
        elif kind == "host":
            headers.append(("host", "other.example.invalid"))
        elif kind == "path":
            path += "/"
        elif kind == "method":
            method = "GET"
        elif kind == "query":
            path += "?owner=untrusted"
        elif kind == "body":
            body = b"x" * len(body)
        elif kind == "cookie":
            headers.append(("cookie", "gmi=untrusted"))
        elif kind == "duplicate_signature":
            headers.append(("x-gmi-signature", values["x-gmi-signature"]))
        elif kind == "duplicate_length":
            headers.append(("content-length", str(len(body))))
        elif kind == "transfer_encoding":
            headers.append(("transfer-encoding", "chunked"))
        elif kind == "oversize":
            body = b"x" * 4097
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app_for(gateway)),
            base_url=CONFIG.target_origin,
        ) as client:
            response = await client.request(
                method,
                path,
                content=body,
                headers=headers,
            )
        assert response.status_code in {400, 404, 405, 307}
        assert "set-cookie" not in response.headers

    asyncio.run(run())
    assert gateway.acquisitions == 0 and gateway.calls == []


def candidate() -> dict[str, str]:
    result = synthetic_configuration()
    result["GMI_BFF_ISSUER"] += "/"
    result.update(
        {
            "GMI_BFF_PASSWORD_RECOVERY_MODE": "candidate",
            "GMI_BFF_PASSWORD_TENANT": "synthetic-tenant",
            "GMI_BFF_PASSWORD_KEY_ID": "password1",
            "GMI_BFF_PASSWORD_HMAC_KEY": base64.urlsafe_b64encode(b"P" * 32)
            .rstrip(b"=")
            .decode(),
            "GMI_BFF_PASSWORD_DATABASE_URL": "postgresql+psycopg://receiver:synthetic@localhost/task_db"
            "?sslmode=disable&connect_timeout=5",
        }
    )
    return result


def test_receiver_connect_uses_five_second_ceiling_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gateway = PasswordRecoveryGateway(
        SecretStr(
            "postgresql+psycopg://receiver:synthetic@localhost/task_db"
            "?sslmode=disable&connect_timeout=5"
        ),
        CONFIG,
    )
    attempts = 0

    async def unavailable(**kwargs: object) -> None:
        nonlocal attempts
        attempts += 1
        assert kwargs["connect_timeout"] == 5
        raise TimeoutError

    monkeypatch.setattr("psycopg.AsyncConnection.connect", unavailable)

    async def run() -> None:
        with pytest.raises(PasswordRecoveryUnavailable):
            await gateway.apply(
                cast(VerifiedPasswordChange, None),
                asyncio.get_running_loop().time() + 8,
            )

    asyncio.run(run())
    assert attempts == 1


def test_candidate_adds_receiver_and_owner_notices_and_disabled_has_none() -> None:
    enabled = create_protected_app(candidate())
    baseline = create_protected_app(synthetic_configuration())
    disabled = create_protected_app({})

    def inventory(app: FastAPI) -> set[tuple[str, str]]:
        return {
            (method.upper(), path)
            for path, methods in app.openapi()["paths"].items()
            for method in methods
        }

    assert ("POST", "/api/v1/quality-study") in inventory(baseline)
    assert ("POST", "/api/v1/quality-study/valley-quotes") in inventory(baseline)
    assert len(inventory(enabled)) == 52
    assert len(inventory(baseline)) == 49
    assert ("POST", "/api/v1/reports/{report_id}/market-comparison") in inventory(
        baseline
    )
    assert ("POST", "/api/v1/reports/{report_id}/news/review") in inventory(baseline)
    assert ("GET", "/api/v1/reports/{report_id}/news") in inventory(baseline)
    assert ("GET", "/api/v1/reports/{report_id}/artwork") in inventory(baseline)
    assert ("POST", "/api/v1/reports/{report_id}/artwork") in inventory(baseline)
    assert {
        ("GET", "/api/v1/research-products"),
        ("POST", "/api/v1/research-products/{request_id}/cancel"),
        ("POST", "/api/v1/research-products/{request_id}/reauthorize"),
    } <= inventory(baseline)
    assert not any("/administration" in path for _, path in inventory(enabled))
    assert ("GET", "/api/v1/research-products/{request_id}") in inventory(baseline)
    assert ("GET", "/api/v1/reports/{report_id}/strategy") in inventory(baseline)
    assert ("POST", "/api/v1/reports/{report_id}/strategy") in inventory(baseline)
    assert ("POST", "/api/v1/reports/{report_id}/pdf") in inventory(baseline)
    assert ("POST", "/api/v1/reports/{report_id}/presentation") in inventory(baseline)
    assert inventory(enabled) - inventory(baseline) == {
        ("POST", PATH),
        ("POST", "/api/v1/account/allowance-notices/read"),
        ("POST", "/api/v1/account/allowance-notices/acknowledge"),
    }
    assert inventory(disabled) == set()


class OnlyMode(Mapping[str, str]):
    def __getitem__(self, key: str) -> str:
        assert key == "GMI_BFF_PASSWORD_RECOVERY_MODE"
        return "disabled"

    def __iter__(self) -> Iterator[str]:
        raise AssertionError("Disabled mode must not enumerate secrets.")

    def __len__(self) -> int:
        raise AssertionError("Disabled mode must not inspect secrets.")


def test_disabled_password_mode_never_reads_secret_fields() -> None:
    assert password_configuration(OnlyMode(), {}) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("GMI_BFF_PASSWORD_RECOVERY_MODE", "active"),
        ("GMI_BFF_PASSWORD_TENANT", ""),
        ("GMI_BFF_PASSWORD_KEY_ID", "bad key"),
        ("GMI_BFF_PASSWORD_HMAC_KEY", "P" * 44),
        (
            "GMI_BFF_PASSWORD_DATABASE_URL",
            "postgresql+psycopg://receiver:synthetic@localhost/task_db"
            "?sslmode=disable&connect_timeout=2",
        ),
        (
            "GMI_BFF_PASSWORD_DATABASE_URL",
            "postgresql+psycopg://auth_app:synthetic@localhost/task_db"
            "?sslmode=disable&connect_timeout=5",
        ),
        (
            "GMI_BFF_PASSWORD_DATABASE_URL",
            "postgresql+psycopg://receiver:synthetic@other.invalid/task_db"
            "?sslmode=disable&connect_timeout=5",
        ),
    ],
)
def test_candidate_configuration_is_finite_independent_and_bound(
    field: str,
    value: str,
) -> None:
    values = candidate()
    values[field] = value
    with pytest.raises(BffApplicationConfigurationError):
        load_bff_application_configuration(values)
