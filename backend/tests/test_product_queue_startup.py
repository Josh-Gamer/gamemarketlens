"""Preparation cannot pass on TCP availability, expired time or failed lifespan."""

import asyncio
from typing import Any

import pytest
from starlette.types import Message, Receive, Scope, Send

from tools.verification.product_queue_startup import StartupReadiness, wait_ready


class Probe:
    def __init__(self) -> None:
        self.now = 4.0
        self.ready_at = 36.0
        self.running = True
        self.fatal = False
        self.auth = 200
        self.route_exists = True
        self.calls: list[str] = []

    def pause(self, seconds: float) -> None:
        self.now += seconds

    def state(self, seconds: float) -> dict[str, bool]:
        assert 0 < seconds <= 5
        return dict(running=self.running, fatal=self.fatal)

    def request(self, path: str, seconds: float) -> int:
        assert 0 < seconds <= 2
        self.calls.append(path)
        if path == "/health/ready":
            if not self.route_exists:
                return 404
            return 204 if self.now >= self.ready_at else 503
        return self.auth

    def wait(self, timeout: float = 60) -> list[dict[str, Any]]:
        return wait_ready(
            started=0,
            timeout=timeout,
            state=self.state,
            request=self.request,
            clock=lambda: self.now,
            pause=self.pause,
        )


def test_sixty_second_candidate_requires_real_readiness_then_private_session() -> None:
    probe = Probe()
    rows = probe.wait()
    assert probe.now == 36
    assert rows[-2]["status"] == 204 and rows[-1]["status"] == 200
    assert probe.calls[-2:] == ["/health/ready", "/api/v1/session"]


def test_original_thirty_second_failure_is_not_renamed_as_a_pass() -> None:
    probe = Probe()
    with pytest.raises(AssertionError, match="deadline exceeded"):
        probe.wait(30)
    assert probe.now == 30 and "/api/v1/session" not in probe.calls


def test_still_not_ready_at_sixty_stops_without_extending_again() -> None:
    probe = Probe()
    probe.ready_at = 61
    with pytest.raises(AssertionError, match="deadline exceeded"):
        probe.wait()
    assert probe.now == 60 and "/api/v1/session" not in probe.calls


@pytest.mark.parametrize("fault", ("exited", "fatal", "unauthorized", "missing_route"))
def test_explicit_preparation_failure_stops_immediately(fault: str) -> None:
    probe = Probe()
    probe.ready_at = 0
    if fault == "exited":
        probe.running = False
    elif fault == "fatal":
        probe.fatal = True
    elif fault == "unauthorized":
        probe.auth = 401
    else:
        probe.route_exists = False
    with pytest.raises(AssertionError):
        probe.wait()
    assert probe.now == 4


def test_launch_time_is_inside_the_shared_bound() -> None:
    probe = Probe()
    probe.now = 60
    with pytest.raises(AssertionError, match="deadline exceeded"):
        probe.wait()
    assert probe.calls == []


@pytest.mark.parametrize("terminal", ("complete", "failed", "raise"))
def test_lifespan_readiness_tracks_real_startup_and_shutdown(terminal: str) -> None:
    observations = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        observations.append(wrapped.ready)
        if terminal == "failed":
            await send({"type": "lifespan.startup.failed", "message": "synthetic"})
            observations.append(wrapped.ready)
            return
        await send({"type": "lifespan.startup.complete"})
        observations.append(wrapped.ready)
        if terminal == "raise":
            raise RuntimeError("synthetic")
        await send({"type": "lifespan.shutdown.complete"})
        observations.append(wrapped.ready)

    async def receive() -> Message:
        return {"type": "lifespan.startup"}

    async def send(message: Message) -> None:
        pass

    wrapped = StartupReadiness(app)
    if terminal == "raise":
        with pytest.raises(RuntimeError, match="synthetic"):
            asyncio.run(wrapped({"type": "lifespan"}, receive, send))
    else:
        asyncio.run(wrapped({"type": "lifespan"}, receive, send))
    assert observations[0] is False and wrapped.ready is False
    assert observations[1] is (terminal != "failed")
