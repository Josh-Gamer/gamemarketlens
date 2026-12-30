"""Synthetic two-pair selection, deadlines, concurrency and loss."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from test_standing_handoff import Round

from game_market_intel.api.bff_profile_models import NameSelection, ProfileRequest
from game_market_intel.api.bff_standing_handoff import ChoiceRelay
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import Unsettled

if TYPE_CHECKING:
    from pathlib import Path


def _make(r: Round) -> ChoiceRelay:
    return ChoiceRelay(
        r.batch.base.admission.binding,
        now=lambda: r.batch.rig.at,
        current=lambda: r.live,
        stopped=r.stopped,
    )


@pytest.mark.parametrize("mode", ["valid", "stale", "wrong", "expired", "session"])
def test_two_pairs_and_two_deadlines(tmp_path: Path, mode: str) -> None:
    r = Round(tmp_path)
    b = r.batch
    w = b.base.admission.binding.window
    relay = _make(r)
    login = uuid4()
    game = 77
    key = "idc-00000000004d"
    first = "0" + "a" * 63
    try:
        for n in (1, 3):
            at = b.tasks[n - 1].submitted
            b.rig.at = at
            if n == 3 and mode == "session":
                with pytest.raises(Unconfirmed):
                    relay.admit_name(w, uuid4())
                assert relay.closed
                return
            relay.admit_name(w, login)
            relay.admit_name(w, login, n)
            challenge = first if n == 1 else "0" + "b" * 63
            other = 80 + n
            pairs = ((other, f"idc-{other:012x}"), (game, key))
            receipt = pin(["gml-client-name-v1", challenge, pairs])
            end = at + timedelta(seconds=8)
            relay.present(w, login, n, challenge, pairs, end)
            assert relay.confirming(w, login, challenge, receipt)
            relay.confirmed(w, login, challenge, receipt)
            parent = uuid4()
            deadline = at + timedelta(seconds=80)
            if n == 3 and mode in ("stale", "wrong"):
                bad = (first, key) if mode == "stale" else (challenge, pairs[0][1])
                with pytest.raises(Unconfirmed):
                    relay.select(w, login, parent, game, bad, at, deadline)
                assert relay.closed
                return
            pick = pairs[0] if n == 1 else pairs[1]
            relay.select(w, login, parent, pick[0], (challenge, pick[1]), at, deadline)
            relay.committed(n + 1, parent)
            if n == 3 and mode == "expired":
                b.rig.at = end
                with pytest.raises(Unconfirmed):
                    relay.take(challenge, parent)
                assert relay.closed
                return
            result = relay.take(challenge, parent)
            assert (result.game, result.candidate) == pick and result.pairs == pairs
            # The selection was erased while the name was still valid. A
            # profile presentation with its own deadline can now finish.
            b.rig.at = end + timedelta(seconds=1)
            p = "0" + str(n) * 63
            proof = pin(["profile", n])
            relay.profile_presented(w, login, n + 1, parent, p, proof, deadline)
            assert relay.confirming(w, login, p, proof) is False
        assert mode == "valid" and relay.closed
        with pytest.raises(Unconfirmed):
            relay.admit_name(w, login)
    finally:
        relay.close()
        r.close()


def test_original_request_digest_excludes_the_transient_choice() -> None:
    original = ProfileRequest(action="review_profile", igdb_id=8, selected_title="Game")
    extra = NameSelection(challenge="0" + "d" * 63, candidate="idc-000000000008")
    current = original.model_copy(update={"selection": extra})
    assert current.model_dump_json() == original.model_dump_json()
    assert extra.challenge not in repr(current) and extra.candidate not in repr(current)


@pytest.mark.parametrize("search", [True, False])
@pytest.mark.parametrize(
    "mode", ["success", "denied", "late", "expired", "missing", "error", "cancel"]
)
def test_relay_only_survives_successful_http_return(
    monkeypatch: pytest.MonkeyPatch, search: bool, mode: str
) -> None:
    import asyncio
    from unittest.mock import MagicMock

    from starlette.responses import Response

    from game_market_intel.api import bff_direct_research_http as http
    from game_market_intel.api import bff_standing_delivery as delivery

    runtime = MagicMock()
    runtime.history.products = None
    monkeypatch.setattr(http, "_authorization", MagicMock())
    monkeypatch.setattr(http, "bind_session", MagicMock())
    retired = Event()
    challenge = "0" + "b" * 63
    accepted = True

    async def operation(*args: object) -> Response:
        nonlocal accepted
        reply = delivery.recipient()
        reply.watch(retired.set)
        if mode != "missing":
            reply.timely = lambda: accepted and not retired.is_set()
        reply.ordered_profile_selection = search
        reply.bind(challenge, lambda: mode != "denied" or accepted)
        if mode == "cancel":
            raise asyncio.CancelledError
        accepted = mode not in ("denied", "expired")
        return Response(status_code=503 if mode == "error" else 200)

    original = delivery.Reply.header

    def finish_worker(reply: delivery.Reply) -> str:
        nonlocal accepted
        value = original(reply)
        if mode == "late":
            accepted = False
        return value

    monkeypatch.setattr(http, "_authorized_operation", operation)
    monkeypatch.setattr(delivery.Reply, "header", finish_worker)
    request = (
        http.validate_json_body(b'{"game_name":"Game","language":"en"}', "search")
        if search
        else http.validate_json_body(
            b'{"action":"review_profile","igdb_id":8,"selected_title":"Game",'
            b'"selection":{"challenge":"'
            + challenge.encode()
            + b'","candidate":"idc-000000000008"}}',
            "prepare_trial",
        )
    )
    if not search:
        assert isinstance(request, ProfileRequest)
        assert request.selection is not None
        assert request.selection.challenge == challenge
        assert request.selection.candidate == "idc-000000000008"
    run = http._submission_operation(
        runtime,
        MagicMock(),
        "search" if search else "prepare_trial",
        request,
        control=True,
    )
    if mode == "cancel":
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(run)
        assert retired.is_set()
        return
    response = asyncio.run(run)
    success = mode == "success"
    assert retired.is_set() is not success
    assert response.status_code == (200 if success else 503)
    assert response.headers.get(delivery.HEADER) == (challenge if success else None)
    expected_mode = "ordered-v1" if success and search else None
    assert response.headers.get("X-GML-Profile-Selection") == expected_mode
    assert "X-GML-Relation-States" not in response.headers


@pytest.mark.parametrize("states", ["nnn", "mnn", "uuu"])
@pytest.mark.parametrize("timely", [True, False])
def test_scoped_relation_states_on_original_response(
    monkeypatch: pytest.MonkeyPatch, states: str, timely: bool
) -> None:
    import asyncio
    from unittest.mock import MagicMock

    from starlette.responses import Response
    from test_choice_qualification import _response

    from game_market_intel.api import bff_direct_research_http as http
    from game_market_intel.api import bff_standing_delivery as delivery
    from game_market_intel.api.bff_choice_qualification import NativeCheck

    approved = states == "nnn"
    observed = NativeCheck(uuid4(), 1)
    if states == "uuu":
        observed.observe("Hades II", [])
    else:
        _response(observed, "" if approved else "missing-version_title")
    runtime = MagicMock()
    runtime.history.products = None
    monkeypatch.setattr(http, "_authorization", MagicMock())
    monkeypatch.setattr(http, "bind_session", MagicMock())
    challenge = "0" + "a" * 63
    captured: list[delivery.Reply] = []  # Original response only.

    async def operation(*args: object) -> Response:
        reply = delivery.recipient()
        captured.append(reply)
        reply.timely = lambda: timely
        reply.bind(challenge, lambda: True)
        reply.ordered_profile_selection = states != "uuu"
        reply.qualified_selection = approved
        reply.native = observed
        observed.bind_states(challenge, states != "uuu")
        return Response(status_code=200)

    monkeypatch.setattr(http, "_authorized_operation", operation)
    request = http.validate_json_body(
        b'{"game_name":"Hades II","language":"en"}', "search"
    )
    response = asyncio.run(
        http._submission_operation(
            runtime, MagicMock(), "search", request, control=True
        )
    )
    assert len(captured) == 1 and captured[0].native is None
    assert response.status_code == (200 if timely else 503)
    if timely:
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-GML-Profile-Selection"] == (
            "ordered-z1" if approved else "ordered-z1-blocked"
        )
        assert response.headers["X-GML-Relation-States"] == f"{challenge}.{states}"
    else:
        assert "X-GML-Relation-States" not in response.headers


def test_cancelled_request_rejects_registration_from_late_worker() -> None:
    from game_market_intel.api import bff_standing_delivery as delivery

    stopped = Event()
    with delivery.receiving(http=True) as reply:
        pass
    with pytest.raises(Unconfirmed):
        reply.watch(stopped.set)
    assert stopped.is_set()


@pytest.mark.parametrize("outcome", ["commit", "close", "withdraw"])
def test_task_visible_before_commit_reply(tmp_path: Path, outcome: str) -> None:
    r = Round(tmp_path)
    relay = _make(r)
    try:
        event = r.proofs[2]
        w = r.batch.base.admission.binding.window
        login = uuid4()
        now = r.batch.rig.at
        end = now + timedelta(seconds=30)
        key, pairs = event.challenge, event.pairs
        relay.present(w, login, 1, key, pairs, end)
        relay.confirmed(w, login, key, pin(["gml-client-name-v1", key, pairs]))
        chosen = (key, event.candidate)
        relay.select(w, login, event.parent, event.game, chosen, now, end)
        entered = Event()
        original = relay._lock.wait

        def wait(timeout: float | None = None) -> bool:
            entered.set()
            return original(timeout)

        with patch.object(relay._lock, "wait", wait), ThreadPoolExecutor(1) as pool:
            read = pool.submit(relay.take, key, event.parent)
            assert entered.wait(3) and not read.done()
            if outcome == "commit":
                relay.committed(2, event.parent)
                assert read.result(3).parent == event.parent
            else:
                if outcome == "withdraw":
                    r.stopped.set_result(None)
                else:
                    relay.close()
                with pytest.raises(Unconfirmed):
                    read.result(3)
            with pytest.raises(Unconfirmed):
                relay.take(key, event.parent)
            assert relay.closed
    finally:
        relay.close()
        r.close()


def test_competing_takeover_gets_no_second_copy(tmp_path: Path) -> None:
    r = Round(tmp_path)
    entered, resume = Event(), Event()

    def retired(holder: UUID) -> bool:
        entered.set()
        return resume.wait(3) and holder == r.first

    try:
        assert r.active(2) and r.active(2, "after")
        r.holder = uuid4()
        with ThreadPoolExecutor(1) as pool:
            first = pool.submit(r.hold.transfer, r.first, r.holder, retired=retired)
            try:
                assert entered.wait(3)
                with pytest.raises(Unsettled):
                    r.hold.transfer(r.first, uuid4(), retired=lambda _: True)
            finally:
                resume.set()
            first.result(3)
        assert r.hold.client(r.first)(*r.pair()) is None
        assert r.active(3) and r.active(3, "after")
        assert r.active(4) and r.active(4, "after")
        assert r.calls == [2, 4]
    finally:
        r.close()


def test_empty_original_list_can_be_acknowledged_only(tmp_path: Path) -> None:
    r = Round(tmp_path)
    relay = _make(r)
    try:
        login = uuid4()
        w = r.batch.base.admission.binding.window
        challenge = "0" + "f" * 63
        receipt = pin(["gml-client-name-v1", challenge, ()])
        relay.present(w, login, 1, challenge, (), w.ends)
        assert relay.confirming(w, login, challenge, receipt)
        relay.confirmed(w, login, challenge, receipt)
        assert relay.closed
        with pytest.raises(Unconfirmed):
            relay.admit_name(w, login)
    finally:
        relay.close()
        r.close()
