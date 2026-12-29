"""Exact lookup response rules. No current identity, session or provider."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_lookup_exchange as exchange
from game_market_intel.api.bff_lookup_exchange import grant, matched, validated
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.authentication.password_revalidation_scope import check_deadline
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.transport import (
    HttpxIgdbIdentityTransport,
    IdentityHttpResponse,
)
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

if TYPE_CHECKING:
    from test_experiment_turn import Memory
    from test_password_revalidation_capacity import CONFIG, URL
else:
    from tests.unit.test_experiment_turn import Memory
    from tests.unit.test_password_revalidation_capacity import CONFIG, URL


def reply(data: object, code: int = 200) -> IdentityHttpResponse:
    return IdentityHttpResponse(
        code, "application/json", None, json.dumps(data).encode()
    )


def test_hold_must_be_installed_and_match_the_independent_reference() -> None:
    hold = igdb_maintenance.IssuanceHold()
    assert not hold.matches("a" * 64)
    receipt = json.loads(hold.bind("a" * 64))
    assert not hold.matches("a" * 64)
    assert hold.matches(receipt["reference"]) and hold.held()


@pytest.mark.parametrize("stall", ["session", "after_session"])
@pytest.mark.parametrize("phase", ["validating", "querying"])
def test_image_turn_preserves_cleanup_when_session_check_runs_out_of_time(
    monkeypatch: pytest.MonkeyPatch,
    phase: Literal["validating", "querying"],
    stall: str,
) -> None:
    book = Memory("image")
    book.issue()
    book.seal()
    if phase == "querying":
        book.advance("validating")
        book.advance("validated")
    reserve = book.turn.assignment.ticket.cleanup_seconds
    book.change(source_end=book.state.at + timedelta(seconds=reserve + 1))
    register = Mock(read=book.read)
    spec = register.store.manifest
    spec.order.application = book.turn.application
    spec.assignment = book.turn.assignment
    spec.order.clearance = "a" * 64
    job = GameRead(
        purpose="image",
        owner=book.turn.assignment.account,
        trial=uuid4(),
        parent=uuid4(),
        slot=0,
        rights="b" * 64,
        until=book.state.at + timedelta(seconds=reserve + 1),
        game=1,
        target=1,
        visual_permit=uuid4(),
        visual_proof="c" * 64,
        visual_channel="prepared",
        wide=True,
        images=1,
    )
    spec.order.subject, spec.order.request = job.game, job.request
    spec.clearance.decision = Mock(
        purpose="image", feature="image", identity_proof=job.key
    )
    channel = exchange.Exchange(register, book.turn.review, "fixture", product=job)
    gateway = PasswordRevalidationGateway(URL, CONFIG, Mock())
    limits: list[float] = []
    events: list[str] = []

    async def wait(binding: tuple[object, ...], cutoff: float) -> dict[str, str]:
        limits.append(cutoff - monotonic())
        if stall == "session":
            await asyncio.sleep(5)
        return {"outcome": "fresh"}

    def active() -> bool:
        if book.egress.locked():
            try:
                gateway.ensure(book.turn.assignment.account)
                events.append("fresh")
                # Model a synchronous admission transaction after revalidation.
                sleep(max(0, check_deadline(10) - monotonic()) + 0.03)
            finally:
                events.append("joined" if book.egress.locked() else "escaped")
        return True

    def wire(request: httpx.Request) -> httpx.Response:
        events.append(request.url.path)
        return httpx.Response(200, json={})

    class LocalWire(HttpxIgdbIdentityTransport):
        def __init__(
            self, on_request: Callable[[httpx.Request], Awaitable[None]] | None = None
        ) -> None:
            super().__init__(on_request, transport=httpx.MockTransport(wire))

    monkeypatch.setattr(exchange, "HttpxIgdbIdentityTransport", LocalWire)
    monkeypatch.setattr(exchange.Exchange, "_turn", lambda _: book.turn)
    monkeypatch.setattr(igdb_maintenance.issuance, "matches", lambda _: True)
    monkeypatch.setattr(gateway, "_claim", wait)
    try:
        with pytest.raises(Unconfirmed):
            channel.send(phase, "fixture", active=active, receive=Mock())
        marker = book.state
        assert marker.journal.events[-1].phase == phase
        expected = ["joined"] if stall == "session" else ["fresh", "joined"]
        assert not book.egress.locked() and events == expected
        assert len(limits) == 1 and 0 < limits[0] <= 1
        assert check_deadline(90) > monotonic() + 30
        with pytest.raises(Unconfirmed):
            channel.send(phase, "fixture", active=active, receive=Mock())
        assert book.state == marker
        book.state = marker.model_copy(update={"at": marker.at + timedelta(seconds=1)})
        book.advance("cleanup")
        channel.send("revoking", "fixture", active=lambda: False, receive=Mock())
        book.advance("closed")
        assert book.state.journal.events[-1].phase == "closed"
        assert events == [*expected, "/oauth2/revoke"]
    finally:
        gateway.close()


def test_scoped_grant_and_same_application_only() -> None:
    data = {"token_type": "bearer", "expires_in": 91, "access_token": "synthetic"}
    value = grant(reply(data))
    assert value.lifetime == 91 and value.value == b"synthetic"
    assert "synthetic" not in repr(value)
    with pytest.raises(Unconfirmed):
        grant(reply(data, 302))
    check = {"client_id": "fixture", "expires_in": 84, "scopes": None}
    assert validated(reply(check), "fixture") == 84
    with pytest.raises(IdentityServiceError):
        validated(reply(check), "other")
    with pytest.raises(Unconfirmed):
        validated(reply({**check, "scopes": ["extra"]}), "fixture")
    with pytest.raises(IdentityServiceError):
        validated(reply({**check, "user_id": "foreign"}), "fixture")


@pytest.mark.parametrize(
    "change",
    [
        {"platforms": []},
        {"platforms": [{"name": "Mac"}]},
        {"game_type": {"type": "Expansion"}},
        {"game_type": {"type": "Game"}},
        {"version_title": "Demo"},
        {"parent_game": {"id": 23, "name": "Parent"}},
        {"name": "Synthetic Meadow 2"},
    ],
)
def test_only_one_exact_windows_base_game(change: dict[str, object]) -> None:
    base = {
        "id": 27,
        "name": "Synthetic Meadow",
        "game_type": {"type": "Main Game"},
        "platforms": [{"name": "PC (Microsoft Windows)"}],
    }
    now = datetime(2026, 1, 1, tzinfo=UTC)
    assert matched(reply([base]), 27, "Synthetic Meadow", now)
    assert not matched(reply([{**base, **change}]), 27, "Synthetic Meadow", now)
    assert not matched(reply([]), 27, "Synthetic Meadow", now)
