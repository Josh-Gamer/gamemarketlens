"""SC179 admission and takeover with four empty stops, using synthetic data."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
import test_standing_profile_choices as pairs
from pydantic import TypeAdapter, ValidationError
from test_standing_continuation_pair import _continuation
from test_standing_final_pair import _grants
from test_standing_intake import debit
from test_standing_previous_cycle import _binding
from test_standing_profile_choices import Batch
from test_standing_schedule import Rig

from game_market_intel.api.bff_choice_wire import commitment
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_enrolment import Prior
from tools.standing_inventory import Startup
from tools.standing_schedule import Cycle
from tools.standing_tasks import receiving_monitor


def _successor(base: Cycle, at: datetime, rig: Rig) -> Cycle:
    fifth = _continuation(base, at, rig)
    prior = fifth.admission
    old = prior.binding
    stopped = fifth.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    c = reader.return_value.__enter__.return_value
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(fifth.watch, reader=reader), rig.owner)
    recovered = Prior.recover(monitor, prior.target, rig.journal, stopped)
    c.scalar.assert_called_once()
    assert recovered.verified == ()
    rig.at = start = rig.at + timedelta(seconds=1)
    window = old.window.model_copy(update={"starts": start})
    approval = digest("successor approval")
    binding = replace(
        _binding(old, window),
        registration=uuid4(),
        cycle=6,
        intake=(approval, prior.plan.supplement),
        pair_previous=(old.registration, stopped),
        pair_fourth=old.pair_previous,
    )
    target = replace(
        prior.target,
        cycle=6,
        start=start,
        scope=window.permission,
        boot=binding.boot,
        created=Startup(start, start, digest("successor startup")),
    )
    current = replace(
        prior, binding=binding, target=target, prior=recovered, fourth=prior.prior
    )
    return replace(
        fifth,
        admission=current,
        reviewed=current.pin(),
        watch=replace(fifth.watch, binding=binding),
        previous=stopped,
        opening=fifth.opening.model_copy(update={"cycle": 6, "approval": approval}),
    )


def _batch(home: Path, gap: int = 615) -> Batch:
    with patch.object(pairs, "_rebound", _successor):
        return Batch(home, timedelta(seconds=gap), rebound=True)


def test_successor_keeps_first_history_and_fifth_closure(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item, stopped, pin = cycle.admission, cycle.previous, cycle.reviewed
    assert stopped.cycle == 5 and stopped.stopped and not stopped.withdrawn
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
    assert restored.cycle == 6
    assert restored.history == item.plan.amendment.previous.history == stopped.history
    assert restored.reserved == (22, 5_836_800)
    assert cycle.predecessor(item.binding, restored) is r.prior.return_value
    r.prior.assert_called_once_with(item.binding, restored)
    assert batch.active(1)
    assert not batch.active(2)  # An unqualified tuple cannot authorize a profile.
    with pytest.raises(Unsettled):
        replace(item.binding, cycle=7).check()
    # Interval validates the wire range. The bound sixth cycle still cannot advance.
    for number in (9, 10, 11, 12, 13, 14, 2_147_483_647):
        later = restored.model_copy(update={"cycle": number})
        assert Interval.model_validate_json(later.model_dump_json()) == later
        with pytest.raises(Unsettled):
            replace(item.binding, cycle=number).check()
    with pytest.raises(ValidationError):
        Interval.model_validate_json(
            restored.model_copy(update={"cycle": 2_147_483_648}).model_dump_json()
        )
    r.clean()


def test_all_stops_must_match_the_original_independent_chain(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item = cycle.admission
    b = item.binding
    assert item.second and item.third and item.fourth and item.prior
    assert b.pair_second and b.pair_third and b.pair_fourth and b.pair_previous
    adapter = TypeAdapter(Installation)
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_fourth" in frame
    cuts = (b.pair_second, b.pair_third, b.pair_fourth, b.pair_previous)
    priors = (item.second, item.third, item.fourth, item.prior)
    for n, (prior, (key, cut)) in enumerate(zip(priors, cuts, strict=True), 2):
        old = prior.monitor.watch.binding
        assert old.registration == key and n == old.cycle == cut.cycle
        assert b"pair_fourth" not in adapter.dump_json(old, warnings="error")
        assert str(key).encode() not in frame and commitment(old) != commitment(b)
        for bad in (
            replace(b, registration=key),
            replace(b, intake=old.intake),
            replace(old, pair_fourth=b.pair_fourth),
        ):
            with pytest.raises(Unsettled):
                bad.check()
        changed = (*cut.history, debit(n, 1, True, "name"))
        for invalid in (
            cut.model_copy(update={"stopped": False}),
            cut.model_copy(update={"withdrawn": True}),
            cut.model_copy(update={"history": changed}),
            cut.model_copy(update={"supplement": digest("another amendment")}),
        ):
            altered = list(cuts)
            altered[n - 2] = (key, invalid)
            with pytest.raises(Unsettled):
                replace(
                    b,
                    pair_second=altered[0],
                    pair_third=altered[1],
                    pair_fourth=altered[2],
                    pair_previous=altered[3],
                ).check()
    for wrong in (
        replace(b, pair_fourth=None),
        replace(b, pair_previous=None),
        replace(b, pair_previous=b.pair_fourth, pair_fourth=b.pair_previous),
        replace(b, pair_fourth=(b.pair_third[0], b.pair_fourth[1])),
    ):
        with pytest.raises(Unsettled):
            wrong.check()

    # A valid-looking independent fourth cut cannot replace the one in round five.
    swapped = replace(b, pair_fourth=(uuid4(), b.pair_fourth[1]))
    assert commitment(swapped) != commitment(b)
    for bad_item in (
        replace(item, prior=item.fourth, fourth=item.prior),
        replace(item, third=item.fourth, fourth=item.third),
        replace(item, fourth=None),
        replace(item, second=None),
        replace(item, followon=None),
        replace(item, binding=swapped),
        replace(item, binding=replace(b, pair_previous=(uuid4(), cycle.previous))),
    ):
        with pytest.raises(Denied):
            bad_item.check(cycle.previous, r.journal, bad_item.pin(), r.at)
    r.clean()


@pytest.mark.parametrize("gap", [600, 601])
def test_successor_takeover_rechecks_both_choices(tmp_path: Path, gap: int) -> None:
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
