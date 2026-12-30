"""Two standing entries, simulated password guard and transport, no real I/O.

Only the offer wait and the synthetic guard advance time. The runtime owns
the remaining-budget checks, the job and the two separate receipt steps.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from math import ceil
from time import monotonic
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from psycopg import Connection

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_client_confirmation as client
from game_market_intel.api import bff_profile_review as profile
from game_market_intel.api import bff_standing_connection as bridge
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api import bff_standing_exchange as exchange
from game_market_intel.api import bff_standing_name as names
from game_market_intel.api import bff_standing_wait as wait
from game_market_intel.api import bff_trial_runtime as runtime
from game_market_intel.api.bff_delivery_models import ConfirmDelivery
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_provider_query import GameRead, Projection
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.source_budgets import SEARCH_SCOPE_SECONDS
from game_market_intel.storage.postgresql.research_trial import TrialPermissions

if TYPE_CHECKING:
    from test_profile_review import BODY
    from test_standing_profile_wake import _setup
    from test_standing_runtime import Run
else:
    from tests.unit.test_profile_review import BODY
    from tests.unit.test_standing_profile_wake import _setup
    from tests.unit.test_standing_runtime import Run

_S = 1_000_000


@pytest.mark.parametrize(
    "contract",
    (
        "gml-security-v175-review-preparation",
        "gml-security-v176-observation-validity",
        "gml-security-v177-standing-final",
    ),
)
@pytest.mark.parametrize("kind", ("name", "profile"))
@pytest.mark.parametrize(
    "valid_us,wait_us,check_us,refresh_at,accepted,session_s",
    [
        (9 * _S, 0, 0, 0, True, 120),
        (10 * _S - 1, 0, 0, 0, True, 120),
        (10 * _S, 0, 0, 0, True, 120),
        (10 * _S + 1, 0, 0, None, True, 120),
        # Valid at submission, expired during the wait, one new proof.
        (11 * _S, 25 * _S, _S, 25 * _S, True, 120),
        (15 * _S, 25 * _S, _S, 25 * _S, True, 120),
        (24 * _S, 25 * _S, _S, 25 * _S, True, 120),
        (25 * _S, 26 * _S, _S, 26 * _S, True, 120),
        # Either the wake itself or the subsequent recheck consumes the
        # 120 s budget down to 24 s, +/- one microsecond.
        (580 * _S, 96 * _S - 1, 0, None, True, 120),
        (580 * _S, 96 * _S, 0, None, False, 120),
        (580 * _S, 96 * _S + 1, 0, None, False, 120),
        (25 * _S, 95 * _S, _S - 1, 95 * _S, True, 120),
        (25 * _S, 95 * _S, _S, 95 * _S, False, 120),
        (25 * _S, 95 * _S, _S + 1, 95 * _S, False, 120),
        # The login deadline is earlier than the monotonic source budget.
        (11 * _S, 65 * _S, _S - 1, 65 * _S, True, 90),
        (11 * _S, 65 * _S, _S, 65 * _S, False, 90),
        (11 * _S, 65 * _S, _S + 1, 65 * _S, False, 90),
    ],
)
def test_standing_offer_revalidation_margin(
    monkeypatch: pytest.MonkeyPatch,
    contract: str,
    kind: str,
    valid_us: int,
    wait_us: int,
    check_us: int,
    refresh_at: int | None,
    accepted: bool,
    session_s: int,
) -> None:
    run = Run(monkeypatch)
    lane = _setup()
    assert lane.login is not None
    is_name = kind == "name"
    if is_name:
        app = replace(run.app, serial_search=replace(run.connection, intake=True))
        proof, host = run.session, run.host
        admission, permissions = run.admission, run.permissions
    else:
        app = lane.runtime
        proof, host = lane.login, lane.channel.controller
        admission = lane.admission
        permissions = admission.permissions.return_value
        lane.channel.reserved = None
        lane.channel.window = lane.channel.window.model_copy(
            update={"period_seconds": 600}
        )
        hold = igdb_maintenance.IssuanceHold()
        hold.bind(lane.channel.window.pin, audience=lane.runtime.serial_search.audience)
        monkeypatch.setattr(igdb_maintenance, "issuance", hold)

    assert SEARCH_SCOPE_SECONDS == 120
    origin = datetime.now(UTC)
    if session_s < SEARCH_SCOPE_SECONDS:
        proof = replace(proof, idle_deadline=origin + timedelta(seconds=session_s))
        if is_name:
            run.session = proof
    login_end = proof.admission_deadline
    start = ceil(monotonic())
    elapsed = 0
    checks: list[int] = []
    loop = SimpleNamespace(time=lambda: start + elapsed / _S)
    fake = SimpleNamespace(
        get_running_loop=lambda: loop, CancelledError=asyncio.CancelledError
    )
    monkeypatch.setattr(runtime, "asyncio", fake)
    monkeypatch.setattr(profile, "asyncio", fake)
    monkeypatch.setattr(names, "_now", lambda: origin + timedelta(microseconds=elapsed))

    def guard(owner: UUID) -> TrialPermissions:
        nonlocal elapsed, valid_us
        assert owner == proof.owner and current_authorization() is proof
        if valid_us - elapsed <= 10 * _S:
            checks.append(elapsed)
            elapsed += check_us
            valid_us = elapsed + 600 * _S
        return permissions

    admission.permissions.side_effect = guard
    host.contract = contract
    engine = MagicMock(echo=False, hide_parameters=True)
    host.engine = engine
    engine.url.host = "127.0.0.1"
    engine.url.query = {}
    engine.dialect.driver = "psycopg"
    listener = engine.connect.return_value.__enter__.return_value
    listener.in_transaction.return_value = False
    peer = MagicMock(spec=Connection)
    listener.connection.driver_connection = peer
    session = MagicMock()
    db = session.return_value.__enter__.return_value
    for module in (exchange, client):
        monkeypatch.setattr(module, "Session", session)
        monkeypatch.setattr(module, "bind_transaction_authorization", Mock())

    phases: list[str] = []
    task: dict[str, object] = {}
    presented: dict[str, object] = {}

    def scalar(statement: object, params: dict[str, object]) -> object:
        assert elapsed < valid_us and params["owner"] == proof.owner
        if statement is exchange._START:
            phases.append("submit")
            assert params["lane"] == kind
            assert params["deadline"] == origin + timedelta(seconds=session_s)
            task.update(params)
            return 1
        if statement is exchange._PRESENT:
            phases.append("present")
            assert params["parent"] == task["parent"]
            assert params["intent"] == task["intent"]
            presented.update(params)
        else:
            assert statement is client._CONFIRM
            phases.append("confirm")
            assert params["challenge"] == presented["challenge"]
            assert params["receipt"] == presented["expected"]
        return task["deadline"]

    def wake(*, timeout: float, stop_after: int) -> Iterator[SimpleNamespace]:
        nonlocal elapsed
        assert timeout == 0.25 and stop_after == 1
        parent, scope = task["parent"], task["scope"]
        assert isinstance(parent, UUID) and isinstance(scope, str)
        phases.append("wake")
        elapsed += wait_us
        yield SimpleNamespace(channel=wait.channel(scope, parent), payload="")

    db.scalar.side_effect = scalar
    peer.notifies.side_effect = wake
    witness = Mock()
    monkeypatch.setattr(names.Observation, "model_validate_json", lambda _: witness)

    def offer(job: exchange.Job, remaining: Callable[[], float]) -> wait.Handoff:
        handoff = wait.await_offer(job, remaining)
        # Run substitutes the name worker, including its observation callback.
        handoff.observation = "a" * 64
        return handoff

    def read(
        query: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        profile_claim: Callable[[GameRead, str], None],
    ) -> Projection:
        witness.window = lane.channel.window
        witness.intent = query.rights
        witness.lane = "profile"
        witness.ordinal = 1
        witness.evidence.manifest.order.deadline = task["deadline"]
        profile_claim(query, "synthetic profile")
        return lane.read(query, session, permitted)

    monkeypatch.setattr(bridge, "await_offer", offer)
    lane.channel.read.side_effect = read

    async def exercise(reply: delivery.Reply) -> str:
        if is_name:
            result = await app._search_owned(proof.owner, run.original)
            names_seen = NameResult.from_matches(result.matches)
            return names_seen.client_receipt(reply.header())
        shown = await profile.review_profile(
            app,
            proof.owner,
            ProfileRequest.model_validate(BODY),
            source_deadline=loop.time() + SEARCH_SCOPE_SECONDS,
        )
        return delivery.profile_receipt(reply.header(), shown)

    with authorization_scope(proof), delivery.receiving() as reply:
        if accepted:
            receipt = asyncio.run(exercise(reply))
            request = ConfirmDelivery(
                action="confirm_delivery", challenge=reply.header(), receipt=receipt
            )
            assert client.confirm(app, proof.owner, request).challenge == reply.header()
        else:
            with pytest.raises(JointStop) as stop:
                asyncio.run(exercise(reply))
            assert stop.value.reason == "identity_admission"
            assert reply.challenge is None

    assert checks == ([] if refresh_at is None else [refresh_at])
    assert proof.admission_deadline == login_end
    assert elapsed == wait_us + check_us
    if not accepted:
        # A wake with no reserve is rejected before the second guard.
        assert admission.permissions.call_count == (1 if wait_us >= 96 * _S else 2)
    assert phases == ["submit", "wake"] + (["present", "confirm"] if accepted else [])
    assert db.scalar.call_count == (3 if accepted else 1)
    peer.notifies.assert_called_once()
    draws = int(accepted)
    if is_name:
        assert run.admit.call_count == draws
        assert run.events.count("controlled") == run.events.count("wiki") == draws
        run.ordinary.assert_not_awaited()
    else:
        assert lane.channel.read.call_count == draws
        assert lane.admission.discovery.call_count == 2 * draws
        assert not lane.raw.mock_calls and not lane.runtime.client.mock_calls
