"""The single opt-in machine route; no browser-cookie or CSRF exemption."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import APIRouter, Request
from starlette.responses import JSONResponse, Response

from game_market_intel.api.bff_http_common import SECURITY_HEADERS
from game_market_intel.authentication.password_recovery_security import (
    MAX_BODY_BYTES,
    PATH,
    PasswordChangeConfiguration,
    PasswordChangeRejected,
    authenticate_password_change,
)
from game_market_intel.storage.postgresql.password_recovery_gateway import (
    PasswordRecoveryGateway,
    PasswordRecoveryUnavailable,
)


class PasswordNotificationAdmission:
    """Per-process maximum two active requests, burst four, twelve per minute."""

    def __init__(self) -> None:
        self.active = 0
        self.tokens = 4.0
        self.previous: float | None = None

    def enter(self, stamp: float) -> bool:
        if self.previous is not None:
            self.tokens = min(4.0, self.tokens + max(0.0, stamp - self.previous) / 5)
        self.previous = stamp
        if self.active >= 2 or self.tokens < 1:
            return False
        self.tokens -= 1
        self.active += 1
        return True


def _response(status: int) -> Response:
    return JSONResponse(
        {"status": "received" if status == 200 else "unavailable"},
        status_code=status,
        headers=dict(SECURITY_HEADERS),
    )


def build_password_change_router(
    configuration: PasswordChangeConfiguration,
    gateway: Callable[[], PasswordRecoveryGateway],
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> APIRouter:
    router = APIRouter()
    admission = PasswordNotificationAdmission()

    @router.post(PATH)
    async def password_change(request: Request) -> Response:
        loop = asyncio.get_running_loop()
        began = loop.time()
        if not admission.enter(began):
            return _response(429)
        try:
            deadline = began + 8
            received_at = clock()
            body = bytearray()
            async with asyncio.timeout_at(min(deadline - 0.5, began + 2)):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > MAX_BODY_BYTES:
                        raise PasswordChangeRejected()
                    body.extend(chunk)
            scope = request.scope
            event = authenticate_password_change(
                configuration=configuration,
                method=scope["method"],
                scheme=scope["scheme"],
                path=scope["path"],
                raw_path=scope.get("raw_path", b""),
                query=scope.get("query_string", b""),
                root_path=scope.get("root_path", ""),
                headers=scope["headers"],
                body=bytes(body),
                received_at=received_at,
            )
            outcome = await gateway().apply(event, deadline)
            return _response(
                503 if outcome == "inactive" else 409 if outcome == "conflict" else 200
            )
        except PasswordChangeRejected:
            return _response(400)
        except (TimeoutError, PasswordRecoveryUnavailable):
            return _response(503)
        except Exception:
            return _response(503)
        finally:
            admission.active -= 1

    return router
