"""One signed signal and one matching original-login wait, per receiver."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.responses import Response, StreamingResponse
from starlette.types import Message

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api import bff_choice_ready as ready
from game_market_intel.api import bff_direct_research_http as http
from game_market_intel.api import bff_standing_ready as gate
from game_market_intel.api.bff_choice_endpoint import Receiver
from game_market_intel.api.bff_choice_qualification import CheckedRow, title_pin
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_research_http_common import _Input
from game_market_intel.api.bff_standing_handoff import ServiceRound
from game_market_intel.api.bff_standing_requests import Requests
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    from test_standing_requests import _bound
    from test_standing_runtime import Run
else:
    from tests.unit.test_standing_requests import _bound
    from tests.unit.test_standing_runtime import Run


@pytest.mark.parametrize(
    "fault", ["normal", "late", "stopped", "login", "send", "expired", "wrong"]
)
def test_prebound_service(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    run = Run(monkeypatch)
    anchor = run.now
    monkeypatch.setattr(gate, "monotonic", lambda: (run.now - anchor).total_seconds())
    original, runtime, context = _bound(run, 1, 31)
    service = original._binding
    assert type(service) is ServiceRound and service.wait
    signer = Ed25519PrivateKey.generate()
    receiver = Receiver(
        "https://example.org",
        signer.public_key().public_bytes_raw().hex(),
        service.wait.plan,
        now=lambda: run.now,
        wait=service.wait,
    )
    relay = receiver.bind(service, lambda: run.allowed)
    original.close()
    controller = replace(run.connection.controller, choice_relay=relay)
    run.connection = replace(run.connection, controller=controller)
    runtime._trial = replace(run.app, serial_search=run.connection)
    requests = Mock(spec=Requests)
    requests.start.return_value.acknowledge = AsyncMock(return_value=Response(b"ok"))
    replies: list[Message] = []
    observed = receiver.receipt()

    @asynccontextmanager
    async def borrow() -> AsyncIterator[BffDirectResearchRuntime]:
        yield runtime

    async def sent(item: Message) -> None:
        replies.append(item)

    async def lost(item: Message) -> None:
        if item["type"] == "http.response.body":
            raise OSError

    async def step(number: int) -> None:
        operation: Literal["search", "prepare_trial"]
        if number == 1:
            operation = "search"
            body = run.original.model_dump_json().encode()
        else:
            operation = "prepare_trial"
            # Only the already confirmed, still retained third choice is eligible.
            challenge, candidate, approval = "0" + "1" * 63, "idc-" + "1" * 12, "2" * 64
            row = CheckedRow(
                uuid4(), challenge, 7, candidate, title_pin(7, "Synthetic"), approval
            )
            receiver._next = 4
            relay._slot = 3
            relay._confirmed = True
            relay._list = (challenge, ((7, candidate),))
            relay._checked = row
            relay._selection_end = run.now + timedelta(minutes=5)
            body = json.dumps(
                {
                    "action": "review_profile",
                    "igdb_id": 7,
                    "selected_title": "Synthetic",
                    "selection": {
                        "challenge": challenge,
                        "candidate": candidate,
                        "qualification": approval,
                    },
                }
            ).encode()
        key = uuid4()
        value = _Input(Mock(), None, key)

        async def issue(action: str, data: bytes) -> Response:
            with authorization_scope():
                return await http._standing(
                    requests, borrow, runtime, value, operation, action, data
                )

        wait = json.dumps(
            {
                "action": "standing_ready",
                "step": number,
                "intent": sha256(body).hexdigest(),
            },
            separators=(",", ":"),
        ).encode()
        stream = await issue("ready-v1", wait)
        assert isinstance(stream, StreamingResponse)
        assert stream.headers["X-GML-Standing-Ready"] == "pair-ms-v1"
        assert stream.headers["Cache-Control"] == "no-store"
        iterator = aiter(stream.body_iterator)
        assert await anext(iterator) == b" "
        with pytest.raises(Unconfirmed):
            await issue("ready-v1", wait)
        if number == 1:
            run.now += timedelta(seconds=105 if fault == "late" else 31)
            pulse = presence.frame(observed, 1, run.now, run.now + presence.LIFE)
            await receiver.respond(signer.sign(pulse) + pulse, sent)
        lease = receiver._presence
        assert lease is not None
        before = lease._until
        with pytest.raises(Unconfirmed):
            await issue("submit-v1", body)
        if number == 1:
            requests.start.assert_not_called()
        # Preserve the subsecond boundary even after a long prebound wait.
        end = run.now + timedelta(seconds=7, microseconds=499_999)
        message = ready.message(observed, number, run.now, end)
        frame = signer.sign(message) + message
        if fault == "send":
            with pytest.raises(OSError):
                await receiver.respond(frame, lost)
            with pytest.raises(StopAsyncIteration):
                await anext(iterator)
            return
        await receiver.respond(frame, sent)
        assert lease._until == before
        assert replies[-1]["body"] == ready.acknowledgement(message)
        with pytest.raises(Unconfirmed):
            await receiver.respond(frame, sent)
        if fault == "stopped":
            receiver.close()
        elif fault == "login":
            guard = runtime.history.authentication.session.mutation_guard
            guard.authorize.return_value = replace(
                guard.authorize.return_value,
                context=replace(context, session_id=uuid4()),
            )
        if fault in ("stopped", "login"):
            with pytest.raises((StopAsyncIteration, Unconfirmed)):
                await anext(iterator)
            return
        # The first wait can be long. Only the actual post-signing
        # budget left after server checks may reach the original page.
        run.now += timedelta(seconds=3, microseconds=250_000)
        encoded = await anext(iterator)
        assert isinstance(encoded, bytes)
        ms = timedelta(milliseconds=1)
        epoch = datetime(1970, 1, 1, tzinfo=UTC)
        until = (end - epoch) // ms
        cut = epoch + until * ms
        payload = json.loads(encoded)
        remaining = payload["until"][1]
        assert type(remaining) is int and 0 <= (cut - run.now) // ms - remaining <= 1
        assert payload == {
            "step": number,
            "request": str(key),
            "until": [until, remaining],
        }
        with pytest.raises(StopAsyncIteration):
            await anext(iterator)
        if fault == "expired":
            run.now = cut
        if fault in ("expired", "wrong"):
            with pytest.raises(Unconfirmed):
                await issue("submit-v1", body + b" " if fault == "wrong" else body)
            return
        assert (await issue("submit-v1", body)).body == b"ok"
        with pytest.raises(Unconfirmed):
            await issue("submit-v1", body)

    async def exercise() -> None:
        try:
            await step(1)
            if fault in ("normal", "late"):
                await step(4)
                assert [c.args[2] for c in requests.start.call_args_list] == [1, 4]
            else:
                requests.start.assert_not_called()
        finally:
            receiver.close()

    asyncio.run(exercise())
