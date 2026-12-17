"""Replay the existing selection transports under one synthetic standing draw."""

from __future__ import annotations

import asyncio
import json
from collections.abc import (
    AsyncIterator,
    Callable,
)
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel.api.bff_identity_session import IdentityDiscoverySession
from game_market_intel.api.bff_provider_query import GameRead, Selected
from game_market_intel.api.bff_standing_connection import StandingConnection
from game_market_intel.api.bff_standing_lanes import CompanionLease
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.api.bff_standing_preparation import (
    Preparation,
    companion_id,
)
from game_market_intel.api.bff_trial_bindings import TrialBindingTransport
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointMissing,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.trial_policy import TrialSelection
from game_market_intel.storage.postgresql.disposition_catalog import CONTRACT
from game_market_intel.storage.postgresql.research_trial import selection_manifest

if TYPE_CHECKING:
    from test_profile_review import Lane
else:
    from tests.unit.test_profile_review import Lane


def _standing() -> Lane:
    h = Lane()
    route = h.channel
    route.controller.contract = CONTRACT
    route.controller.build = "b" * 40
    route.reserved = None
    route.companion_current = Mock(return_value=True)
    route.window = route.window.model_copy(update={"uses": ("name", "identity")})
    h.runtime.serial_search = StandingConnection(
        route, owner_pin(route.controller.build, route.controller.trial, h.owner)
    )
    h.runtime.reviewed_search = None
    h.runtime.observation = None
    return h


def _work(h: Lane) -> Preparation:
    assert h.login
    work = Preparation(h.channel, asyncio.get_running_loop().time() + 45)
    query = GameRead(
        purpose="identity",
        owner=h.owner,
        trial=h.channel.controller.trial,
        parent=h.parent.operation,
        slot=0,
        game=1950,
        target=1950,
        rights=digest("scope"),
        until=h.login.admission_deadline,
        selected_product=True,
    )
    encoded = json.dumps([_row(h)]).encode()
    response = IdentityHttpResponse(200, "application/json", str(len(encoded)), encoded)
    value = query.project(response, h.at)
    assert isinstance(value, Selected)
    lease = CompanionLease.bind(query, h.login.session, h.at + timedelta(seconds=10))
    work.retain(lease)
    work.capture(query, h.login.session, value)
    return work


def _row(h: Lane) -> dict[str, object]:
    row = dict(h.row)
    row.pop("summary")
    row.pop("url")
    row["slug"] = "clockwork-orchard"
    return row


