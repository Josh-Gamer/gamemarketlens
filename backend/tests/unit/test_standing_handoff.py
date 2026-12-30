"""Only synthetic identity pairs; no deployment, service login or supplier."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from threading import Event
from uuid import UUID, uuid4

import pytest
from test_standing_choice import _proofs
from test_standing_profile_choices import Batch

from game_market_intel.api.bff_standing_handoff import ChoiceRelay
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.standing_choice import WitnessedChoice
from tools.standing_handoff import ChoiceHold
from tools.standing_inventory import Phase
from tools.standing_tasks import Task

_GAP = timedelta(seconds=615)


class Round:
    def __init__(self, home: Path, *, rebound: bool = False) -> None:
        self.batch = b = Batch(home, _GAP, rebound=rebound)
        self.proofs = _proofs(b)
        self.first = self.holder = uuid4()
        self.calls: list[int] = []
        self.block = False
        self.lost = False
        self.requested = Event()
        self.release = Event()
        self.live = True
        b.client.clear()
        b.restart(2)
        binding = b.base.admission.binding
        self.stopped: Future[None] = Future()
        self.hold = ChoiceHold(
            binding,
            stopped=self.stopped,
            holder=self.first,
            now=lambda: b.rig.at,
            until=binding.window.ends,
            live=lambda who: self.live and who == self.holder,
            receive=self.read,
        )

    def read(self, challenge: str, parent: UUID) -> WitnessedChoice:
        (n,) = [i for i, event in self.proofs.items() if event.parent == parent]
        assert self.proofs[n].challenge == challenge and n not in self.calls
        self.calls.append(n)
        self.requested.set()
        if self.block:
            assert self.release.wait(10)
        if self.lost:
            raise TimeoutError
        return self.proofs.pop(n)

    def active(self, n: int, phase: Phase = "before") -> bool:
        b = self.batch
        original, intent = b.restart(n, phase)
        cycle = replace(b.base, watch=original.watch).bind_profiles(
            audit=lambda task: b.owner.get(task.ordinal),
            client=self.hold.client(self.holder),
            eligibility=b.grants.get,
        )
        job = intent.key(cycle.watch.binding)
        return cycle.active(cycle.admission.target, intent.lane, job, phase)

    def pair(self) -> tuple[Task, Task]:
        a, b = self.batch.tasks[:2]
        raw = b.model_copy(
            update={"received": None, "receipt": None, "observation": None}
        )
        return a, raw

    def close(self) -> None:
        self.hold.close()
        assert self.hold.closed
        self.batch.rig.clean()


@pytest.mark.parametrize("rebound", [False, True])
def test_transfer_preserves_both_origins_across_lease(
    tmp_path: Path, rebound: bool
) -> None:
    r = Round(tmp_path, rebound=rebound)
    try:
        assert r.active(2) and r.active(2) and r.active(2, "after")
        assert r.active(3) and r.active(3, "after")
        assert r.calls == [2]
        r.holder = uuid4()
        r.hold.transfer(r.first, r.holder, retired=lambda who: who == r.first)
        assert r.hold.client(r.first)(*r.pair()) is None
        with pytest.raises(Unsettled):
            r.hold.transfer(r.first, uuid4(), retired=lambda _: True)
        assert r.active(4) and r.active(4, "after") and r.active(4, "after")
        assert not r.proofs and r.calls == [2, 4]
        assert r.batch.rig.head.reserved == (44, 11673600)
        r.hold.close()
        assert not r.active(4, "after")
        assert r.calls == [2, 4]
    finally:
        r.close()


def test_profile_relay_rejects_an_unbound_third_cycle(tmp_path: Path) -> None:
    r = Round(tmp_path, rebound=True)
    b = r.batch.base.admission.binding
    try:
        with pytest.raises(Unconfirmed):
            ChoiceRelay(
                replace(b, pair_previous=None),
                stopped=r.stopped,
                now=lambda: r.batch.rig.at,
                current=lambda: True,
            )
        relay = ChoiceRelay(
            b, stopped=r.stopped, now=lambda: r.batch.rig.at, current=lambda: True
        )
        try:
            relay.admit_name(b.window, uuid4(), 1)
            assert not relay.closed
        finally:
            relay.close()
    finally:
        r.close()
    assert not r.calls


@pytest.mark.parametrize("fault", ["retirement", "revoke", "lost", "expired"])
def test_never_fetch_again_on_loss_or_invalid_authority(
    tmp_path: Path, fault: str
) -> None:
    r = Round(tmp_path)
    try:
        read = r.hold.client(r.first)
        if fault == "lost":
            r.lost = True
            with pytest.raises(TimeoutError):
                read(*r.pair())
        else:
            assert read(*r.pair()) is not None
            if fault == "retirement":
                r.holder = uuid4()
                with pytest.raises(Unsettled):
                    r.hold.transfer(r.first, r.holder, retired=lambda _: False)
            elif fault == "revoke":
                r.live = False
            else:
                r.batch.rig.at = r.batch.base.admission.binding.window.ends
        assert read(*r.pair()) is None and r.hold.closed
        assert r.calls == [2]
    finally:
        r.close()


def test_overlapping_read_and_close_during_transfer(tmp_path: Path) -> None:
    r = Round(tmp_path)
    read = r.hold.client(r.first)
    r.block = True
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            first = worker.submit(read, *r.pair())
            try:
                assert r.requested.wait(10)
                assert read(*r.pair()) is None and r.calls == [2]
                r.hold.close()
                assert r.hold.closed
            finally:
                r.release.set()
            assert first.result(timeout=10) is None
        assert r.hold.closed and r.calls == [2]
    finally:
        r.close()


@pytest.mark.parametrize("fault", ["profile-parent", "search-parent", "regress"])
def test_do_not_move_one_choice_to_another_task(tmp_path: Path, fault: str) -> None:
    r = Round(tmp_path)
    try:
        assert r.active(2)
        name, profile = r.pair()
        if fault == "regress":
            assert r.active(2, "after")
        elif fault == "profile-parent":
            profile = profile.model_copy(update={"parent": uuid4()})
        else:
            name = name.model_copy(update={"parent": uuid4()})
        assert r.hold.client(r.first)(name, profile) is None
        assert r.calls == [2] and r.hold.closed
    finally:
        r.close()
