"""Tie one browser command to synthetic model transport and ledger evidence."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.responses import Response

from game_market_intel.api import bff_quality_study as study
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)

if TYPE_CHECKING:
    from test_experiment_dispatch_diagnostics import _Port
else:
    from tests.unit.test_experiment_dispatch_diagnostics import _Port

_PRIVATE = "synthetic-wire-private"
_PATH = "/api/v1/quality-study"


@pytest.mark.parametrize("fault", ["", "timeout"])
def test_study_wire_correlation_and_replay(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, fault: str
) -> None:
    app, runtime, server = FastAPI(), Mock(), _Port(fault)
    lines: list[str] = []
    observer = BffResearchObservation(lines.append)
    monkeypatch.setattr(study, "_OBSERVATION", observer)
    now = server.s.now
    context = SafeAuthenticatedSessionContext(
        uuid4(),
        "user",
        uuid4(),
        now,
        now,
        now + timedelta(minutes=5),
        now + timedelta(hours=1),
    )
    guard = runtime.authentication.session.mutation_guard.authorize
    guard.return_value = SessionMutationAuthorizationResult(
        "authorized", "retain_cookie", context
    )
    metadata = SessionMutationRequestMetadata(
        "POST", None, None, None, "application/json", _PRIVATE, _PRIVATE, uuid4()
    )

    def handle(
        command: object,
        user: UUID,
        session: UUID,
        verify: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> dict[str, str]:
        assert (user, session) == (context.user_id, context.session_id)
        monkeypatch.setattr(server, "authorize", verify)
        return {"status": server.invoke(server.action)}

    runtime.strategy.controlled_study.handle.side_effect = handle

    @app.post(_PATH)
    async def endpoint(request: Request) -> Response:
        return await study.quality_study_request(
            request, runtime, metadata, int(request.headers["content-length"])
        )

    first, replay = str(uuid4()), str(uuid4())
    body = {
        "experiment": "controlled-pair-v1",
        "action": "advance",
        "ticket": str(uuid4()),
        "expected": "b" * 64,
        "registration": "a" * 64,
    }

    def observe(request: httpx.Request) -> None:
        assert "X-GML-Request-ID" not in request.headers
        request.headers["Authorization"] = "Bearer " + _PRIVATE
        observer.model_request(request)

    with (
        httpx.Client(
            transport=httpx.MockTransport(server.handle),
            event_hooks={"request": [observe]},
            trust_env=False,
        ) as wire,
        TestClient(RequestDiagnostics(app, lines.append)) as browser,
    ):
        monkeypatch.setattr(server, "handle", wire.send)

        def submit(reference: str, expected: str) -> None:
            reply = browser.post(
                _PATH, json=body, headers={"X-GML-Request-ID": reference}
            )
            assert reply.status_code == 200
            assert reply.headers["X-GML-Request-ID"] == reference
            assert reply.json()["data"] == {"status": expected}

        submit(first, "unknown" if fault else "answered")
        journal = server.read()
        submit(replay, "unknown")
        assert server.read() == journal

    assert server.calls == ["POST"] and len(server.issued) == 1
    assert len(journal.steps[0].ledger.postings) == (1 if fault else 2)
    rows = [json.loads(line) for line in lines]
    for event in ("request_started", "study_turn_ms", "request_finished"):
        assert [r["request_id"] for r in rows if r["event"] == event] == [first, replay]
    (attempt,) = [r for r in rows if r["event"] == "http_attempt"]
    assert attempt["request_id"] == first and attempt["category"] == "openai.responses"
    initial, repeated = [r["samples"] for r in rows if r["event"] == "study_turn_ms"]
    phases = {phase: outcome for _, phase, _, outcome in initial}
    assert phases["model_issue"] == phases["model_confirm"] == "ok"
    assert phases["model_wire"] == ("timeout" if fault else "ok")
    assert all(phase != "model_wire" for _, phase, _, _ in repeated)
    stops = [m for m in caplog.messages if m.startswith("study_model_stop")]
    assert len(stops) == (2 if fault else 1)
    if fault:
        assert f"request_id={first}" in stops[0]
        assert "first_stop=model_wire " in stops[0]
        assert "reason=timeout " in stops[0] and "model_settle" not in phases
    else:
        assert phases["model_seen"] == phases["model_settle_readback"] == "ok"
    assert f"request_id={replay}" in stops[-1]
    assert "first_stop=model_reservation " in stops[-1]
    for hidden in (
        _PRIVATE,
        "synthetic private error",
        "resp_synthetic",
        str(context.user_id),
        str(context.session_id),
        str(server.action.proposal.operation),
        str(server.issued[0]),
        body["ticket"],
    ):
        assert hidden not in caplog.text + "".join(lines)