@pytest.mark.parametrize(
    "issue",
    [
        "ok",
        "withdrawn",
        "wrong_manifest",
        "stale",
        "other_scope",
        "quota",
        "no-config",
        "no-right",
    ],
)
def test_prepared_manifest_must_be_the_one_just_written(issue: str) -> None:
    h = _standing()
    encoded = json.dumps([_row(h)]).encode()
    h.channel.selection_result = Mock()
    reply = IdentityHttpResponse(200, "application/json", str(len(encoded)), encoded)

    def read(
        query: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        retain: Callable[[CompanionLease], None],
    ) -> object:
        assert permitted(query)
        retain(CompanionLease.bind(query, session, query.until))
        return query.project(reply, h.at)

    h.channel.read.side_effect = read
    h.admission.revision.return_value = 1
    saved = selection_manifest(h.parent.operation)

    def persist(owner: UUID, scope: JointScope, *, standing_parent: UUID) -> UUID:
        assert owner == h.owner and standing_parent == h.parent.operation
        if issue == "withdrawn":
            h.channel.companion_current.return_value = False
        h.admission.manifest.return_value = JointIdentityManifest(
            manifest_id=uuid4() if issue == "wrong_manifest" else saved,
            scope=scope.model_copy(update={"locale": "zh-CN"})
            if issue == "other_scope"
            else scope,
            verified_at=h.at - timedelta(minutes=3),
            expires_at=h.at + timedelta(minutes=-1 if issue == "stale" else 5),
        )
        return saved

    h.admission.prepare.side_effect = persist
    if issue == "quota":
        original = h.admission.permissions.return_value
        (use,) = original.use_versions
        h.admission.permissions.return_value = original.model_copy(
            update={
                "providers": ("igdb", "wikidata"),
                "use_versions": (use, use.model_copy(update={"stream": "wikidata"})),
            }
        )
        h.runtime.resources.configured_streams = ("igdb", "wikidata")
        h.runtime.wikidata_identity = Mock(get_match_entities=AsyncMock())
        wiki = TrialIdentityTransport(
            h.admission, h.owner, h.raw, isolate_provider_failures=True
        )
        h.runtime.identity.side_effect = [
            h.runtime.identity.return_value,
            IdentityDiscoverySession(wiki, h.resolver),
        ]
        h.admission.discovery.side_effect = [
            {"outcome": "admitted"},
            {"outcome": "completed"},
            {"outcome": "admitted"},
            JointStop("quota_exhausted"),
            {"outcome": "completed"},
        ]
    selection = TrialSelection(
        igdb_id=1950,
        selected_title="Clockwork Orchard",
        language="en",
        wikidata_qid="Q42" if issue in ("quota", "no-config", "no-right") else None,
    )
    if issue == "no-right":
        h.runtime.resources.configured_streams = ("igdb", "wikidata")

    async def scenario() -> None:
        result = await BffTrialResearch.prepare(
            h.runtime,
            h.owner,
            selection,
            source_deadline=asyncio.get_running_loop().time() + 20,
        )
        assert result.private_access and result.fresh_source_requests == 4
        assert result.bound_streams == ("igdb",)
        if issue == "quota":
            assert [(v.stream, v.reason) for v in result.binding_exclusions] == [
                ("wikidata", "provider_quota")
            ]
            h.runtime.wikidata_identity.get_match_entities.assert_not_called()
            assert h.admission.discovery.call_count == 5
        if issue in ("no-config", "no-right"):
            reason = "not_configured" if issue == "no-config" else "provider_permission"
            assert [(v.stream, v.reason) for v in result.binding_exclusions] == [
                ("wikidata", reason)
            ]
            assert h.admission.discovery.call_count == 2

    assert h.login
    with authorization_scope(h.login):
        if issue in ("ok", "quota", "no-config", "no-right"):
            asyncio.run(scenario())
            h.channel.selection_result.assert_called_once()
            received = h.channel.selection_result.call_args.args[0]
            assert received.calls == 4 and received.game == selection.igdb_id
            assert received.scope == h.admission.manifest.return_value.scope.sha256
        else:
            with pytest.raises(JointStop):
                asyncio.run(scenario())
            h.channel.selection_result.assert_not_called()
    h.channel.read.assert_called_once()
    h.admission.prepare.assert_called_once()
    h.admission.manifest.assert_called_once()
    assert not h.raw.mock_calls and not h.resolver.mock_calls


