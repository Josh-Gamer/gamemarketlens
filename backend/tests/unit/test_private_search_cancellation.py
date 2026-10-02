"""Disconnected private searches finish owned cleanup before propagating cancel."""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransportTimeoutError,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.trial_policy import ResearchTrialConfiguration

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
    from test_neutral_trial_entry import PreparedAdmission
    from test_private_discovery_failures import Failing
else:
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_neutral_trial_entry import PreparedAdmission
    from tests.unit.test_private_discovery_failures import Failing


class DiscoveryAdmission(PreparedAdmission):
    def __init__(self) -> None:
        super().__init__()
        self.quarantined = False

    def window(self, owner: UUID, *, start: bool = False) -> Any:
        return super().window(owner)

    def discovery(self, *args: Any, **values: Any) -> dict[str, Any]:
        if args[2] == "begin" and self.quarantined:
            raise JointStop("dispatch_unknown")
        result = super().discovery(*args, **values)
        if args[2] == "close":
            self.quarantined = values["failed"]
        return result


class PausedIdentity(Failing):
    def __init__(self, stage: str, *, uncertain: bool = False) -> None:
        super().__init__("", "")
        self.stage = stage
        self.uncertain = uncertain
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.calls: list[str] = []

    async def pause(self, stage: str) -> None:
        self.calls.append(stage)
        if self.stage == stage:
            self.started.set()
            await self.release.wait()
            if self.uncertain:
                raise IdentityTransportTimeoutError

    async def acquire_app_token(
        self, client_id: str, client_secret: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.pause("token")
        return await super().acquire_app_token(
            client_id, client_secret, timeout_seconds=timeout_seconds
        )

    async def validate_app_token(
        self, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.pause("validate")
        return await super().validate_app_token(token, timeout_seconds=timeout_seconds)

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.pause("games")
        return await super().query_games(
            client_id, token, query, timeout_seconds=timeout_seconds
        )

    async def revoke_app_token(
        self, client_id: str, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.pause("revoke")
        return await super().revoke_app_token(
            client_id, token, timeout_seconds=timeout_seconds
        )


def runtime(admission: DiscoveryAdmission, raw: PausedIdentity) -> BffTrialResearch:
    unused = cast(Any, None)
    return BffTrialResearch(
        configuration=ResearchTrialConfiguration(
            version="private-research-v2",
            trial_id=fixtures.TRIAL,
            owner_user_id=fixtures.OWNER,
        ),
        admission=cast(Any, admission),
        history=unused,
        settings=unused,
        cost=unused,
        sources=unused,
        resources=unused,
        keys=cast(
            Any,
            SimpleNamespace(
                configured=lambda provider: provider == "igdb",
                igdb=lambda: IdentityCredentials(
                    "synthetic-client", "synthetic-secret"
                ),
            ),
        ),
        identity_transport=raw,
        wikidata_identity=raw,
        client=unused,
        clock=lambda: fixtures.NOW,
        monotonic=time.monotonic,
        observation=None,
        supplements=unused,
    )


REQUEST = GameIdentityMatchResolveRequest(game_name="Clockwork Orchard", language="en")


@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_disconnect_drains_one_search_and_allows_next_explicit_search(
    stage: str,
) -> None:
    async def check() -> None:
        admission = DiscoveryAdmission()
        raw = PausedIdentity(stage)
        service = runtime(admission, raw)
        task = asyncio.create_task(service.search(fixtures.OWNER, REQUEST))
        await asyncio.wait_for(raw.started.wait(), timeout=2)
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done()
        raw.release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, timeout=2)
        assert raw.calls == ["token", "validate", "games", "revoke"]
        assert admission.calls[-1] == ("close", {"failed": False})
        assert not admission.quarantined
        found = await service.search(fixtures.OWNER, REQUEST)
        assert found.matches.matches
        assert raw.calls == ["token", "validate", "games", "revoke"] * 2
        assert [action for action, _ in admission.calls].count("begin") == 2
        assert [action for action, _ in admission.calls].count("close") == 2

    asyncio.run(check())


def test_cancel_before_search_dispatch_creates_no_operation() -> None:
    async def check() -> None:
        admission = DiscoveryAdmission()
        raw = PausedIdentity("token")
        task = asyncio.create_task(
            runtime(admission, raw).search(fixtures.OWNER, REQUEST)
        )
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert admission.calls == []
        assert raw.calls == []

    asyncio.run(check())


@pytest.mark.parametrize("stage", ["token", "revoke"])
def test_real_provider_uncertainty_is_still_terminal_after_disconnect(
    stage: str,
) -> None:
    async def check() -> None:
        admission = DiscoveryAdmission()
        raw = PausedIdentity(stage, uncertain=True)
        service = runtime(admission, raw)
        task = asyncio.create_task(service.search(fixtures.OWNER, REQUEST))
        await asyncio.wait_for(raw.started.wait(), timeout=2)
        task.cancel()
        raw.release.set()
        with pytest.raises(JointStop, match="dispatch_unknown"):
            await asyncio.wait_for(task, timeout=2)
        assert admission.calls[-1] == ("close", {"failed": True})
        assert admission.quarantined
        calls = list(raw.calls)
        with pytest.raises(JointStop, match="dispatch_unknown"):
            await service.search(fixtures.OWNER, REQUEST)
        assert raw.calls == calls
        assert raw.calls.count("token") == 1
        assert raw.calls.count("revoke") == (0 if stage == "token" else 1)

    asyncio.run(check())
