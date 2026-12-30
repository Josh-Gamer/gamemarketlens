"""Standing profile tasks in the logged-in preparation path, with synthetic I/O."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.api import bff_profile_review as profile
from game_market_intel.api import bff_standing_name as names
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_provider_query import GameRead, Projection
from game_market_intel.api.bff_standing_connection import StandingConnection
from game_market_intel.api.bff_standing_exchange import Job, Submitted
from game_market_intel.api.bff_standing_wait import Handoff
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.discovery_observation import (
    reset_discovery_observer,
    set_discovery_observer,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql.acquisition_catalog import CONTRACT

if TYPE_CHECKING:
    from test_profile_review import BODY, REFUSED, Lane
else:
    from tests.unit.test_profile_review import BODY, REFUSED, Lane


def _setup() -> Lane:
    lane = Lane()
    host = lane.channel.controller
    host.contract = CONTRACT
    host.build = "1" * 40
    lane.channel.window = lane.channel.window.model_copy(
        update={"uses": ("name", "profile")}
    )
    lane.runtime.reviewed_search = None
    lane.runtime.serial_search = StandingConnection(
        lane.channel,
        names.owner_pin(host.build, host.trial, lane.owner),
        intake=True,
    )
    return lane


def test_enabled_relay_requires_selection_before_offer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane = _setup()
    lane.channel.choice_relay = Mock()
    offer = Mock()
    monkeypatch.setattr(profile, "await_offer", offer)
    with pytest.raises(JointStop) as refusal:
        lane.run(dispatch=True)
    assert refusal.value.reason == "identity_admission"
    offer.assert_not_called()
    lane.channel.read.assert_not_called()
    assert not lane.raw.mock_calls and not lane.runtime.client.mock_calls


def test_receiver_ends_after_profile_wake(monkeypatch: pytest.MonkeyPatch) -> None:
    lane = _setup()
    relay = lane.channel.choice_relay = Mock()
    relay.waiting_allowed.return_value = True
    request = ProfileRequest.model_validate(
        {
            **BODY,
            "selection": {"challenge": "0" + "a" * 63, "candidate": "idc-" + "b" * 12},
        }
    )

    def offer(job: Job, remaining: Callable[[], float]) -> Handoff:
        assert job.selection is not None and job.current() and remaining() > 24
        handoff = Handoff(Submitted(job, 2))
        assert handoff.receiver_available()

        def refreshed(owner: UUID) -> object:
            assert owner == lane.owner
            relay.waiting_allowed.return_value = False
            return lane.admission.permissions.return_value

        lane.admission.permissions.side_effect = refreshed
        return handoff

    monkeypatch.setattr(profile, "await_offer", offer)

    async def run() -> None:
        with pytest.raises(JointStop) as error:
            await profile.review_profile(
                lane.runtime,
                lane.owner,
                request,
                source_deadline=asyncio.get_running_loop().time() + 120,
            )
        assert error.value.reason == "identity_admission"

    observed: list[dict[str, object]] = []
    token = set_discovery_observer(observed.append)
    try:
        with authorization_scope(lane.login):
            asyncio.run(run())
    finally:
        reset_discovery_observer(token)
    assert {"profile_stage": "receiver_unavailable"} in observed
    assert relay.waiting_allowed.call_count == 2
    lane.admission.discovery.assert_not_called()
    lane.channel.read.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "no-offer",
        "other-task",
        "withdrawn",
        "rotating",
        "other-owner",
        "old-expired",
        "backward",
        "closed",
        "permission",
        "ordinal",
        "wrong-purpose",
        "target",
        "no-witness",
        "late",
        "identity",
        "parent-close",
        "ack",
    ],
)
def test_profile_intake(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    lane = _setup()
    events: list[str] = []
    raw = "synthetic profile witness"
    witness = Mock()
    monkeypatch.setattr(names.Observation, "model_validate_json", lambda _: witness)
    if fault == "identity":
        lane.row["name"] = "Other game"

    def offer(job: Job, remaining: Callable[[], float]) -> Handoff:
        events.append("task")
        assert job.source is lane.channel and job.current()
        assert remaining() > 24 and lane.login and job.session == lane.login.session
        assert isinstance(job.request, GameRead)
        assert job.request.parent == lane.parent.operation
        assert job.request.purpose == "profile"
        assert job.deadline <= min(lane.login.admission_deadline, job.request.until)
        if fault == "no-offer":
            raise TimeoutError()
        if fault == "other-task":
            return Handoff(Submitted(Mock(), 1))
        if fault == "withdrawn":
            lane.admission.window.return_value = Mock()
        if fault == "permission":
            lane.admission.permissions.return_value = Mock()
        first = lane.admission.window.return_value
        if fault in {"rotating", "old-expired", "backward"}:
            delta = timedelta(seconds=-1 if fault == "backward" else 1)
            lane.admission.window.return_value = first.model_copy(
                update={
                    "starts_at": first.starts_at + delta,
                    "ends_at": first.ends_at + delta,
                }
            )
            if fault == "old-expired":
                lane.runtime.clock = lambda: first.ends_at
        if fault == "other-owner":
            lane.admission.window.return_value = first.model_copy(
                update={"owner_user_id": uuid4()}
            )
        if fault == "closed":
            lane.admission.window.return_value = first.model_copy(
                update={"closed": True}
            )
        witness.window = lane.channel.window
        witness.intent = job.request.rights
        witness.lane = "name" if fault == "wrong-purpose" else "profile"
        witness.ordinal = 2 if fault == "ordinal" else 1
        witness.evidence.manifest.order.deadline = (
            datetime.now(UTC) + timedelta(seconds=10)
            if fault == "late"
            else job.deadline
        )
        return Handoff(Submitted(job, 1))

    def record(
        owner: UUID, parent: UUID, action: str, **kwargs: object
    ) -> dict[str, str]:
        assert owner == lane.owner and parent == lane.parent.operation
        events.append(action)
        if action == "close" and fault == "parent-close":
            raise TimeoutError()
        return {"outcome": "admitted" if action == "begin" else "completed"}

    def read(
        query: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        profile_claim: Callable[[GameRead, str], None],
    ) -> Projection:
        events.append("claim")
        if fault != "no-witness":
            profile_claim(
                query.model_copy(update={"parent": uuid4()})
                if fault == "target"
                else query,
                raw,
            )
        events.append("draw")
        return lane.read(query, session, permitted)

    def receive(task: Submitted, observation: str, value: Projection) -> None:
        assert events[-1] == "close"
        assert task.job.current() and observation == sha256(raw.encode()).hexdigest()
        assert isinstance(value, ProjectedIgdbGameProfile)
        assert len(task._digest(value)) == 64
        events.append("receipt")
        if fault == "ack":
            raise TimeoutError("private details")

    monkeypatch.setattr(profile, "await_offer", offer)
    monkeypatch.setattr(Submitted, "receive", receive)
    lane.admission.discovery.side_effect = record
    lane.channel.read.side_effect = read
    if fault in {"ok", "rotating"}:
        result = lane.run(dispatch=True)
        assert result.release_assessment
        assert result.release_assessment.verdict == "supported"
    else:
        rejected = (*REFUSED, TimeoutError) if fault == "parent-close" else REFUSED
        with pytest.raises(rejected) as error:
            lane.run(dispatch=True)
        assert "private details" not in str(error.value)
    if fault in {
        "no-offer",
        "other-task",
        "withdrawn",
        "permission",
        "other-owner",
        "old-expired",
        "backward",
        "closed",
    }:
        assert events == ["task"]
    elif fault in {"target", "wrong-purpose", "ordinal", "late"}:
        assert events == ["task", "begin", "claim", "close"]
    else:
        expected = ["task", "begin", "claim", "draw", "close"]
        if fault in {"ok", "rotating", "ack"}:
            expected.append("receipt")
        assert events == expected
    assert not lane.raw.mock_calls and not lane.runtime.client.mock_calls


def test_cancel_profile_wait_does_not_admit(monkeypatch: pytest.MonkeyPatch) -> None:
    lane = _setup()
    entered, send = Event(), Event()

    def pause(job: Job, remaining: Callable[[], float]) -> Handoff:
        entered.set()
        assert send.wait(5)
        return Handoff(Submitted(job, 1))

    monkeypatch.setattr(profile, "await_offer", pause)
    facade = Mock(spec=BffDirectResearchRuntime)
    facade._trial = lane.runtime
    facade._prepare_trial_owned = BffDirectResearchRuntime._prepare_trial_owned.__get__(
        facade
    )

    async def run() -> None:
        request = ProfileRequest.model_validate(BODY)
        task = asyncio.create_task(
            BffDirectResearchRuntime.prepare_trial(facade, lane.owner, request)
        )
        try:
            assert await asyncio.to_thread(entered.wait, 3)
            task.cancel()
            await asyncio.sleep(0)
        finally:
            send.set()
        with pytest.raises(asyncio.CancelledError):
            await task

    with authorization_scope(lane.login):
        asyncio.run(run())
    assert not lane.admission.discovery.called
    assert not lane.channel.read.called
