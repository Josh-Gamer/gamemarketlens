"""SC178 receiver with three empty stops, synthetic records and no provider."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
import test_standing_profile_choices as pairs
from pydantic import TypeAdapter, ValidationError
from test_standing_final_pair import _final, _grants
from test_standing_intake import debit
from test_standing_previous_cycle import _binding
from test_standing_profile_choices import Batch
from test_standing_schedule import Rig

from game_market_intel.api.bff_choice_wire import commitment
from game_market_intel.api.bff_standing_delivery import requires_client
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_enrolment import Prior
from tools.standing_inventory import Startup
from tools.standing_schedule import Cycle
from tools.standing_tasks import receiving_monitor


def _continuation(base: Cycle, at: datetime, rig: Rig) -> Cycle:
    fourth = _final(base, at, rig)
    prior = fourth.admission
    old = prior.binding
    stopped = fourth.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    c = reader.return_value.__enter__.return_value
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(fourth.watch, reader=reader), rig.owner)
    recovered = Prior.recover(monitor, prior.target, rig.journal, stopped)
    c.scalar.assert_called_once()
    assert recovered.verified == ()
    rig.at = start = rig.at + timedelta(seconds=1)
    window = old.window.model_copy(update={"starts": start})
    approval = digest("continuation approval")
    binding = replace(
        _binding(old, window),
        registration=uuid4(),
        cycle=5,
        intake=(approval, prior.plan.supplement),
        pair_previous=(old.registration, stopped),
        pair_third=old.pair_previous,
    )
    target = replace(
        prior.target,
        cycle=5,
        start=start,
        scope=window.permission,
        boot=binding.boot,
        created=Startup(start, start, digest("continuation startup")),
    )
    current = replace(
        prior, binding=binding, target=target, prior=recovered, third=prior.prior
    )
    return replace(
        fourth,
        admission=current,
        reviewed=current.pin(),
        watch=replace(fourth.watch, binding=binding),
        previous=stopped,
        opening=fourth.opening.model_copy(update={"cycle": 5, "approval": approval}),
    )


def _batch(home: Path, gap: int = 615) -> Batch:
    with patch.object(pairs, "_rebound", _continuation):
        return Batch(home, timedelta(seconds=gap), rebound=True)


def test_three_empty_scopes_and_original_receipts(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    admission, stopped, pin = cycle.admission, cycle.previous, cycle.reviewed
    assert stopped.cycle == 4 and stopped.stopped
    assert admission.check(stopped, r.journal, pin, r.at) == 68
    writer, reader = MagicMock(), MagicMock()
    for c in (writer, reader):
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.one.return_value = (r.at, True)
    opening = cycle.opening.model_dump(mode="json")
    writer.scalar.side_effect = [True, True, opening]
    admission.enrol(writer, stopped, r.journal, pin)
    assert writer.scalar.call_count == 3
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    reader.scalar.return_value = opening
    restored = replace(admission).confirm(reader, stopped, r.journal, pin)
    assert restored.history == admission.plan.amendment.previous.history
    assert restored.reserved == (22, 5_836_800)
    assert cycle.predecessor(admission.binding, restored) is r.prior.return_value
    r.prior.assert_called_once_with(admission.binding, restored)
    assert batch.active(1)
    assert not batch.active(2)
    contract = "gml-security-v178-standing-continuation"
    assert requires_client(contract, "name")
    assert requires_client(contract, "profile")
    assert not requires_client(contract, "identity")
    r.clean()


def test_reused_or_unverified_predecessor_rejected(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item = cycle.admission
    b = item.binding
    assert item.second and item.third and item.prior
    assert b.pair_second and b.pair_third and b.pair_previous
    adapter = TypeAdapter(Installation)
    data = adapter.dump_json(b, warnings="error")
    assert b"pair_third" in data
    for prior in (item.second, item.third, item.prior):
        old = prior.monitor.watch.binding
        assert b"pair_third" not in adapter.dump_json(old, warnings="error")
        assert str(old.registration).encode() not in data
        assert commitment(old) != commitment(b)
        for bad in (
            replace(b, registration=old.registration),
            replace(b, intake=old.intake),
            replace(old, pair_third=b.pair_third),
        ):
            with pytest.raises(Unsettled):
                bad.check()
    for bad in (
        replace(b, pair_third=None),
        replace(b, pair_previous=None),
        replace(b, pair_second=None),
        replace(b, pair_previous=b.pair_third, pair_third=b.pair_previous),
        replace(b, cycle=6),
    ):
        with pytest.raises(Unsettled):
            bad.check()
    cuts = (b.pair_second, b.pair_third, b.pair_previous)
    for n, (key, cut) in enumerate(cuts, 2):
        changed = (*cut.history, debit(n, 1, True))
        for damaged in (
            cut.model_copy(update={"stopped": False}),
            cut.model_copy(update={"withdrawn": True}),
            cut.model_copy(update={"history": changed}),
        ):
            pairs_new = list(cuts)
            pairs_new[n - 2] = (key, damaged)
            with pytest.raises(Unsettled):
                replace(
                    b,
                    pair_second=pairs_new[0],
                    pair_third=pairs_new[1],
                    pair_previous=pairs_new[2],
                ).check()
        with pytest.raises(ValidationError):
            Interval.model_validate_json(
                cycle.opening.model_copy(update={"history": changed}).model_dump_json()
            )
    for wrong in (
        replace(item, prior=item.third, third=item.prior),
        replace(item, third=None),
        replace(item, third=item.second),
        replace(item, second=None),
        replace(item, followon=None),
        replace(item, binding=replace(b, pair_third=(uuid4(), b.pair_third[1]))),
    ):
        with pytest.raises(Denied):
            wrong.check(cycle.previous, r.journal, wrong.pin(), r.at)
    assert r.journal.debits() == 0
    r.clean()


@pytest.mark.parametrize("gap", [600, 601])
def test_resume_final_task_requires_both_witnesses(tmp_path: Path, gap: int) -> None:
    batch = _batch(tmp_path, gap)
    grants, choices = _grants(batch)

    def allowed(number: int) -> bool:
        opened, intent = batch.restart(number)
        current = replace(batch.base, watch=opened.watch).bind_profiles(
            audit=lambda t: batch.owner.get(t.ordinal),
            client=lambda a, b: choices.get(b.ordinal),
            eligibility=grants.get,
        )
        return current.authorized(intent, batch.rig.head)

    assert all(allowed(n) for n in (1, 2, 3))
    assert allowed(4) is (gap > 600)
    if gap > 600:
        for index in (2, 4):
            original = choices[index]
            choices[index] = replace(original, qualification=None)
            assert not allowed(4)
            choices[index] = original
        assert allowed(4)
    batch.rig.clean()
