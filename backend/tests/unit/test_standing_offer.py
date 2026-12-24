"""Use the independent task queue and the real release and ledger validators."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_archive_grant import ArchivedGrant
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.standing_checkpoint import save
from tools.standing_control import verify_cut
from tools.standing_inventory import Evidence, Unobserved
from tools.standing_offer import Composer, Survey
from tools.standing_queue import receive
from tools.standing_session import EventTask

if TYPE_CHECKING:
    from test_standing_audit import Snapshot
    from test_standing_control import Rig
    from test_standing_intake import debit
    from test_standing_queue import setup
else:
    from tests.unit.test_standing_audit import Snapshot
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_intake import debit
    from tests.unit.test_standing_queue import setup


def survey(r: Rig, event: EventTask, cut: Evidence) -> Survey:
    packet = r.shared.loop.h.template
    m = packet.manifest
    slot = m.assignment.consumer
    member = slot.model_copy(
        update={
            "features": (
                "lookup",
                "identity",
                "profile",
                "image",
                "ordinary",
                "discovery",
                "reference",
                "study",
            )
        }
    )
    release = m.clearance
    fleet = release.population.model_copy(
        update={"members": (member,), "inventory": cut.proof}
    )
    observation = release.observation
    row = observation.acknowledgements[1].model_copy(
        update={
            "population": fleet.key,
            "consumer": member.key,
            "observed": cut.through,
        }
    )
    current = observation.model_copy(
        update={"population": fleet.key, "acknowledgements": (row,)}
    )
    capacity = release.interval.model_copy(update={"deployment_set": fleet.key})
    case = release.case.model_copy(
        update={"inventory": capacity.key, "drain": current.key}
    )
    assert release.joint and isinstance(release.original, ArchivedGrant)
    assert m.order.subject is not None
    return Survey(
        event.intent.key(event.monitor.watch.binding),
        release.original,
        release.joint,
        packet.review.exposures[0],
        packet.review.history,
        fleet,
        current,
        capacity,
        case,
        case.key,
        m.order.subject,
        release.decision.identity_proof,
        m.order.executor,
        m.order.custodian,
        release.decision.custody,
        release.decision.monitoring,
        release.decision.until,
    )


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "login",
        "stale",
        "case",
        "early",
        "drain",
        "expires",
        "no-turn",
        "slow-commit",
        "task-10",
        "task-11",
        "task-23",
        "task-24",
        "before-missing",
        "before-empty",
        "before-older",
        "before-withdrawn",
        "before-bad-request",
        "before-bad-proof",
        "before-charges",
        "before-late",
        "before-calls",
        "prior",
        "changed-proof",
        "at-write",
        "withdrawn",
    ],
)
def test_independent_composition_across_a_closed_scope(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    data, _, _ = setup(r)
    h = r.shared.loop
    closed = h.work.item.window.starts - timedelta(minutes=1)
    previous = tuple(
        debit(1, n, None, "name" if n % 2 else "profile").model_copy(
            update={"expires": closed}
        )
        for n in range(1, 5)
    )
    h.view = h.view.model_copy(update={"history": previous})
    r.intent = replace(r.intent, ledger=h.view.commitment)
    sealed = replace(
        Snapshot(True).run(),
        ordinal=4,
        observation=previous[-1].observation,
        closed=closed,
        stopped=True,
    )
    prior = Mock(return_value=sealed)
    hook = None if fault == "before-missing" else prior
    r.monitor = replace(r.monitor, watch=replace(r.monitor.watch, prior_audit=hook))
    control = r.open()
    event = receive(control, None)
    assert isinstance(event, EventTask)
    assert event.intent == r.intent
    if fault.startswith("before-"):
        prior.return_value = {
            "before-missing": None,
            "before-empty": None,
            "before-older": replace(sealed, observation=previous[1].observation),
            "before-withdrawn": replace(sealed, withdrawn=True),
            "before-bad-request": replace(sealed, request=h.install.owner),
            "before-bad-proof": replace(sealed, proof="0" * 64),
            "before-charges": replace(sealed, charged_http=sealed.charged_http - 1),
            "before-late": replace(sealed, closed=closed + timedelta(seconds=1)),
            "before-calls": replace(sealed, calls=3),
        }[fault]
        compose = Mock(side_effect=AssertionError)
        with pytest.raises(Unobserved):
            control.prepare(event.intent, compose)
        compose.assert_not_called()
        assert not r.reads and not control.reader.journal().debits()
        assert not h.issued and not h.h.claims
        return

    def observe(task: EventTask, cut: Evidence) -> Survey:
        facts = survey(r, task, cut)
        binding = task.monitor.watch.binding
        before = binding.window.starts - timedelta(seconds=1)
        outside = facts.observation.model_copy(update={"starts": before})
        with pytest.raises(Unobserved):
            verify_cut(binding, cut, facts.population, outside)
        if fault == "login":
            data["login"] = digest("other session")
        if fault == "stale":
            return replace(facts, parent=digest("other intent"))
        if fault == "case":
            return replace(facts, reviewed=digest("other clearance"))
        if fault == "early":
            observation = facts.observation
            assert observation.starts < cut.through
            ack = observation.acknowledgements[0].model_copy(
                update={"observed": observation.starts}
            )
            updated = observation.model_copy(update={"acknowledgements": (ack,)})
            altered = facts.case.model_copy(update={"drain": updated.key})
            return replace(
                facts, observation=updated, case=altered, reviewed=altered.key
            )
        if fault == "drain":
            return replace(
                facts, interval=facts.interval.model_copy(update={"in_flight": 1})
            )
        if fault in ("expires", "no-turn", "slow-commit"):
            limit = {"expires": 10, "no-turn": 24, "slow-commit": 25}[fault]
            return replace(facts, until=r.clock + timedelta(seconds=limit))
        if fault == "prior":
            prior.return_value = replace(sealed, observation=digest("other draw"))
        if fault == "changed-proof":
            prior.return_value = replace(sealed, proof=digest("different receipt"))
        if fault == "withdrawn":
            h.active = False
        return facts

    builder = Composer(observe)
    if fault.startswith("task-"):
        seconds = int(fault.removeprefix("task-"))
        data["deadline"] = (r.clock + timedelta(seconds=seconds)).isoformat()
        with pytest.raises(Unobserved):
            control.prepare(event.intent, lambda cut: builder(event, cut))
        assert not r.reads and not h.issued
        return
    if fault == "slow-commit":
        data["deadline"] = (r.clock + timedelta(seconds=25)).isoformat()
        ready = control.prepare(event.intent, lambda cut: builder(event, cut))
        binding = event.monitor.watch.binding
        assert ready.trigger.validate(binding, h.view, ready.item, r.clock)
        with pytest.raises(Unsettled):
            ready.trigger.validate(
                binding, h.view, ready.item, r.clock + timedelta(seconds=1)
            )
        assert not h.issued
        return
    if fault not in ("ok", "at-write"):
        with pytest.raises(Unobserved):
            control.prepare(event.intent, lambda cut: builder(event, cut))
        assert not h.issued and not list(tmp_path.glob("*.work"))
        return
    work = control.prepare(event.intent, lambda cut: builder(event, cut))
    assert r.reads == 2 and control.reader.journal().debits() == 1
    if fault == "at-write":
        prior.reset_mock()
        prior.return_value = replace(sealed, withdrawn=True)
        with pytest.raises(Unsettled):
            event.monitor.watch.advance(work)
        prior.assert_called_once()
        assert not h.issued and not list(tmp_path.glob("*.offer"))
        return
    assert work.parent == event.intent.parent and work.item.ordinal == 1
    assert work.item.previous == sealed.request and work.item.result == sealed.proof
    assert work.item.evidence.review.capacity
    assert work.item.evidence.review.capacity.unknown == 2
    assert work.item.evidence.review.capacity.active is None
    assert work.item.evidence.manifest.order.deadline <= r.clock + timedelta(minutes=10)
    assert save(event, work) == work
    recovered = receive(control, None)
    assert isinstance(recovered, EventTask) and recovered.work == work
    assert not h.issued and r.reads == 2
