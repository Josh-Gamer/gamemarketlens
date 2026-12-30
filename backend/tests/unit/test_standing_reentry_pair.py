"""SC181 and SC182 preserve stopped intervals and the original observations.

The database and trusted host separately check the two expired tasks.
"""

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
import test_standing_profile_choices as pairs
from pydantic import TypeAdapter
from test_standing_final_pair import _grants
from test_standing_intake import debit
from test_standing_previous_cycle import _binding
from test_standing_profile_choices import Batch
from test_standing_resume_pair import _resume
from test_standing_schedule import Rig

from game_market_intel.api.bff_choice_wire import commitment
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_enrolment import Prior
from tools.standing_inventory import Startup
from tools.standing_schedule import Cycle
from tools.standing_tasks import receiving_monitor


def _reentry(base: Cycle, at: datetime, rig: Rig) -> Cycle:
    seventh = _resume(base, at, rig)
    prior = seventh.admission
    old = prior.binding
    stopped = seventh.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    c = reader.return_value.__enter__.return_value
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(seventh.watch, reader=reader), rig.owner)
    recovered = Prior.recover(monitor, prior.target, rig.journal, stopped)
    c.scalar.assert_called_once()
    assert recovered.verified == ()
    rig.at = start = rig.at + timedelta(seconds=1)
    window = old.window.model_copy(update={"starts": start})
    approval = digest("reentry approval")
    binding = replace(
        _binding(old, window),
        registration=uuid4(),
        cycle=8,
        intake=(approval, prior.plan.supplement),
        pair_previous=(old.registration, stopped),
        pair_sixth=old.pair_previous,
    )
    target = replace(
        prior.target,
        cycle=8,
        start=start,
        scope=window.permission,
        boot=binding.boot,
        created=Startup(start, start, digest("reentry startup")),
    )
    current = replace(
        prior, binding=binding, target=target, prior=recovered, sixth=prior.prior
    )
    return replace(
        seventh,
        admission=current,
        reviewed=current.pin(),
        watch=replace(seventh.watch, binding=binding),
        previous=stopped,
        opening=seventh.opening.model_copy(update={"cycle": 8, "approval": approval}),
    )


def _returning(base: Cycle, at: datetime, rig: Rig) -> Cycle:
    eighth = _reentry(base, at, rig)
    prior = eighth.admission
    old = prior.binding
    stopped = eighth.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    c = reader.return_value.__enter__.return_value
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(eighth.watch, reader=reader), rig.owner)
    recovered = Prior.recover(monitor, prior.target, rig.journal, stopped)
    c.scalar.assert_called_once()
    assert recovered.verified == ()
    rig.at = start = rig.at + timedelta(seconds=1)
    window = old.window.model_copy(update={"starts": start})
    approval = digest("return approval")
    binding = replace(
        _binding(old, window),
        registration=uuid4(),
        cycle=9,
        intake=(approval, prior.plan.supplement),
        pair_previous=(old.registration, stopped),
        pair_seventh=old.pair_previous,
    )
    target = replace(
        prior.target,
        cycle=9,
        start=start,
        scope=window.permission,
        boot=binding.boot,
        created=Startup(start, start, digest("return startup")),
    )
    current = replace(
        prior, binding=binding, target=target, prior=recovered, seventh=prior.prior
    )
    return replace(
        eighth,
        admission=current,
        reviewed=current.pin(),
        watch=replace(eighth.watch, binding=binding),
        previous=stopped,
        opening=eighth.opening.model_copy(update={"cycle": 9, "approval": approval}),
    )


def _batch(home: Path, gap: int = 615, *, ninth: bool = False) -> Batch:
    with patch.object(pairs, "_rebound", _returning if ninth else _reentry):
        return Batch(home, timedelta(seconds=gap), rebound=True)


@pytest.mark.parametrize("number", [8, 9])
def test_enrolment_and_independent_readback(tmp_path: Path, number: int) -> None:
    batch = _batch(tmp_path, ninth=number == 9)
    cycle, r = batch.base, batch.rig
    item, stopped, pin = cycle.admission, cycle.previous, cycle.reviewed
    assert stopped.cycle == number - 1 and stopped.stopped and not stopped.withdrawn
    assert item.check(stopped, r.journal, pin, r.at) == 68
    writer, reader = MagicMock(), MagicMock()
    for c in (writer, reader):
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.one.return_value = (r.at, True)
    opening = cycle.opening.model_dump(mode="json")
    writer.scalar.side_effect = [True, True, opening]
    item.enrol(writer, stopped, r.journal, pin)
    assert writer.scalar.call_count == 3
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    reader.scalar.return_value = opening
    restored = replace(item).confirm(reader, stopped, r.journal, pin)
    assert restored.cycle == number
    assert restored.history == item.plan.amendment.previous.history == stopped.history
    assert restored.reserved == (22, 5_836_800)
    assert item.activity(stopped, restored, restored, pin, r.at) == ()
    assert cycle.predecessor(item.binding, restored) is r.prior.return_value
    r.prior.assert_called_once_with(item.binding, restored)
    assert batch.active(1)
    assert not batch.active(2)
    r.clean()


