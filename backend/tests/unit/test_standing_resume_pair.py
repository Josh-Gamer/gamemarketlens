"""SC180 receiver admission from the original, unchanged observations.

The database and trusted host separately check the expired, unobserved task.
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
from test_standing_schedule import Rig
from test_standing_successor_pair import _successor

from game_market_intel.api.bff_choice_wire import commitment
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_enrolment import Prior
from tools.standing_inventory import Startup
from tools.standing_schedule import Cycle
from tools.standing_tasks import receiving_monitor


def _resume(base: Cycle, at: datetime, rig: Rig) -> Cycle:
    sixth = _successor(base, at, rig)
    prior = sixth.admission
    old = prior.binding
    stopped = sixth.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    c = reader.return_value.__enter__.return_value
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(sixth.watch, reader=reader), rig.owner)
    recovered = Prior.recover(monitor, prior.target, rig.journal, stopped)
    c.scalar.assert_called_once()
    assert recovered.verified == ()
    rig.at = start = rig.at + timedelta(seconds=1)
    window = old.window.model_copy(update={"starts": start})
    approval = digest("resume approval")
    binding = replace(
        _binding(old, window),
        registration=uuid4(),
        cycle=7,
        intake=(approval, prior.plan.supplement),
        pair_previous=(old.registration, stopped),
        pair_fifth=old.pair_previous,
    )
    target = replace(
        prior.target,
        cycle=7,
        start=start,
        scope=window.permission,
        boot=binding.boot,
        created=Startup(start, start, digest("resume startup")),
    )
    current = replace(
        prior, binding=binding, target=target, prior=recovered, fifth=prior.prior
    )
    return replace(
        sixth,
        admission=current,
        reviewed=current.pin(),
        watch=replace(sixth.watch, binding=binding),
        previous=stopped,
        opening=sixth.opening.model_copy(update={"cycle": 7, "approval": approval}),
    )


def _batch(home: Path, gap: int = 615) -> Batch:
    with patch.object(pairs, "_rebound", _resume):
        return Batch(home, timedelta(seconds=gap), rebound=True)


def test_seventh_enrolment_and_independent_readback(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item, stopped, pin = cycle.admission, cycle.previous, cycle.reviewed
    assert stopped.cycle == 6 and stopped.stopped and not stopped.withdrawn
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
    assert restored.cycle == 7
    assert restored.history == item.plan.amendment.previous.history == stopped.history
    assert restored.reserved == (22, 5_836_800)
    assert item.activity(stopped, restored, restored, pin, r.at) == ()
    assert cycle.predecessor(item.binding, restored) is r.prior.return_value
    r.prior.assert_called_once_with(item.binding, restored)
    assert batch.active(1)
    assert not batch.active(2)
    r.clean()


def test_fifth_and_sixth_are_bound_separately(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert item.prior and item.fifth and b.pair_previous and b.pair_fifth
    previous = item.prior.monitor.watch.binding
    assert b.pair_fifth == previous.pair_previous
    assert b.pair_previous == (previous.registration, stopped)
    adapter = TypeAdapter(Installation)
    assert b"pair_fifth" not in adapter.dump_json(previous, warnings="error")
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_fifth" in frame and str(previous.registration).encode() not in frame
    assert commitment(b) != commitment(previous)
    for invalid in (
        replace(previous, pair_fifth=b.pair_fifth),
        replace(b, cycle=8),
        replace(b, pair_fifth=None),
        replace(b, pair_previous=None),
        replace(b, pair_fifth=b.pair_previous, pair_previous=b.pair_fifth),
        replace(b, intake=previous.intake),
        replace(b, registration=previous.registration),
    ):
        with pytest.raises(Unsettled):
            invalid.check()
    for invalid_cut in (
        stopped.model_copy(update={"stopped": False}),
        stopped.model_copy(update={"withdrawn": True}),
        stopped.model_copy(
            update={"history": (*stopped.history, debit(6, 1, True, "name"))}
        ),
    ):
        with pytest.raises(Unsettled):
            replace(b, pair_previous=(previous.registration, invalid_cut)).check()
    for bad in (
        replace(item, prior=item.fifth, fifth=item.prior),
        replace(item, fifth=None),
        replace(item, binding=replace(b, pair_fifth=(uuid4(), b.pair_fifth[1]))),
        replace(item, binding=replace(b, pair_previous=(uuid4(), stopped))),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    r.clean()


@pytest.mark.parametrize("gap", [600, 601])
def test_seventh_takeover_rechecks_both_choices(tmp_path: Path, gap: int) -> None:
    batch = _batch(tmp_path, gap)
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
