"""The owner session and stored authority precede any attempt to issue a request."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
)
from game_market_intel.services.experiment_sequence import Statement
from game_market_intel.services.experiment_snapshot import Contact, Snapshot
from game_market_intel.services.experiment_supervisor import (
    Supervisor,
    Witness,
    attempt,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)

if TYPE_CHECKING:
    from test_experiment_bridge import NOW, service
else:
    from tests.unit.test_experiment_bridge import NOW, service


def test_no_implicit_admission_or_credential_request() -> None:
    bridge, reads, transactions = service()
    bridge.register()
    auth = bridge.approval
    witness = Mock(spec=Witness)
    witness.matches.side_effect = lambda b, isolated: b is bridge and isolated is False
    witness.statement.return_value = Statement(
        auth.scope.seal, auth.budget, auth.day, {}, ()
    )
    factory = Mock()
    r = Mock(spec=JointCollectorResources)
    r.synthetic = False
    r.transport_factory = None
    run = Supervisor(bridge, InlineResearchReportExecutor(), r, witness, factory)
    assert asyncio.run(run.step()) == "admission"
    with pytest.raises(ValueError, match="stopped"):
        asyncio.run(run.step())
    assert len(reads) == 2
    transactions[1].commit.assert_not_called()
    factory.assert_not_called()
    witness.authorize.assert_not_called()
    assert run.worker is None
    with pytest.raises(ValueError, match="environment"):
        replace(run, isolated=True).read()
    witness.statement.return_value = Statement(
        auth.scope.seal, "a" * 64, auth.day, {}, ()
    )
    with pytest.raises(ValueError):
        replace(run).read()
    factory.assert_not_called()


@pytest.mark.parametrize("failure", [TimeoutError, asyncio.CancelledError])
def test_interrupted_step_is_never_repeated(
    failure: type[BaseException], monkeypatch: pytest.MonkeyPatch
) -> None:
    bridge, _, _ = service()
    execute = AsyncMock(side_effect=failure)
    monkeypatch.setattr(Supervisor, "_advance", execute)
    run = Supervisor(bridge, InlineResearchReportExecutor(), Mock(), Mock(), Mock())
    with pytest.raises(failure):
        asyncio.run(run.step())
    with pytest.raises(ValueError, match="stopped"):
        asyncio.run(run.step())
    execute.assert_awaited_once()


def test_contact_boundaries_and_resume() -> None:
    key = "d" * 64
    op = uuid4()
    proposal = Proposal(op, uuid4(), 1, 1, key, Mock())
    send = Action("reserved", key, proposal)
    bound = replace(send, kind="bound")
    initial = Snapshot((), (), {})
    assert attempt(initial, send, NOW) == 0
    with pytest.raises(ValueError):
        attempt(initial, bound, NOW)
    prior = Contact(
        operation=op,
        ordinal=0,
        contact=uuid4(),
        worker=uuid4(),
        generation=1,
        head=key,
        issued=NOW,
        checked=NOW,
        received=NOW,
        status="queued",
        fingerprint=key,
    )
    one = replace(initial, events=(prior,))
    assert attempt(one, bound, NOW + timedelta(seconds=1)) is None
    assert attempt(one, bound, NOW + timedelta(seconds=2)) == 1
    with pytest.raises(ValueError):
        attempt(one, bound, NOW + timedelta(seconds=240))
    for bad in (
        send,
        replace(send, kind="unknown"),
        replace(bound, head="c" * 64),
        replace(bound, proposal=replace(proposal, slot=24)),
        replace(bound, proposal=replace(proposal, operation=uuid4())),
    ):
        with pytest.raises(ValueError):
            attempt(one, bad, NOW + timedelta(seconds=3))
    for changed in ({"status": "completed"}, {"received": None}, {"ordinal": 2}):
        row = prior.model_copy(update=changed)
        with pytest.raises(ValueError):
            attempt(replace(one, events=(row,)), bound, NOW + timedelta(seconds=3))
    events = tuple(
        prior.model_copy(
            update=dict(
                ordinal=i,
                contact=uuid4(),
                issued=NOW + timedelta(seconds=2 * i),
                checked=NOW + timedelta(seconds=2 * i),
                received=NOW + timedelta(seconds=2 * i),
            )
        )
        for i in range(31)
    )
    assert (
        attempt(replace(one, events=events[:-1]), bound, NOW + timedelta(minutes=1))
        == 30
    )
    with pytest.raises(ValueError):
        attempt(replace(one, events=events), bound, NOW + timedelta(seconds=62))
