"""Synthetic session, two name intents and separate observation/source clocks."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import replace
from datetime import datetime, timedelta
from functools import partial
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api import bff_standing_connection as bridge
from game_market_intel.api import bff_trial_runtime as runtime
from game_market_intel.api.bff_choice_endpoint import ChoiceEndpoint, Receiver
from game_market_intel.api.bff_lookup_exchange import name_pin
from game_market_intel.api.bff_lookup_host import Search
from game_market_intel.api.bff_provider_window import Window
from game_market_intel.api.bff_standing_exchange import Job, Submitted
from game_market_intel.api.bff_standing_handoff import ChoiceRelay, ServiceRound
from game_market_intel.api.bff_standing_name import name_fence, owner_pin
from game_market_intel.api.bff_standing_wait import Handoff
from game_market_intel.api.bff_tenth_wait import (
    SC184,
    SC185,
    SC186,
    SC187,
    SC188,
    SC189,
    TenthWait,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    import test_bff_session_api as sessions
    from test_standing_runtime import Run
else:
    from tests.integration import test_bff_session_api as sessions
    from tests.unit.test_standing_runtime import Run

_FIRST = GameIdentityMatchResolveRequest(game_name="Synthetic A")
_THIRD = GameIdentityMatchResolveRequest(game_name="Synthetic B")


def _pin(query: GameIdentityMatchResolveRequest) -> str:
    return name_pin(Search(mode="name", **query.model_dump()))


def _service(
    owner: UUID, session: UUID, trial: UUID, at: datetime, build: str
) -> ServiceRound:
    plan = digest("synthetic-plan")
    original = sha256(str(session).encode("ascii")).hexdigest()
    login = digest(["standing-z10-wait-login-v1", plan, original])
    wait = TenthWait(plan, _pin(_FIRST), _pin(_THIRD), login)
    window = Window(
        pin=digest("hold"),
        authorization=digest("independent decision"),
        starts=at - timedelta(minutes=1),
        ends=at + timedelta(hours=1),
        purpose="product",
        uses=("name", "profile"),
        identities=(),
        turns=4,
        period_seconds=600,
    )
    audience = owner_pin(build, trial, owner)
    boot = digest(
        [
            "standing-name-boot-v1",
            name_fence(window),
            window.permission,
            audience,
            build,
            str(trial),
        ]
    )
    return ServiceRound(window, trial, build, audience, boot, True, wait)


@pytest.mark.parametrize(
    ("cycle", "split"),
    [(None, False), (27, False), (28, True), (33, True), (34, True), (39, True)],
)
def test_original_session_hint_before_heartbeat_and_no_authority(
    cycle: int | None, split: bool
) -> None:
    from game_market_intel.api.bff_tenth_wait import selection_login

    db = sessions._Memory()
    first = db.seed(sessions.OWNER_A, 1)
    other = db.seed(sessions.OWNER_A, 2)
    foreign = db.seed(sessions.OWNER_B, 3)
    b = _service(sessions.OWNER_A, UUID(int=1), uuid4(), db.now, "a" * 40)
    assert b.wait is not None
    wait = b.wait
    if cycle is not None:
        original = sha256(str(UUID(int=1)).encode("ascii")).hexdigest()
        login = selection_login(wait.plan, wait.first, wait.third, original, cycle)
        wait = replace(wait, login=login)
        b = replace(b, contract=SC189, wait=wait)
    with pytest.raises(ValueError):
        Receiver(sessions.ORIGIN, "1" * 64, digest("other"), wait=wait)
    receiver = Receiver(
        sessions.ORIGIN, "1" * 64, wait.plan, wait=wait, now=lambda: db.now
    )
    relay = receiver.bind(b, lambda: True)
    assert not relay.waiting_allowed()
    app = db.app()
    ready = False
    app.add_middleware(ChoiceEndpoint, receiver=receiver, ready=lambda: ready)
    with TestClient(app, base_url=sessions.ORIGIN) as client:
        key = "X-GML-Name-Wait"

        def read(token: str, *, bound: bool = False) -> str | None:
            response = client.get("/api/v1/session", headers=sessions._headers(token))
            assert response.status_code == 200
            assert wait.login not in str(response.headers)
            assert wait.first not in response.text
            assert response.headers.get("X-GML-Standing-Read") == (
                "bound-v1" if bound else None
            )
            assert response.headers.get("X-GML-Standing-Ready") == (
                "pair-ms-v1" if bound and cycle in (33, 34, 39) else None
            )
            return response.headers.get(key)

        # Neither session hint can enable a task before the signed signal.
        end = int(b.window.ends.timestamp())
        assert read(first) is None
        ready = True
        seconds = 240 if cycle in (34, 39) else 180
        assert read(first, bound=split) == (
            f"z10.{seconds}.{end}.{wait.first}.{wait.third}"
        )
        assert read(other) is None and read(foreign) is None
        assert not relay.waiting_allowed()
        receiver.close()
        assert read(first) is None


def _install(
    run: Run, ordinal: int, contract: str, cycle: int | None = None
) -> ChoiceRelay:
    from game_market_intel.api.bff_tenth_wait import selection_login

    b = _service(run.owner, run.session.session, run.trial, run.now, run.host.build)
    if cycle is not None:
        assert b.wait is not None
        w = b.wait
        original = sha256(str(run.session.session).encode("ascii")).hexdigest()
        login = selection_login(w.plan, w.first, w.third, original, cycle)
        b = replace(b, contract=contract, wait=replace(w, login=login))
    run.host.contract = contract
    relay = ChoiceRelay(
        b, stopped=Future(), now=lambda: run.now, current=lambda: run.allowed
    )
    relay._slot = ordinal
    controller = replace(run.connection.controller, window=b.window, choice_relay=relay)
    run.connection = replace(run.connection, controller=controller, intake=True)
    run.app = replace(
        run.app, serial_search=run.connection, discovery_alias_enabled=True
    )
    run.original = _FIRST if ordinal == 1 else _THIRD
    return relay


@pytest.mark.parametrize("contract", [SC184, SC185, SC186, SC187, SC188, SC189])
@pytest.mark.parametrize("slot", [1, 3])
def test_wait_requires_original_host_login_slot_and_intent(
    monkeypatch: pytest.MonkeyPatch, slot: int, contract: str
) -> None:
    run = Run(monkeypatch)
    relay = _install(run, slot, contract)
    name = run.original
    with authorization_scope(run.session):
        assert run.connection.tenth_wait(run.owner, name)
        for changed in (
            _THIRD if slot == 1 else _FIRST,
            name.model_copy(update={"language": "fr"}),
            name.model_copy(update={"platform": "Windows"}),
            name.model_copy(update={"release_or_edition": "second"}),
            name.model_copy(update={"region": "US"}),
        ):
            with pytest.raises(Unconfirmed):
                run.connection.tenth_wait(run.owner, changed)
        with pytest.raises(Unconfirmed):
            run.connection.tenth_wait(uuid4(), name)
        with pytest.raises(Unconfirmed):
            relay.tenth_name(uuid4(), _pin(name))
        run.host.contract = "gml-security-v183-position-zero"
        assert not run.connection.tenth_wait(run.owner, name)
        run.host.contract = contract
        relay._slot = slot + 1
        with pytest.raises(Unconfirmed):
            run.connection.tenth_wait(run.owner, name)
        relay._slot = slot
        relay.close()
        with pytest.raises(Unconfirmed):
            run.connection.tenth_wait(run.owner, name)
    run.neither()


@pytest.mark.parametrize(
    ("offer", "task_left", "limit"),
    [(1024.0, 25.0, "offer"), (1025.0, 24.0, "task")],
)
def test_final_source_margin(
    monkeypatch: pytest.MonkeyPatch, offer: float, task_left: float, limit: str
) -> None:
    emit = Mock()
    monkeypatch.setattr(runtime, "emit_discovery", emit)
    with pytest.raises(JointStop) as stop:
        runtime._post_offer_deadline(1000.0, offer, task_left)
    assert stop.value.reason == "identity_admission"
    emit.assert_called_once_with(
        {
            "search_stage": "post_offer_budget",
            "budget_limit": limit,
            "remaining_us": 24_000_000,
            "required_seconds": 24,
        }
    )
    end = runtime._post_offer_deadline(1000.0, offer + 0.001, task_left + 0.001)
    assert end == 1024.001
    assert emit.call_count == 1


@pytest.mark.parametrize(
    ("contract", "cycle", "outer"),
    [
        *((c, None, 180) for c in (SC184, SC185, SC186, SC187, SC188, SC189)),
        (SC189, 33, 180),
        (SC189, 34, 240),
        (SC189, 39, 240),
    ],
)
@pytest.mark.parametrize(
    ("slot", "elapsed", "earlier", "expected"),
    [(1, 5, 270, 125), (3, 125, 270, 245), (1, 125, 161, 161), (3, 156, 210, 210)],
)
def test_post_offer_source_budget(
    monkeypatch: pytest.MonkeyPatch,
    contract: str,
    cycle: int | None,
    outer: int,
    slot: int,
    elapsed: int,
    earlier: int,
    expected: int | None,
) -> None:
    from game_market_intel.api import bff_standing_name
    from game_market_intel.identity.game_matches import GameIdentityMatchService

    run = Run(monkeypatch)
    _install(run, slot, contract, cycle)
    if outer == 180 and elapsed == 156:
        expected = None
    elif expected is not None:
        expected = min(expected, outer)
    start = run.now
    run.session = replace(run.session, deadline=start + timedelta(seconds=earlier))
    clock = 1000.0
    monkeypatch.setattr(bff_standing_name, "_now", lambda: run.now)
    finish = Mock()
    monkeypatch.setattr(Handoff, "finish", finish)
    grants: list[Job] = []

    def wait(job: Job, remaining: Callable[[], float]) -> Handoff:
        nonlocal clock
        assert run.operation is None and remaining() == outer
        assert job.deadline == start + timedelta(seconds=min(outer, earlier))
        grants.append(job)
        clock += elapsed
        run.now += timedelta(seconds=elapsed)
        assert remaining() == outer - elapsed
        return Handoff(Submitted(job, slot))

    monkeypatch.setattr(bridge, "await_offer", wait)
    service = Mock(wraps=GameIdentityMatchService)
    monkeypatch.setattr(runtime, "GameIdentityMatchService", service)

    async def execute() -> None:
        loop = asyncio.get_running_loop()
        monkeypatch.setattr(loop, "time", lambda: clock)
        await run.app._search_owned(run.owner, run.original)

    with authorization_scope(run.session):
        if expected is None:
            with pytest.raises(JointStop):
                asyncio.run(execute())
            assert len(grants) == 1 and "begin" not in run.events
            run.neither()
            finish.assert_not_called()
            return
        asyncio.run(execute())
    assert len(grants) == 1
    finish.assert_called_once()
    assert run.events.count("controlled") == run.events.count("wiki") == 1
    assert run.events.count("begin") == run.events.count("close") == 1
    igdb, wiki = service.call_args.args
    alias = service.call_args.kwargs["wikidata_alias_service"]
    assert (
        igdb.deadline == service.call_args.kwargs["source_deadline"] == 1000 + expected
    )
    for scope in (wiki._source_scope, alias._source_scope):
        assert isinstance(scope, partial)
        assert scope.keywords["deadline"] == igdb.deadline
        assert scope.keywords["purpose"] == "search"
    assert alias._source_scope.keywords["step"] == "alias"
