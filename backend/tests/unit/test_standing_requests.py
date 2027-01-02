"""One synthetic relay and task. No provider, browser account or live SQL."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from starlette.responses import Response

from game_market_intel.api import bff_direct_research_http as http
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api import bff_standing_requests as status
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_lookup_host import Search
from game_market_intel.api.bff_research_http_common import _Input
from game_market_intel.api.bff_search_admission import Key
from game_market_intel.api.bff_standing_exchange import Job, Submitted
from game_market_intel.api.bff_standing_handoff import ChoiceRelay, ServiceRound
from game_market_intel.api.bff_standing_progress import admitted, registered
from game_market_intel.api.bff_standing_wait import Handoff
from game_market_intel.api.bff_tenth_wait import SC189, selection_login
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    from test_standing_runtime import Run
    from test_standing_tenth_wait import _install
else:
    from tests.unit.test_standing_runtime import Run
    from tests.unit.test_standing_tenth_wait import _install


def _bound(
    run: Run, slot: int, cycle: int
) -> tuple[ChoiceRelay, Mock, SafeAuthenticatedSessionContext]:
    relay = _install(run, slot, SC189)
    b = relay._binding
    assert type(b) is ServiceRound and b.wait
    session = run.session.session
    assert not relay.supports_readback(run.owner, session)
    w = b.wait
    original = sha256(str(session).encode("ascii")).hexdigest()
    login = selection_login(w.plan, w.first, w.third, original, cycle)
    relay._binding = replace(b, contract=SC189, wait=replace(w, login=login))
    assert not relay.supports_readback(run.owner, uuid4())
    assert relay.supports_readback(run.owner, session) is (cycle != 27)
    context = SafeAuthenticatedSessionContext(
        run.owner,
        "user",
        session,
        run.now,
        run.now,
        run.now + timedelta(minutes=10),
        run.now + timedelta(hours=1),
        bytes(32),
    )
    runtime = Mock(spec=BffDirectResearchRuntime)
    runtime._trial = run.app
    from game_market_intel.authentication.mutation_guard import (
        SessionMutationAuthorizationResult,
    )

    guard = runtime.history.authentication.session.mutation_guard
    guard.authorize.return_value = SessionMutationAuthorizationResult(
        "authorized", "retain_cookie", context
    )
    return relay, runtime, context


@pytest.mark.parametrize("slot", [1, 3])
@pytest.mark.parametrize("cycle", [27, 28, 33])
def test_legacy_route_cannot_start_bound_work(
    monkeypatch: pytest.MonkeyPatch, slot: int, cycle: int
) -> None:
    from unittest.mock import AsyncMock

    from game_market_intel.api.bff_delivery_models import ConfirmDelivery

    run = Run(monkeypatch)
    relay, runtime, _ = _bound(run, slot, cycle)
    error = Mock()
    monkeypatch.setattr(http, "emit_discovery", error)
    work = AsyncMock(return_value=Response(status_code=200))
    monkeypatch.setattr(http, "_authorized_operation", work)

    async def exercise() -> None:
        profile = http.validate_json_body(
            json.dumps(
                {
                    "action": "review_profile",
                    "igdb_id": 7,
                    "selected_title": "Synthetic",
                    "selection": {
                        "challenge": "0" + "1" * 63,
                        "candidate": "idc-111111111111",
                        "qualification": "2" * 64,
                    },
                }
            ).encode(),
            "prepare_trial",
        )
        for key in (None, uuid4()):
            value = _Input(Mock(), None, key)
            name = await http._operation(runtime, value, "search", run.original)
            selection = await http._operation(runtime, value, "prepare_trial", profile)
            for response in (name, selection):
                if cycle == 27:
                    assert response.status_code == 200
                else:
                    assert response.status_code == 400
                    assert b"invalid_request" in bytes(response.body)
        guard = runtime.history.authentication.session.mutation_guard
        assert guard.authorize.call_count == 4
        if cycle == 27:
            assert work.await_count == 4
            error.assert_not_called()
        else:
            work.assert_not_awaited()
            assert error.call_count == 4
            error.assert_called_with({"standing_http": "action_required"})
        assert relay._slot == slot and not relay.closed
        confirm = ConfirmDelivery(
            action="confirm_delivery", challenge="1" * 64, receipt="2" * 64
        )
        done = await http._operation(runtime, value, "prepare_trial", confirm)
        assert done.status_code == 200

    with authorization_scope():
        asyncio.run(exercise())
    relay.close()


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "disconnect",
        "revoked",
        "lost",
        "mismatch",
        "handover",
        "parallel",
        "recover_overlap",
        "recover_idle",
        "recover_arrives",
        "recover_revoked",
        "recover_timeout",
        "role",
        "expiry",
        "unavailable",
        "partial",
        "late_revocation",
    ],
)
def test_only_original_service_can_complete_the_same_request(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    run = Run(monkeypatch)
    relay, runtime, context = _bound(run, 1, 29)
    session = run.session.session
    key = uuid4()
    value = _Input(Mock(), None, key)
    waiting, release, end = asyncio.Event(), asyncio.Event(), asyncio.Event()
    invocations: list[str] = []
    challenge = "0" + "b" * 63
    requests = status.Requests()

    @asynccontextmanager
    async def borrow() -> AsyncIterator[BffDirectResearchRuntime]:
        try:
            yield runtime
        finally:
            end.set()

    async def execution(*args: object) -> Response:
        invocations.append("stage")
        request = Key(
            run.session,
            run.trial,
            run.host.build,
            uuid4(),
            Search(mode="name", **run.original.model_dump()),
        )
        job = Job(
            run.connection.controller,
            request,
            session,
            run.now + timedelta(minutes=3),
            lambda: True,
        )
        handoff = Handoff(Submitted(job, 1))
        await asyncio.to_thread(registered, job, handoff)
        waiting.set()
        await release.wait()
        if not relay.waiting_allowed():
            raise Unconfirmed()
        if fault == "mismatch":
            with pytest.raises(Unconfirmed):
                admitted(Handoff(Submitted(replace(job, session=uuid4()), 1)))
            with pytest.raises(Unconfirmed):
                admitted(Handoff(handoff.task))
            handoff.task = Submitted(replace(job), 1)
        admitted(handoff)
        invocations.append("admitted")
        assert not relay.closed
        if fault == "unavailable":
            return http.safe_research_error(503, "source_queue_busy")
        if fault == "partial":
            return Response(
                b"{}",
                media_type="application/json",
                headers={"X-GML-Standing-Partial": "wikidata-v1"},
            )
        reply = delivery.recipient()
        reply.watch(relay.close)
        reply.bind(challenge, lambda: not relay.closed and run.allowed)
        reply.timely = lambda: not relay.closed
        reply.ordered_profile_selection = True
        relay._list = (challenge, ())
        invocations.append("result")
        return Response(b"{}", media_type="application/json")

    monkeypatch.setattr(http, "_authorized_operation", execution)

    async def send(
        *, read: bool, wrong: bool = False, recover: bool = False
    ) -> Response:
        action = "recover-v1" if recover else "read-v1"
        return await http._standing(
            requests,
            borrow,
            runtime,
            value,
            "search",
            action if read else "submit-v1",
            b'{"action":"standing_status"}'
            if read and not wrong
            else run.original.model_dump_json().encode("utf8"),
        )

    async def exercise() -> None:
        first = asyncio.create_task(send(read=False))
        await asyncio.wait_for(waiting.wait(), 2)
        if fault == "disconnect":
            first.cancel()
        try:
            response = await first
            assert response.status_code == 202
            assert json.loads(bytes(response.body)) == {
                "request": str(key),
                "state": "registered",
            }
        except asyncio.CancelledError:
            assert fault == "disconnect"
        assert invocations == ["stage"]
        with pytest.raises(Unconfirmed):
            await send(read=False)
        with pytest.raises(RejectedRequest):
            await send(read=True, wrong=True)
        with pytest.raises(Unconfirmed):
            status.Requests().lookup(relay, context, key, name=True)
        with pytest.raises(Unconfirmed):
            requests.lookup(relay, context, uuid4(), name=True)
        with pytest.raises(Unconfirmed):
            requests.lookup(relay, replace(context, session_id=uuid4()), key, name=True)
        item = requests.lookup(relay, context, key, name=True)
        reauthorizing, resume = asyncio.Event(), asyncio.Event()
        if fault.startswith("recover_"):

            async def pause(*args: object) -> SafeAuthenticatedSessionContext:
                if not reauthorizing.is_set():
                    reauthorizing.set()
                    await resume.wait()
                return context

            monkeypatch.setattr(http, "completion_authorization", pause)
        active = asyncio.create_task(send(read=True))
        async with asyncio.timeout(2):
            while not item.reading:
                await asyncio.sleep(0)
        with pytest.raises(Unconfirmed):
            await send(read=True)
        recovery = None
        if fault == "recover_timeout":
            monkeypatch.setattr(status, "_READ_WAIT", 0.03)
            with pytest.raises(Unconfirmed):
                await send(read=True, recover=True)
            assert item.recovery_used and item.reading and not active.done()
            assert item._handover is None
            with pytest.raises(Unconfirmed):
                await send(read=True, recover=True)
        elif fault.startswith("recover_"):
            with pytest.raises(Unconfirmed):
                await http._standing(
                    requests,
                    borrow,
                    runtime,
                    _Input(Mock(), None, uuid4()),
                    "search",
                    "recover-v1",
                    b'{"action":"standing_status"}',
                )
            assert item._waiting is not None and not item._waiting.is_set()
            assert not item.recovery_used and not reauthorizing.is_set()
            recovery = asyncio.create_task(send(read=True, recover=True))
            await asyncio.wait_for(reauthorizing.wait(), 2)
            assert item._handover is not None and item.reading
            assert not active.done() and not recovery.done()
            assert not item.available.is_set() and item.readers.empty()
            with pytest.raises(Unconfirmed):
                await send(read=True, recover=True)
            with pytest.raises(Unconfirmed):
                await send(read=True)
            if fault == "recover_revoked":
                relay.close()
        if fault in {"recover_idle", "recover_arrives"}:
            if fault == "recover_arrives":
                release.set()
                await asyncio.wait_for(item.available.wait(), 2)
            resume.set()
            assert (await asyncio.wait_for(active, 2)).status_code == 202
        else:
            active.cancel()
            with pytest.raises(asyncio.CancelledError):
                await active
        if fault in {"revoked", "recover_timeout"}:
            relay.close()
        release.set()
        if fault in {"recover_revoked", "recover_timeout"}:
            if recovery is not None:
                with pytest.raises(Unconfirmed):
                    await recovery
            await asyncio.wait_for(end.wait(), 2)
            assert not item.reading and invocations == ["stage"]
            return
        if fault in {"revoked", "mismatch"}:
            await asyncio.wait_for(end.wait(), 2)
            with pytest.raises(Unconfirmed):
                await send(read=True)
            assert invocations == ["stage"]
            return
        await asyncio.wait_for(item.available.wait(), 2)
        if fault == "unavailable":
            failed = await send(read=True)
            assert failed.status_code == 503
            assert b"source_queue_busy" in bytes(failed.body)
            assert invocations == ["stage", "admitted"]
            return
        if fault == "partial":
            partial = await send(read=True)
            assert partial.status_code == 200
            assert partial.headers["X-GML-Standing-Result"] == str(key)
            assert delivery.HEADER not in partial.headers
            assert partial.headers["X-GML-Standing-Partial"] == "wikidata-v1"
            assert not relay.readable(1)
            relay.close()
            await asyncio.wait_for(end.wait(), 2)
            return
        if fault in {"parallel", "role", "late_revocation"}:
            inside, unblock = asyncio.Event(), asyncio.Event()

            async def checking(*args: object) -> SafeAuthenticatedSessionContext:
                inside.set()
                await unblock.wait()
                if fault == "role":
                    return replace(context, user_role="operator_admin")
                return context

            monkeypatch.setattr(http, "completion_authorization", checking)
            prior = asyncio.create_task(send(read=True))
            await asyncio.wait_for(inside.wait(), 2)
            with pytest.raises(Unconfirmed):
                await send(read=True)
            if fault == "late_revocation":
                run.allowed = False
            unblock.set()
            if fault != "parallel":
                with pytest.raises(Unconfirmed):
                    await prior
                # A refusal must clean the matching pending presentation.
                await asyncio.wait_for(end.wait(), 2)
                assert relay.closed
                return
            result = await prior
        elif fault == "expiry":
            item.until = run.now
            await asyncio.wait_for(end.wait(), 2)
            assert relay.closed
            return
        elif recovery is not None:
            result = await asyncio.wait_for(recovery, 2)
            with pytest.raises(Unconfirmed):
                await send(read=True, recover=True)
        else:
            result = await send(read=True)
        assert result.headers["X-GML-Standing-Result"] == str(key)
        assert result.status_code == 200
        assert result.headers[delivery.HEADER] == challenge
        if fault == "lost":
            recovered = await send(read=True, recover=True)
            with pytest.raises(Unconfirmed):
                await send(read=True, recover=True)
            assert bytes(result.body) == bytes(recovered.body)
            assert recovered.headers[delivery.HEADER] == challenge
        assert invocations == ["stage", "admitted", "result"]
        if fault == "handover":
            relay._list = None
            relay._slot = 2
        else:
            relay._confirmed = True
        await asyncio.wait_for(end.wait(), 2)
        assert not relay.closed
        with pytest.raises(Unconfirmed):
            await send(read=True)

    with authorization_scope():
        asyncio.run(exercise())
    relay.close()
