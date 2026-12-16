"""SC132 _search_owned integration under a standing hold.

The runtime must import StandingConnection and use its real covers(). Only
the DB admission, scheduling backend and provider boundaries are synthetic.
Do not install aliases for a missing implementation or mark failures xfail.
The owned worker cancellation test is distinct from a browser disconnect,
where BffTrialResearch.search intentionally drains already admitted work.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event
from time import monotonic
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_trial_runtime as runtime
from game_market_intel.api.bff_lookup_host import Host, Search
from game_market_intel.api.bff_provider_window import Discovery, Window
from game_market_intel.api.bff_search_admission import Gate, search_draw
from game_market_intel.api.bff_standing_connection import StandingConnection
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.models import IdentityResolveData
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
    identity_result,
)
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.trial_policy import (
    TRIAL_DURATION,
    ResearchTrialConfiguration,
    ResearchTrialWindow,
)
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT

# The first query has a reviewed local ID in the existing alias fixtures.
# The second exercises all original hint fields. Neither is ever submitted.
_ALIAS = GameIdentityMatchResolveRequest(
    game_name="刺客信条：幻景", language="zh-Hans", platform="Windows", region="CN"
)
_HINTS = GameIdentityMatchResolveRequest(
    game_name="Synthetic Compass",
    language="en",
    platform="Windows",
    region="US",
    release_or_edition="Original",
)
_EMPTY = b'{"search":[]}'


class Run:
    def __init__(self, patch: pytest.MonkeyPatch) -> None:
        self.owner, self.trial = uuid4(), uuid4()
        self.now = datetime.now(UTC)
        self.session = BusinessSessionAuthorization(
            self.owner, uuid4(), bytes(32), self.now + timedelta(hours=1)
        )
        self.parent = ResearchTrialWindow(
            version="private-research-v2",
            trial_id=self.trial,
            owner_user_id=self.owner,
            starts_at=self.now,
            ends_at=self.now + TRIAL_DURATION,
            retention_until=None,
        )
        self.permissions = TrialPermissions(
            outcome="available",
            providers=("igdb", "wikidata"),
            canonical_sources=("IGDB", "Wikidata"),
            retention_until=None,
            use_versions=tuple(
                TrialSourceUse(
                    stream="igdb" if source == "igdb" else "wikidata",
                    version="synthetic-v1",
                    storage=False,
                    model_text=False,
                    model_metrics=False,
                    display=True,
                    export=False,
                )
                for source in ("igdb", "wikidata")
            ),
        )
        self.window = Window(
            pin=digest("hold"),
            authorization=digest("independent decision"),
            starts=self.now - timedelta(minutes=11),
            ends=self.now + timedelta(hours=1),
            purpose="product",
            uses=("name",),
            identities=(),
            turns=5,
            period_seconds=600,
        )
        build = "b" * 40
        self.host = Mock(spec=Host, trial=self.trial, build=build, contract=CONTRACT)
        self.events: list[str] = []
        self.allowed = True
        self.operation: UUID | None = None
        self.original = _HINTS
        self.failure = ""
        self.wait_for_cancel: Callable[[], None] | None = None
        self.admission = Mock()
        self.admission.window.return_value = self.parent
        self.admission.permissions.side_effect = self.read_permissions
        self.admission.discovery.side_effect = self.record
        self.scheduler = Mock(scheduled=True)
        self.scheduler.provider.side_effect = lambda _work: nullcontext()
        self.wiki = Mock()
        self.wiki.search_entities = AsyncMock(side_effect=self.wiki_search)
        self.wiki.get_match_entities = AsyncMock(
            side_effect=AssertionError("extra read")
        )
        self.transport = Mock()
        self.keys = Mock()
        self.keys.configured.return_value = False
        controller = Discovery(
            self.window,
            self.host,
            Mock(side_effect=AssertionError),
            lambda: self.allowed,
        )
        self.audience = digest(
            ["serial-name-owner-v1", build, str(self.trial), str(self.owner)]
        )
        hold = igdb_maintenance.IssuanceHold()
        hold.bind(self.window.pin, audience=self.audience)
        patch.setattr(igdb_maintenance, "issuance", hold)
        self.connection = StandingConnection(controller, self.audience)
        self.admit = Mock(side_effect=self.review)
        patch.setattr(StandingConnection, "admit", self.admit)
        self.ordinary = AsyncMock(side_effect=self.unreviewed)
        patch.setattr(IdentityResolverService, "resolve", self.ordinary)
        self.app = runtime.BffTrialResearch(
            configuration=ResearchTrialConfiguration(
                version="private-research-v2",
                trial_id=self.trial,
                owner_user_id=self.owner,
            ),
            admission=self.admission,
            history=Mock(),
            settings=Mock(),
            cost=Mock(),
            sources=Mock(),
            resources=Mock(),
            keys=self.keys,
            identity_transport=self.transport,
            wikidata_identity=self.wiki,
            client=Mock(),
            clock=lambda: self.now,
            monotonic=monotonic,
            observation=None,
            supplements=Mock(),
            source_gate=self.scheduler,
            serial_search=self.connection,
        )

    def read_permissions(self, owner: UUID) -> TrialPermissions:
        assert owner == self.parent.owner_user_id
        self.events.append("permissions")
        if self.failure == "permissions":
            raise JointStop("source_permission")
        return self.permissions

    def record(
        self, owner: UUID, operation: UUID, action: str, **values: Any
    ) -> dict[str, str]:
        assert owner == self.parent.owner_user_id
        if action == "begin":
            assert self.operation is None
            self.operation = operation
        assert operation == self.operation
        self.events.append(action)
        if action == "permit":
            assert values["key"] == "wikidata:search"
            assert values["maximum_bytes"] == 131072
        if action == "observe":
            assert values["maximum_bytes"] == len(_EMPTY)
        states = {"begin": "admitted", "permit": "permitted"}
        return {"outcome": states.get(action, "completed")}

    async def wiki_search(self, *args: Any, **kwargs: Any) -> WikidataHttpResponse:
        self.events.append("wiki")
        return WikidataHttpResponse(
            200, "application/json", str(len(_EMPTY)), False, _EMPTY
        )

    async def unreviewed(self, request: object) -> IdentityServiceResult:
        self.events.append("ordinary")
        if self.failure == "independent":
            raise IdentityServiceError("identity_configuration", "Unavailable.", 503)
        return identity_result(IdentityResolveData(request_mode="name", candidates=()))

    @contextmanager
    def companion(self) -> Iterator[Callable[[], bool]]:
        self.events.append("lock")
        try:
            yield lambda: self.allowed
        finally:
            self.events.append("unlock")

    def registered(
        self, operation: UUID, request: GameIdentityMatchResolveRequest
    ) -> tuple[Discovery, Callable[..., Any]]:
        # Discovery.run still enforces owner, session, search pin and draw.
        # The execution boundary below cannot contact a provider.
        search = Search(mode="name", **request.model_dump())
        packet = Mock(search=search)
        packet.manifest.order.owner_id = self.owner
        worker = Mock(spec=Host, trial=self.trial)

        def controlled(
            payload: object, owner: UUID, session: UUID, active: Callable[[], bool]
        ) -> tuple[()]:
            assert payload is packet and owner == self.owner
            assert session == self.session.session and active()
            self.events.append("controlled")
            return ()

        worker.run.side_effect = controlled
        result = Discovery(
            self.window,
            worker,
            lambda: packet,
            lambda: self.allowed,
            reserved=(search_draw(operation), self.session.session),
        )
        return result, self.companion

    def review(
        self,
        owner: UUID,
        trial: UUID,
        operation: UUID,
        request: GameIdentityMatchResolveRequest,
        *,
        parent: ResearchTrialWindow,
        permissions: TrialPermissions,
        scheduled: bool,
        parent_active: Callable[[], bool],
    ) -> tuple[Discovery, Callable[..., Any]]:
        self.events.append("check")
        assert owner == self.owner and trial == self.trial
        assert operation == self.operation and request == self.original
        assert request is not self.original and scheduled is True
        assert current_authorization() is self.session
        assert parent == self.parent and permissions == self.permissions
        if self.wait_for_cancel is not None:
            self.wait_for_cancel()
        if not parent_active():
            self.events.append("inactive")
            raise Unconfirmed()
        if not self.allowed or self.failure == "denied":
            raise Unconfirmed()
        if self.failure == "lost-ack":
            raise TimeoutError("synthetic acknowledgement missing")
        self.events.append("committed-readback")
        return self.registered(operation, request)

    def execute(self) -> TrialSearchData:
        with authorization_scope(self.session):
            return asyncio.run(
                self.app._search_owned(self.session.owner, self.original)
            )

    def neither(self) -> None:
        assert not {"permit", "wiki", "controlled", "ordinary"}.intersection(
            self.events
        )
        self.ordinary.assert_not_awaited()
        self.wiki.search_entities.assert_not_awaited()
        self.wiki.get_match_entities.assert_not_awaited()
        assert not self.transport.mock_calls


@pytest.mark.parametrize("request_data", [_ALIAS, _HINTS])
def test_committed_readback_precedes_both_sources(
    monkeypatch: pytest.MonkeyPatch,
    request_data: GameIdentityMatchResolveRequest,
) -> None:
    run = Run(monkeypatch)
    run.original = request_data
    response = run.execute()
    assert {p.provider: p.status for p in response.matches.provider_statuses} == {
        "igdb": "empty",
        "wikidata": "empty",
    }
    events = run.events
    assert events.index("begin") < events.index("check")
    assert events.index("permissions") < events.index("check")
    assert events.index("committed-readback") < events.index("controlled")
    assert events.index("committed-readback") < events.index("permit")
    order = ["permit", "lock", "wiki", "unlock", "observe", "close"]
    assert [e for e in events if e in order] == order
    assert events.count("controlled") == events.count("wiki") == 1
    assert run.scheduler.require_dispatch.call_count >= 2
    run.admit.assert_called_once()
    run.ordinary.assert_not_awaited()
    run.wiki.get_match_entities.assert_not_awaited()


@pytest.mark.parametrize("reason", ["denied", "lost-ack", "disabled", "permissions"])
def test_selected_owner_has_no_implicit_fallback(
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
) -> None:
    run = Run(monkeypatch)
    run.failure = reason
    if reason == "disabled":
        run.allowed = False
        assert run.connection.covers(run.owner)
    with pytest.raises(JointStop):
        run.execute()
    run.neither()
    if reason in {"denied", "lost-ack"}:
        run.admit.assert_called_once()
        assert "check" in run.events
    if reason == "permissions":
        assert "permissions" in run.events
        run.admit.assert_not_called()
    if "begin" in run.events:
        assert run.events[-1] == "close"


@pytest.mark.parametrize("case", ["unscheduled", "dual-controller"])
def test_invalid_startup_stops_before_fork(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    run = Run(monkeypatch)
    if case == "unscheduled":
        run.scheduler.scheduled = False
    else:
        run.app = replace(run.app, reviewed_search=run.connection.controller)
    with pytest.raises(JointStop):
        run.execute()
    run.neither()
    run.admit.assert_not_called()


def test_parent_deadline_is_not_reset_by_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = Run(monkeypatch)
    monkeypatch.setattr(runtime, "SEARCH_SCOPE_SECONDS", 0.0)
    with pytest.raises(JointStop):
        run.execute()
    run.neither()
    if run.admit.called:
        assert "inactive" in run.events


@pytest.mark.parametrize("after_check", [False, True])
def test_cancelling_owned_worker_marks_pending_admission_inactive(
    monkeypatch: pytest.MonkeyPatch,
    after_check: bool,
) -> None:
    run = Run(monkeypatch)
    release = Event()

    async def cancel() -> None:
        entered = asyncio.Event()
        loop = asyncio.get_running_loop()

        def block() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5), "test barrier timed out"

        if after_check:
            # A cancellation may arrive after the final cooperative poll.
            def deliver(
                *args: Any, **kwargs: Any
            ) -> tuple[Discovery, Callable[..., Any]]:
                result = run.review(*args, **kwargs)
                block()
                return result

            run.admit.side_effect = deliver
        else:
            run.wait_for_cancel = block
        work = run.app._search_owned(run.owner, run.original)
        task = asyncio.create_task(work)
        try:
            await asyncio.wait_for(entered.wait(), timeout=3)
            task.cancel()
            await asyncio.sleep(0)  # allow await_worker to set its cancellation flag
        finally:
            release.set()
        with pytest.raises((asyncio.CancelledError, JointStop)):
            await asyncio.wait_for(task, timeout=3)

    with authorization_scope(run.session):
        asyncio.run(cancel())
    if after_check:
        assert "committed-readback" in run.events and "inactive" not in run.events
    else:
        assert "inactive" in run.events and "committed-readback" not in run.events
    assert run.events.count("close") == 1 and run.events[-1] == "close"
    assert run.admission.discovery.call_args.kwargs["failed"] is True
    run.neither()


@pytest.mark.parametrize("ordinary", [True, False])
def test_ordinary_route_and_unaffected_owner_keep_their_own_authority(
    monkeypatch: pytest.MonkeyPatch,
    ordinary: bool,
) -> None:
    run = Run(monkeypatch)
    if ordinary:
        run.app = replace(run.app, serial_search=None)
        monkeypatch.setattr(
            igdb_maintenance, "issuance", igdb_maintenance.IssuanceHold()
        )
    else:
        other = uuid4()
        assert not run.connection.covers(other)
        run.failure = "independent"
        run.parent = run.parent.model_copy(update={"owner_user_id": other})
        run.session = replace(run.session, owner=other, session=uuid4())
    response = run.execute()
    status = {p.provider: p.status for p in response.matches.provider_statuses}
    assert status["wikidata"] == "empty"
    if ordinary:
        assert status["igdb"] == "empty"
    else:
        assert status["igdb"] == "unavailable"
    run.admit.assert_not_called()
    assert not {"check", "lock", "controlled"}.intersection(run.events)
    assert run.events.count("wiki") == 1
    assert run.events.count("close") == run.events.count("permissions") == 1
    assert run.events[-2:] == ["close", "permissions"]


def test_legacy_gate_keeps_its_four_argument_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = Run(monkeypatch)
    serial = Gate(run.host, Mock(), Mock(), run.audience, Mock())

    def old(
        gate: Gate,
        owner: UUID,
        trial: UUID,
        operation: UUID,
        request: GameIdentityMatchResolveRequest,
    ) -> tuple[Discovery, Callable[..., Any]]:
        assert gate is serial and owner == run.owner and trial == run.trial
        run.events.append("legacy")
        return run.registered(operation, request)

    monkeypatch.setattr(Gate, "admit", old)
    run.app = replace(run.app, serial_search=serial)
    run.execute()
    run.admit.assert_not_called()
    assert run.events.count("legacy") == 1
    assert run.events.index("legacy") < run.events.index("controlled")
    assert run.events.index("legacy") < run.events.index("wiki")


@pytest.mark.parametrize("changed", ["owner", "trial", "deployment"])
def test_wrong_audience_never_inherits_the_standing_scope(
    monkeypatch: pytest.MonkeyPatch,
    changed: str,
) -> None:
    run = Run(monkeypatch)
    owner = run.owner
    assert run.connection.covers(owner)
    if changed == "owner":
        owner = uuid4()
    elif changed == "trial":
        run.host.trial = uuid4()
    else:
        run.host.build = "c" * 40
    assert not run.connection.covers(owner)
    run.admit.assert_not_called()
    run.neither()
