"""Bounded preparation readiness; no product clock or provider policy changes."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class StartupReadiness:
    """Observe the real application's ASGI lifespan, never an open TCP port."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.ready = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def observed(message: Message) -> None:
            event = message["type"]
            if event == "lifespan.startup.complete":
                self.ready = True
            elif event in {
                "lifespan.startup.failed",
                "lifespan.shutdown.complete",
                "lifespan.shutdown.failed",
            }:
                self.ready = False
            await send(message)

        try:
            await self.app(
                scope, receive, observed if scope["type"] == "lifespan" else send
            )
        except BaseException:
            if scope["type"] == "lifespan":
                self.ready = False
            raise


def wait_ready(
    *,
    started: float,
    timeout: float,
    state: Callable[[float], dict[str, bool]],
    request: Callable[[str, float], int | None],
    clock: Callable[[], float] = time.monotonic,
    pause: Callable[[float], None] = time.sleep,
) -> list[dict[str, Any]]:
    """One shared preparation deadline includes launch, inspection and HTTP."""
    assert 0 < timeout <= 60
    deadline = started + timeout
    probes: list[dict[str, Any]] = []
    while (remaining := deadline - clock()) > 0:
        observed = state(min(remaining, 5.0))
        if not observed["running"] or observed["fatal"]:
            raise AssertionError(
                "Application preparation exited or reported fatal startup."
            )
        if (remaining := deadline - clock()) <= 0:
            break
        ready = request("/health/ready", min(2.0, remaining))
        probes.append(dict(phase="readiness", status=ready, elapsed=clock() - started))
        if ready == 204 and (remaining := deadline - clock()) > 0:
            # A 200 may describe an anonymous session. This proves only endpoint
            # readiness; each scenario separately asserts private access or refusal.
            session_status = request("/api/v1/session", min(2.0, remaining))
            probes.append(
                dict(
                    phase="session_endpoint",
                    status=session_status,
                    elapsed=clock() - started,
                )
            )
            if session_status == 200 and clock() < deadline:
                return probes
            if session_status not in {None, 200, 503}:
                raise AssertionError("Prepared application session endpoint failed.")
        if ready not in {None, 204, 503}:
            raise AssertionError("Application readiness route is unavailable.")
        if (remaining := deadline - clock()) > 0:
            pause(min(0.5, remaining))
    raise AssertionError(
        "Preparation readiness deadline exceeded: " + json.dumps(probes)
    )
