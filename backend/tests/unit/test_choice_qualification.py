"""Two approved public templates, synthetic source data and local transport."""

from __future__ import annotations

import json
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from threading import Lock
from uuid import uuid4

import pytest
from test_game_identity_matches import _igdb_result
from test_standing_choice_client import Pair
from test_standing_choice_endpoint import Channel

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api.bff_choice_qualification import (
    NativeCheck,
    inspect_list,
    title_pin,
    verify_template,
)
from game_market_intel.api.bff_lookup_exchange import discovery, name_pin
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.identity.game_match_models import (
    GameIdentityMatchResolveData,
    GameIdentityMatchResolveRequest,
)
from game_market_intel.identity.game_matches import (
    _successful_attempt,
    _timeout_attempt,
    aggregate_game_identity_matches,
)
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.identity.platform_release import WINDOWS
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from tools import standing_choice_client as local
from tools.standing_choice import WitnessedChoice
from tools.standing_tasks import Proposal, Task

_CASES = ((228525, "Hades II", "1145350"), (361826, "Denshattack!", "2524850"))


def _response(native: NativeCheck, fault: str = "") -> GameIdentityMatchResolveData:
    ordinal = native.ordinal
    game, title, app = _CASES[ordinal // 2]
    store = {"external_game_source": {"name": "Steam"}, "uid": app}
    raw: dict[str, object] = {
        "id": game,
        "name": title,
        "game_type": {"type": "Main Game"},
        "platforms": [{"name": WINDOWS}],
        "external_games": [store],
        "version_parent": None,
        "parent_game": None,
        "version_title": None,
    }
    other: dict[str, object] = {"id": 7, "name": "Synthetic edition"}
    hidden: list[dict[str, object]] = []
    if fault.startswith("missing-"):
        del raw[fault.removeprefix("missing-")]
    elif fault in ("parent_game", "version_parent"):
        raw[fault] = other.copy()
    elif fault == "version_title":
        raw[fault] = "Expanded"
    elif fault == "platform":
        raw["platforms"] = [{"name": "Other"}]
    elif fault == "store":
        raw["external_games"] = [dict(store, uid="17")]
    elif fault == "ambiguous":
        other["external_games"] = [store]
    elif fault == "spaces":
        raw["platforms"] = [{"name": " " + WINDOWS}]
    elif fault == "sixth":
        hidden = [{"id": i, "name": f"Other {i}"} for i in range(10, 14)]
        hidden[-1]["external_games"] = [store]
    elif fault == "type":
        raw["game_type"] = {"type": "Game"}
    elif fault == "identity":
        raw["id"] = 127
    elif fault == "title":
        raw["name"] = title + " Edition"
    else:
        assert not fault
    body = json.dumps([raw, other, *hidden]).encode("ascii")
    with delivery.receiving(http=True) as reply:
        reply.native = native
        candidates = discovery(
            IdentityHttpResponse(200, "application/json", str(len(body)), body),
            NameIdentityRequest(mode="name", game_name=title),
            datetime(2026, 8, 1, tzinfo=UTC),
        )
        assert native.observed
    assert reply.native is None
    if fault == "sixth":
        assert len(candidates) == 5 and all(c.source_game_id != 13 for c in candidates)
    return aggregate_game_identity_matches(
        GameIdentityMatchResolveRequest(game_name=title, language="en"),
        wikidata_attempt=_timeout_attempt("wikidata"),
        igdb_attempt=_successful_attempt("igdb", _igdb_result(*candidates)),
    )


@pytest.mark.parametrize("ordinal", (1, 3))
@pytest.mark.parametrize(
    "fault",
    [
        "missing-version_title",
        "missing-version_parent",
        "missing-parent_game",
        "parent_game",
        "version_title",
        "version_parent",
        "platform",
        "store",
        "ambiguous",
        "sixth",
        "spaces",
        "type",
        "identity",
        "title",
    ],
)
def test_no_qualification(ordinal: int, fault: str) -> None:
    native = NativeCheck(uuid4(), ordinal)
    data = _response(native, fault)
    if fault.startswith("missing-"):
        # The public JSON cannot serve as evidence of native field presence.
        twin = _response(NativeCheck(native.name, ordinal))
        assert data.model_dump_json() == twin.model_dump_json()
    challenge = "0" + "a" * 63
    assert (
        inspect_list(
            data,
            native=native,
            ordinal=ordinal,
            name=native.name,
            challenge=challenge,
            query=data.requested_name,
            pairs=NameResult(data)._pairs,
        )
        is None
    )
    # A matching row can have known relations even when eligibility fails.
    states = {
        "missing-version_title": "mnn",
        "missing-version_parent": "nmn",
        "missing-parent_game": "nnm",
        "parent_game": "nnv",
        "version_title": "vnn",
        "version_parent": "nvn",
        "platform": "nnn",
        "spaces": "nnn",
        "type": "nnn",
    }.get(fault, "uuu")
    assert native.relation_header(challenge) == f"{challenge}.{states}"


@pytest.mark.parametrize("ordinal", (1, 3))
def test_relation_receipt_requires_the_original_list_and_challenge(
    ordinal: int,
) -> None:
    native = NativeCheck(uuid4(), ordinal)
    data = _response(native)
    pairs = NameResult(data)._pairs
    challenge = "0" + "b" * 63
    with pytest.raises(Unconfirmed):
        native.relation_header(challenge)
    for name, ordered in (
        (uuid4(), pairs),
        (native.name, pairs[::-1]),
        (native.name, pairs[:-1]),
    ):
        with pytest.raises(Unconfirmed):
            inspect_list(
                data,
                native=native,
                ordinal=ordinal,
                name=name,
                query=data.requested_name,
                challenge=challenge,
                pairs=ordered,
            )
        with pytest.raises(Unconfirmed):
            native.relation_header(challenge)
    assert inspect_list(
        data,
        native=native,
        ordinal=ordinal,
        name=native.name,
        query=data.requested_name,
        challenge=challenge,
        pairs=pairs,
    )
    assert native.relation_header(challenge) == challenge + ".nnn"
    with pytest.raises(Unconfirmed):
        native.relation_header("0" + "c" * 63)


def test_original_selection_at_both_positions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(local, "_PROCESS_SLOT", Lock())
    pair = Pair(tmp_path)
    start = pair.now()

    def clock() -> float:
        return 100.0 + (pair.now() - start).total_seconds()

    monkeypatch.setattr(local, "monotonic", clock)
    monkeypatch.setattr(presence, "monotonic", clock)
    channel = Channel(pair, qualification=True)
    relay = channel.relay
    window, login = channel.scope.window, channel.login
    grants: dict[int, Proposal] = {}
    events: dict[int, WitnessedChoice] = {}
    accepted: list[int] = []

    def remember(source: Task, target: Task, event: WitnessedChoice) -> bool:
        assert source.ordinal + 1 == target.ordinal
        assert event == events[target.ordinal]
        accepted.append(target.ordinal)
        return True

    def allowed(pos: int) -> bool:
        batch = pair.batch
        opened, intent = batch.restart(pos)
        checks = replace(batch.base, watch=opened.watch).bind_profiles(
            audit=lambda t: batch.owner.get(t.ordinal),
            client=lambda a, b: events.get(b.ordinal),
            eligibility=grants.get,
        )
        return checks.authorized(intent, batch.rig.head)

    try:
        channel.client.heartbeat(lambda: True)
        for n in (1, 3):
            pair.position = n + 1
            before = pair.now()
            pair.batch.restart(n + 1)
            end, pair.batch.rig.at = pair.now(), before
            while pair.now() + timedelta(seconds=12) < end:
                pair.batch.rig.at += timedelta(seconds=12)
                channel.client.heartbeat(lambda: True)
            pair.batch.rig.at = end
            name, profile = pair.batch.tasks[n - 1 : n + 1]
            seen = pair.proofs[n + 1].witnessed
            game, title, app = _CASES[n // 2]
            native = NativeCheck(name.parent, n)
            data = _response(native)
            result = NameResult(data)
            pairs = result._pairs
            (cid,) = (c for g, c in pairs if g == game)
            owner = pair.batch.owner[n]
            query = NameIdentityRequest(mode="name", game_name=title, language="en")
            intent = name_pin(query)
            operation = digest(["provider-draw-v1", window.pin, str(owner.request)])
            proof = result.proof(operation, intent)
            key = delivery.challenge_pin(
                name.scope, n, name.parent, owner.observation, proof, None, None
            )
            pair.batch.owner[n] = replace(
                owner,
                proof=proof,
                client_receipt=digest(
                    ["standing-client-receipt-v1", key, result.client_receipt(key)]
                ),
            )
            pair.batch.tasks[n - 1] = name.model_copy(
                update={"intent": intent, "receipt": proof}
            )
            use = pair.batch.grants[n + 1][1]
            request = ProfileRequest(
                action="review_profile", igdb_id=game, selected_title=title
            )
            rights = digest(
                [
                    "selected-profile-v1",
                    request.model_dump(mode="json"),
                    use.model_dump(mode="json"),
                ]
            )
            pair.batch.tasks[n] = profile.model_copy(update={"intent": rights})
            grants[n + 1] = Proposal(request, use, app, remember)
            pair.proofs[n + 1] = replace(
                pair.proofs[n + 1], challenge=key, game=game, pairs=pairs, candidate=cid
            )
            selected = inspect_list(
                data,
                native=native,
                ordinal=n,
                name=name.parent,
                query=title,
                challenge=key,
                pairs=pairs,
            )
            assert selected is not None
            client = sha256(
                json.dumps(
                    [
                        "z-choice-client-v1",
                        key,
                        game,
                        cid,
                        title,
                        app,
                        True,
                        True,
                        False,
                        False,
                        False,
                    ],
                    separators=(",", ":"),
                ).encode("ascii")
            ).hexdigest()
            check = client, title_pin(game, title)
            for bad in (None, (digest("other"), check[1]), (client, digest("title"))):
                with pytest.raises(Unconfirmed):
                    selected.attest(key, game, cid, bad, profile.parent, seen)
            with pytest.raises(Unconfirmed):
                selected.attest(digest("other"), game, cid, check, profile.parent, seen)
            relay.admit_name(window, login, n)
            relay.present(window, login, n, key, pairs, name.deadline, checked=selected)
            relay.confirmed(window, login, key, result.client_receipt(key))
            relay.select(
                window,
                login,
                profile.parent,
                game,
                (key, cid),
                seen,
                profile.deadline,
                qualification=check,
            )
            relay.committed(n + 1, profile.parent)
            received = pair.read(channel.client)
            assert received.pairs == pairs
            assert received.qualification is not None and relay._checked is None
            faults = ("none", "scope", "name", "profile", "choice", "time", "strip")
            for fault in faults:
                with pytest.raises(Unconfirmed) if fault != "none" else nullcontext():
                    verify_template(
                        ordinal=4 - n if fault == "scope" else n,
                        name=uuid4() if fault == "name" else name.parent,
                        challenge=key,
                        game=game,
                        candidate=cid if fault != "choice" else "idc-" + "d" * 12,
                        title=title,
                        store=app,
                        stamp=None if fault == "strip" else received.qualification,
                        profile=uuid4() if fault == "profile" else received.parent,
                        witnessed=seen + timedelta(seconds=int(fault == "time")),
                    )
            events[n + 1] = received
            accepted.clear()
            assert allowed(n + 1)
            assert accepted == list(range(2, n + 2, 2))
            for position in tuple(events):
                original = events[position]
                for changed in (
                    replace(original, qualification=None),
                    replace(original, qualification=digest("different")),
                    replace(original, parent=uuid4()),
                ):
                    events[position] = changed
                    accepted.clear()
                    assert not allowed(n + 1)
                    assert position not in accepted
                events[position] = original
            grant = grants[n + 1]
            grants[n + 1] = replace(grant, store="401")
            assert not allowed(n + 1)
            grants[n + 1] = grant
            assert allowed(n + 1)
            channel.acknowledge(n + 1)
        assert channel.delivered == [200, 200]
    finally:
        channel.server.close()
        pair.stopped.set_result(None)
        pair.batch.rig.clean()