@pytest.mark.parametrize(
    ("status", "mode"),
    [
        (401, "ok"),
        (403, "ok"),
        (429, "ok"),
        (403, "lost"),
        (401, "large"),
        (429, "cut"),
        (429, "old"),
    ],
)
def test_known_rejection_preserves_its_own_meter(status: int, mode: str) -> None:
    h = _standing()
    calls: list[str] = []
    sent: list[str] = []

    def command(
        owner: UUID, op: UUID, action: str, **kwargs: object
    ) -> dict[str, object]:
        assert owner == h.owner
        calls.append(action)
        if action == "permit":
            return {"outcome": "permitted", "remaining_requests": 0}
        if action == "observe":
            assert kwargs["maximum_bytes"] == 3
            if mode == "lost":
                return {"outcome": "unconfirmed"}
        return {"outcome": "admitted" if action == "begin" else "completed"}

    h.admission.discovery.side_effect = command

    class Cut(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield b"x"
            raise httpx.ReadError("Synthetic interrupted stream")

    async def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        if mode == "cut":
            return httpx.Response(status, stream=Cut())
        if mode == "large":
            return httpx.Response(status, content=b"x" * 65537)
        return httpx.Response(status, content=b"abc")

    async def scenario() -> None:
        work = _work(h)
        transport = TrialBindingTransport(
            h.admission,
            h.owner,
            "itad",
            preparation=None if mode == "old" else work,
            isolate_provider_failures=True,
            transport=httpx.MockTransport(handle),
        )
        await transport.begin()
        req = httpx.Request("GET", "https://api.isthereanydeal.com/games/lookup/v1")
        try:
            if mode == "lost":
                with pytest.raises(JointStop, match="dispatch_unknown"):
                    await transport.handle_async_request(req)
                assert transport.failed
            else:
                for _ in range(2):
                    with pytest.raises(JointMissing) as error:
                        await transport.handle_async_request(req)
                    assert error.value.reason == (
                        "upstream_unavailable"
                        if mode == "cut"
                        else "invalid_upstream_response"
                        if mode == "large"
                        else "provider_quota"
                        if status == 429
                        else "provider_permission"
                    )
                if mode == "ok":
                    assert work.reconciled(5) == h.parent.operation
        finally:
            await transport.close_owned()

    assert h.login
    with authorization_scope(h.login):
        asyncio.run(scenario())
    end = "finish" if mode in ("old", "cut", "large") else "observe"
    assert calls == ["begin", "permit", end, "close"]
    assert sent == ["/games/lookup/v1"]


@pytest.mark.parametrize(
    "issue",
    ["ok", "withdraw-critic", "withdraw-wiki", "lost", "duplicate", "expired"],
)
def test_reserved_once_and_rechecked_at_send(issue: str) -> None:
    h = _standing()
    sent: list[str] = []
    permitted: list[str] = []

    def command(owner: UUID, op: UUID, action: str, **kwargs: object) -> dict[str, str]:
        assert owner == h.owner
        if action == "permit":
            key = str(kwargs["key"])
            provider = key.split(":")[0]
            assert op == companion_id(h.parent.operation, provider)
            permitted.append(key)
            if (issue, provider) in (
                ("withdraw-critic", "opencritic"),
                ("withdraw-wiki", "wikidata"),
            ):
                h.channel.companion_current.return_value = False
            return {"outcome": "permitted"}
        if action == "observe" and issue == "lost" and len(sent) == 2:
            return {"outcome": "unconfirmed"}
        return {"outcome": "admitted" if action == "begin" else "completed"}

    h.admission.discovery.side_effect = command

    async def handle(r: httpx.Request) -> httpx.Response:
        sent.append(r.url.path)
        return httpx.Response(200, content=b"[]")

    async def wiki() -> WikidataHttpResponse:
        sent.append("wiki")
        return WikidataHttpResponse(200, "application/json", "2", False, b"{}")

    async def scenario() -> None:
        work = _work(h)
        first = TrialIdentityTransport(h.admission, h.owner, h.raw)
        first.bind_selection(work)
        await first.begin()
        if issue == "expired":
            work.deadline = 0
        try:
            await first._call("wikidata:match_enrichment", wiki)
        finally:
            await first.close()
        for provider, host, paths in (
            (
                "opencritic",
                "opencritic-api.p.rapidapi.com",
                ("/game/search", "/game/42"),
            ),
            (
                "itad",
                "api.isthereanydeal.com",
                ("/games/lookup/v1", "/games/info/v2", "/games/prices/v3"),
            ),
        ):
            transport = TrialBindingTransport(
                h.admission,
                h.owner,
                "opencritic" if provider == "opencritic" else "itad",
                preparation=work,
                transport=httpx.MockTransport(handle),
            )
            await transport.begin()
            try:
                for path in paths:
                    req = httpx.Request(
                        "POST" if "prices" in path else "GET", "https://" + host + path
                    )
                    await transport.handle_async_request(req)
                    if issue == "duplicate":
                        await transport.handle_async_request(req)
            finally:
                await transport.close_owned()
        assert work.reconciled(len(sent) + 4) == h.parent.operation
        with pytest.raises(JointStop):
            work.reconciled(len(sent) + 3)

    assert h.login
    with authorization_scope(h.login):
        if issue == "ok":
            asyncio.run(scenario())
        else:
            with pytest.raises(JointStop):
                asyncio.run(scenario())
    expected = {
        "ok": (6, 6),
        "withdraw-wiki": (1, 0),
        "withdraw-critic": (2, 1),
        "expired": (0, 0),
        "duplicate": (2, 2),
        "lost": (2, 2),
    }
    assert (len(permitted), len(sent)) == expected[issue]
    assert len(permitted) == len(set(permitted))
    assert h.raw.mock_calls == []


@pytest.mark.parametrize(
    "issue",
    [
        "session",
        "other-source",
        "wrong-id",
        "oversize",
        "stolen",
        "unreserved",
        "count",
        "wrong-account",
        "no-proof",
    ],
)
def test_wrong_scope_never_produces_a_companion(issue: str) -> None:
    h = _standing()

    async def scenario() -> None:
        work = _work(h)
        if issue == "session":
            assert h.login
            with authorization_scope(replace(h.login, session=uuid4())):
                work.require_current()
        elif issue == "no-proof":
            h.channel.companion_current = None
            work.require_current()
        elif issue == "count":
            work.reconciled(5)
        else:
            op = companion_id(h.parent.operation, "itad")
            work.check(
                uuid4() if issue == "wrong-account" else h.owner,
                uuid4() if issue == "wrong-id" else op,
                "steam" if issue == "other-source" else "itad",
                "opencritic:search" if issue == "stolen" else "itad:lookup",
                65537 if issue == "oversize" else 65536,
                sending=issue == "unreserved",
            )

    assert h.login
    with authorization_scope(h.login), pytest.raises(JointStop):
        asyncio.run(scenario())
    h.admission.discovery.assert_not_called()