def test_sixth_and_seventh_are_bound_separately(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert item.prior and item.sixth and b.pair_previous and b.pair_sixth
    previous = item.prior.monitor.watch.binding
    assert item.fifth and b.pair_fifth
    assert b.pair_fifth == previous.pair_fifth
    assert b.pair_sixth == previous.pair_previous
    assert b.pair_previous == (previous.registration, stopped)
    adapter = TypeAdapter(Installation)
    assert b"pair_sixth" not in adapter.dump_json(previous, warnings="error")
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_sixth" in frame and str(previous.registration).encode() not in frame
    assert commitment(b) != commitment(previous)
    for invalid in (
        replace(previous, pair_sixth=b.pair_sixth),
        replace(b, cycle=9),
        replace(b, pair_sixth=None),
        replace(b, pair_fifth=None),
        replace(b, pair_sixth=b.pair_fifth, pair_fifth=b.pair_sixth),
        replace(b, pair_previous=None),
        replace(b, pair_sixth=b.pair_previous, pair_previous=b.pair_sixth),
        replace(b, intake=previous.intake),
        replace(b, registration=previous.registration),
        replace(b, registration=b.pair_sixth[0]),
    ):
        with pytest.raises(Unsettled):
            invalid.check()
    for invalid_cut in (
        stopped.model_copy(update={"stopped": False}),
        stopped.model_copy(update={"withdrawn": True}),
        stopped.model_copy(
            update={"history": (*stopped.history, debit(7, 1, True, "name"))}
        ),
    ):
        with pytest.raises(Unsettled):
            replace(b, pair_previous=(previous.registration, invalid_cut)).check()
    for bad in (
        replace(item, prior=item.sixth, sixth=item.prior),
        replace(item, sixth=None),
        replace(item, fifth=item.sixth, sixth=item.fifth),
        replace(item, binding=replace(b, pair_sixth=(uuid4(), b.pair_sixth[1]))),
        replace(item, binding=replace(b, pair_previous=(uuid4(), stopped))),
        replace(item, binding=replace(b, pair_fifth=(uuid4(), b.pair_fifth[1]))),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    r.clean()


def test_ninth_requires_separate_stopped_seventh_and_eighth(tmp_path: Path) -> None:
    batch = _batch(tmp_path, ninth=True)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert item.prior and item.seventh and b.pair_previous and b.pair_seventh
    previous = item.prior.monitor.watch.binding
    assert b.pair_previous == (previous.registration, stopped)
    assert b.pair_seventh == previous.pair_previous
    assert b.pair_sixth == previous.pair_sixth
    adapter = TypeAdapter(Installation)
    assert b"pair_seventh" not in adapter.dump_json(previous, warnings="error")
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_seventh" in frame and str(b.pair_seventh[0]).encode() not in frame
    assert commitment(b) != commitment(previous)
    extra = stopped.model_copy(
        update={"history": (*stopped.history, debit(8, 1, True, "name"))}
    )
    for invalid in (
        replace(previous, pair_seventh=b.pair_seventh),
        replace(b, cycle=10),
        replace(b, pair_seventh=None),
        replace(b, pair_sixth=b.pair_seventh, pair_seventh=b.pair_sixth),
        replace(b, pair_previous=None),
        replace(b, pair_previous=(previous.registration, extra)),
        replace(b, pair_previous=b.pair_seventh, pair_seventh=b.pair_previous),
        replace(b, registration=previous.registration),
        replace(b, registration=b.pair_seventh[0]),
        replace(b, intake=previous.intake),
    ):
        with pytest.raises(Unsettled):
            invalid.check()
    for bad in (
        replace(item, seventh=None),
        replace(item, seventh=item.prior, prior=item.seventh),
        replace(item, binding=replace(b, pair_seventh=(uuid4(), b.pair_seventh[1]))),
        replace(item, binding=replace(b, pair_previous=(uuid4(), stopped))),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    r.clean()


@pytest.mark.parametrize("ninth", [False, True])
@pytest.mark.parametrize("gap", [600, 601])
def test_takeover_rechecks_both_choices(tmp_path: Path, gap: int, ninth: bool) -> None:
    batch = _batch(tmp_path, gap, ninth=ninth)
    grants, choices = _grants(batch)

    def allowed(n: int) -> bool:
        opened, intent = batch.restart(n)
        current = replace(batch.base, watch=opened.watch).bind_profiles(
            audit=lambda t: batch.owner.get(t.ordinal),
            client=lambda a, b: choices.get(b.ordinal),
            eligibility=grants.get,
        )
        return current.authorized(intent, batch.rig.head)

    assert all(allowed(n) for n in (1, 2, 3))
    assert allowed(4) is (gap > 600)
    if gap > 600:
        for n in (2, 4):
            original = choices[n]
            choices[n] = replace(original, qualification=None)
            assert not allowed(4)
            choices[n] = original
        assert allowed(4)
    batch.rig.clean()
