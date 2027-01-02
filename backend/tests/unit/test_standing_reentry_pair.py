"""SC181 onward preserve stopped intervals and observations.

The database and trusted host separately check the expired first tasks.
"""

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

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
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled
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


def _advance(previous: Cycle, rig: Rig) -> Cycle:
    prior = previous.admission
    old = prior.binding
    number = old.cycle + 1
    assert number in (9, 10, 11, 12, 13, 14)
    pair_tail, prior_tail = old.pair_tail, prior.prior_tail
    if number > 12:
        assert old.pair_previous and prior.prior
        pair_tail = (*pair_tail, old.pair_previous)
        prior_tail = (*prior_tail, prior.prior)
    stopped = previous.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    c = reader.return_value.__enter__.return_value
    c.in_transaction.return_value = True
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(previous.watch, reader=reader), rig.owner)
    recovered = Prior.recover(monitor, prior.target, rig.journal, stopped)
    c.scalar.assert_called_once()
    assert recovered.verified == ()
    rig.at = start = rig.at + timedelta(seconds=1)
    window = old.window.model_copy(update={"starts": start})
    approval = digest(["pair approval", number])
    binding = replace(
        _binding(old, window),
        registration=uuid4(),
        cycle=number,
        intake=(approval, prior.plan.supplement),
        pair_previous=(old.registration, stopped),
        pair_seventh=old.pair_previous if number == 9 else old.pair_seventh,
        pair_eighth=old.pair_previous if number == 10 else old.pair_eighth,
        pair_ninth=old.pair_previous if number == 11 else old.pair_ninth,
        pair_tenth=old.pair_previous if number == 12 else old.pair_tenth,
        pair_tail=pair_tail,
    )
    target = replace(
        prior.target,
        cycle=number,
        start=start,
        scope=window.permission,
        boot=binding.boot,
        created=Startup(start, start, digest(["pair startup", number])),
    )
    current = replace(
        prior,
        binding=binding,
        target=target,
        prior=recovered,
        seventh=prior.prior if number == 9 else prior.seventh,
        eighth=prior.prior if number == 10 else prior.eighth,
        ninth=prior.prior if number == 11 else prior.ninth,
        tenth=prior.prior if number == 12 else prior.tenth,
        prior_tail=prior_tail,
    )
    return replace(
        previous,
        admission=current,
        reviewed=current.pin(),
        watch=replace(previous.watch, binding=binding),
        previous=stopped,
        opening=previous.opening.model_copy(
            update={"cycle": number, "approval": approval}
        ),
    )


def _batch(home: Path, gap: int = 615, *, number: int = 8) -> Batch:
    def build(base: Cycle, at: datetime, rig: Rig) -> Cycle:
        current = _reentry(base, at, rig)
        for _ in range(8, number):
            current = _advance(current, rig)
        return current

    with patch.object(pairs, "_rebound", build):
        return Batch(home, timedelta(seconds=gap), rebound=True)


@pytest.mark.parametrize("number", [8, 9, 10, 11, 12, 13, 14])
def test_enrolment_and_independent_readback(tmp_path: Path, number: int) -> None:
    batch = _batch(tmp_path, number=number)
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
    batch = _batch(tmp_path, number=9)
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


def test_tenth_requires_separate_stopped_eighth_and_ninth(tmp_path: Path) -> None:
    batch = _batch(tmp_path, number=10)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert item.prior and item.eighth and b.pair_previous and b.pair_eighth
    ninth = item.prior.monitor.watch.binding
    assert b.pair_previous == (ninth.registration, stopped)
    assert b.pair_eighth == ninth.pair_previous
    assert b.pair_seventh == ninth.pair_seventh
    assert b.pair_sixth == ninth.pair_sixth
    adapter = TypeAdapter(Installation)
    assert b"pair_eighth" not in adapter.dump_json(ninth, warnings="error")
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_eighth" in frame and str(b.pair_eighth[0]).encode() not in frame
    assert commitment(b) != commitment(ninth)
    for invalid in (
        replace(ninth, pair_eighth=b.pair_eighth),
        replace(b, cycle=11),
        replace(b, pair_eighth=None),
        replace(b, pair_previous=None),
        replace(b, pair_previous=b.pair_eighth, pair_eighth=b.pair_previous),
        replace(b, registration=ninth.registration),
        replace(b, registration=b.pair_eighth[0]),
        replace(b, intake=ninth.intake),
    ):
        with pytest.raises(Unsettled):
            invalid.check()
    for cut in (
        stopped.model_copy(update={"stopped": False}),
        stopped.model_copy(update={"withdrawn": True}),
        stopped.model_copy(
            update={"history": (*stopped.history, debit(9, 1, True, "name"))}
        ),
    ):
        with pytest.raises(Unsettled):
            replace(b, pair_previous=(ninth.registration, cut)).check()
    for bad in (
        replace(item, eighth=None),
        replace(item, eighth=item.prior, prior=item.eighth),
        replace(item, binding=replace(b, pair_eighth=(uuid4(), b.pair_eighth[1]))),
        replace(item, binding=replace(b, pair_previous=(uuid4(), stopped))),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    assert r.journal.debits() == 0
    r.clean()


def test_eleventh_keeps_ninth_and_tenth_distinct(tmp_path: Path) -> None:
    batch = _batch(tmp_path, number=11)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert item.prior and item.ninth and item.eighth
    assert b.pair_previous and b.pair_ninth and b.pair_eighth
    tenth = item.prior.monitor.watch.binding
    ninth = item.ninth.monitor.watch.binding
    assert b.pair_previous == (tenth.registration, stopped)
    assert b.pair_ninth == tenth.pair_previous
    assert b.pair_eighth == tenth.pair_eighth == ninth.pair_previous
    first = item.plan.amendment
    seen = {first.registration, b.registration}
    frames = (
        b.pair_second,
        b.pair_third,
        b.pair_fourth,
        b.pair_fifth,
        b.pair_sixth,
        b.pair_seventh,
        b.pair_eighth,
        b.pair_ninth,
        b.pair_previous,
    )
    for n, pair in enumerate(frames, 2):
        assert pair is not None
        key, cut = pair
        assert key not in seen
        seen.add(key)
        assert cut.cycle == n and cut.stopped and not cut.withdrawn
        assert cut.history == first.previous.history and cut.reserved == (22, 5_836_800)
    adapter = TypeAdapter(Installation)
    assert b"pair_ninth" not in adapter.dump_json(tenth, warnings="error")
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_ninth" in frame and str(b.pair_ninth[0]).encode() not in frame
    assert commitment(b) != commitment(tenth)
    extra = stopped.model_copy(
        update={"history": (*stopped.history, debit(10, 1, True, "name"))}
    )
    for invalid in (
        replace(tenth, pair_ninth=b.pair_ninth),
        replace(b, cycle=12),
        replace(b, pair_ninth=None),
        replace(b, pair_previous=None),
        replace(b, pair_previous=(tenth.registration, extra)),
        replace(b, pair_previous=b.pair_ninth, pair_ninth=b.pair_previous),
        replace(b, pair_eighth=b.pair_ninth, pair_ninth=b.pair_eighth),
        replace(b, registration=tenth.registration),
        replace(b, registration=b.pair_ninth[0]),
        replace(b, intake=tenth.intake),
    ):
        with pytest.raises(Unsettled):
            invalid.check()
    for bad in (
        replace(item, ninth=None),
        replace(item, ninth=item.prior, prior=item.ninth),
        replace(item, ninth=item.eighth, eighth=item.ninth),
        replace(item, binding=replace(b, pair_ninth=(uuid4(), b.pair_ninth[1]))),
        replace(item, binding=replace(b, pair_previous=(uuid4(), stopped))),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    assert r.journal.debits() == 0
    r.clean()


def test_twelfth_rechecks_each_stopped_registration(tmp_path: Path) -> None:
    batch = _batch(tmp_path, number=12)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert item.prior and item.tenth and item.ninth
    assert b.pair_previous and b.pair_tenth and b.pair_ninth
    eleventh = item.prior.monitor.watch.binding
    tenth = item.tenth.monitor.watch.binding
    assert b.pair_previous == (eleventh.registration, stopped)
    assert b.pair_tenth == eleventh.pair_previous
    assert b.pair_ninth == eleventh.pair_ninth == tenth.pair_previous
    assert [p[1].cycle for p in b.earlier_pairs if p] == list(range(2, 11))
    assert item.prior.proofs(stopped, b) == ()
    adapter = TypeAdapter(Installation)
    assert b"pair_tenth" not in adapter.dump_json(eleventh, warnings="error")
    frame = adapter.dump_json(b, warnings="error")
    assert b"pair_tenth" in frame and str(tenth.registration).encode() not in frame
    assert commitment(b) != commitment(eleventh)
    for invalid in (
        replace(eleventh, pair_tenth=b.pair_tenth),
        replace(b, cycle=13),
        replace(b, pair_tenth=None),
        replace(b, pair_tenth=b.pair_previous, pair_previous=b.pair_tenth),
        replace(b, pair_ninth=b.pair_tenth, pair_tenth=b.pair_ninth),
        replace(b, registration=tenth.registration),
        replace(b, intake=eleventh.intake),
    ):
        with pytest.raises(Unsettled):
            invalid.check()

    # Valid shapes, different registrations. Independently check every slot.
    def rebind(pair: tuple[UUID, Interval] | None) -> tuple[UUID, Interval]:
        assert pair
        return uuid4(), pair[1]

    for rebound in (
        replace(b, pair_second=rebind(b.pair_second)),
        replace(b, pair_third=rebind(b.pair_third)),
        replace(b, pair_fourth=rebind(b.pair_fourth)),
        replace(b, pair_fifth=rebind(b.pair_fifth)),
        replace(b, pair_sixth=rebind(b.pair_sixth)),
        replace(b, pair_seventh=rebind(b.pair_seventh)),
        replace(b, pair_eighth=rebind(b.pair_eighth)),
        replace(b, pair_ninth=rebind(b.pair_ninth)),
        replace(b, pair_tenth=rebind(b.pair_tenth)),
        replace(b, pair_previous=rebind(b.pair_previous)),
    ):
        rebound.check()
        with pytest.raises(Denied):
            item.prior.proofs(stopped, rebound)
    for bad in (
        replace(item, tenth=None),
        replace(item, tenth=item.prior, prior=item.tenth),
        replace(item, ninth=item.tenth, tenth=item.ninth),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    assert r.journal.debits() == 0
    r.clean()


def test_empty_tail_preserves_the_twelfth_review_pin(tmp_path: Path) -> None:
    from tools.standing_inventory import Target

    batch = _batch(tmp_path, number=12)
    item = batch.base.admission
    assert item.followon and item.prior and not item.prior_tail
    assert not item.prior.verified
    plan, record = item.followon
    adapter = TypeAdapter(tuple[Installation, Target])

    def legacy(binding: Installation, target: Target) -> str:
        row = adapter.dump_python((binding, target), mode="json", warnings="error")
        assert "pair_tail" not in row[0]
        return digest(row)

    prior = item.prior
    expected = digest(
        (
            "standing-renewed-admission-v2",
            plan.evidence,
            record.recorded.isoformat(),
            legacy(item.binding, item.target),
            (legacy(prior.monitor.watch.binding, prior.target), []),
        )
    )
    for tag, cut in (
        ("standing-final-pair-v1", item.second),
        ("standing-continuation-pair-v1", item.third),
        ("standing-successor-pair-v1", item.fourth),
        ("standing-resume-pair-v1", item.fifth),
        ("standing-reentry-pair-v1", item.sixth),
        ("standing-return-pair-v1", item.seventh),
        ("standing-tenth-pair-v1", item.eighth),
        ("standing-eleventh-pair-v1", item.ninth),
        ("standing-twelfth-pair-v1", item.tenth),
    ):
        assert cut
        context = legacy(cut.monitor.watch.binding, cut.target)
        expected = digest((tag, expected, context))
    assert expected == item.pin() == batch.base.reviewed
    batch.rig.clean()


def test_one_pin_reuses_only_identical_stopped_images(tmp_path: Path) -> None:
    from game_market_intel.api.bff_standing_observer import reviewing_history

    batch = _batch(tmp_path, number=14)
    item = batch.base.admission
    binding = item.binding
    pair = binding.pair_second
    assert pair and item.prior
    key, second = pair
    images = len(binding.earlier_pairs) + 1
    with patch.object(
        Interval, "model_validate_json", wraps=Interval.model_validate_json
    ) as decode:
        assert item.pin() == batch.base.reviewed
        assert decode.call_count == images
        assert replace(item).pin() == batch.base.reviewed
        assert decode.call_count == 2 * images

    # An older registration is not a key for its contents. Recompute on
    # change, and discard the detached proofs even on a failed pass.
    changed = second.model_copy(update={"approval": digest("another approval")})
    wrong = second.model_copy(update={"deadline": second.ends + timedelta(seconds=1)})
    expected = commitment(binding)
    with pytest.raises(ValueError, match="Invalid interval"), reviewing_history():
        assert commitment(binding) == expected
        assert commitment(replace(binding, pair_second=(key, changed))) != expected
        assert commitment(replace(binding, pair_second=(uuid4(), second))) != expected
        replace(binding, pair_second=(key, wrong)).check()
    with patch.object(
        Interval, "model_validate_json", wraps=Interval.model_validate_json
    ) as fresh:
        binding.check()
        assert fresh.call_count == images
    batch.rig.clean()


def test_ordered_tail_requires_the_original_stopped_prefix(tmp_path: Path) -> None:
    batch = _batch(tmp_path, number=14)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert b.pair_previous and item.prior
    previous = item.prior.monitor.watch.binding
    eleventh, twelfth = b.pair_tail
    assert [eleventh[1].cycle, twelfth[1].cycle, stopped.cycle] == [11, 12, 13]
    assert previous.pair_tail == (eleventh,) and previous.pair_previous == twelfth
    assert b.pair_previous == (previous.registration, stopped)
    assert item.prior.proofs(stopped, b) == ()
    frame = TypeAdapter(Installation).dump_json(b, warnings="error")
    assert b"pair_tail" in frame
    assert all(str(key).encode() not in frame for key, _ in b.pair_tail)
    for tail in (
        (),
        (eleventh,),
        (twelfth, eleventh),
        (eleventh, eleventh),
        (eleventh, (eleventh[0], twelfth[1])),
        (eleventh, twelfth, b.pair_previous),
        ((eleventh[0], eleventh[1].model_copy(update={"stopped": False})), twelfth),
        (eleventh, (twelfth[0], twelfth[1].model_copy(update={"withdrawn": True}))),
    ):
        with pytest.raises(Unsettled):
            replace(b, pair_tail=tail).check()
    for rebound in (
        replace(b, pair_tail=((uuid4(), eleventh[1]), twelfth)),
        replace(b, pair_tail=(eleventh, (uuid4(), twelfth[1]))),
    ):
        rebound.check()
        assert commitment(rebound) != commitment(b)
        with pytest.raises(Denied):
            item.prior.proofs(stopped, rebound)
    first, last = item.prior_tail
    for bad in (
        replace(item, prior_tail=(first,)),
        replace(item, prior_tail=(last, first)),
        replace(item, prior_tail=(first, first)),
        replace(item, prior_tail=(first, last, item.prior)),
    ):
        with pytest.raises(Denied):
            bad.check(stopped, r.journal, bad.pin(), r.at)
    assert r.journal.debits() == 0
    r.clean()


@pytest.mark.parametrize("number", [11, 12, 13, 14])
@pytest.mark.parametrize("extra_us", [0, 1])
def test_hundred_minute_limit(tmp_path: Path, number: int, extra_us: int) -> None:
    batch = _batch(tmp_path, number=number)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    end = b.window.starts + timedelta(minutes=100, microseconds=extra_us)
    window = b.window.model_copy(update={"ends": end})
    binding = _binding(b, window)
    target = replace(item.target, scope=window.permission, boot=binding.boot, until=end)
    candidate = replace(item, binding=binding, target=target)
    pin = candidate.pin()
    if extra_us:
        with pytest.raises(Denied):
            candidate.check(stopped, r.journal, pin, r.at)
    else:
        assert candidate.check(stopped, r.journal, pin, r.at) == 68
    assert r.journal.debits() == 0
    r.clean()


@pytest.mark.parametrize("number", [10, 11, 12, 13, 14])
def test_two_digit_inventory_restart(tmp_path: Path, number: int) -> None:
    from test_standing_inventory import JOB, OBSERVED, payload, provision

    from tools.standing_inventory import Unobserved

    fetch = MagicMock(side_effect=payload)
    journal = replace(provision(tmp_path), fetch=fetch)
    target = replace(OBSERVED, cycle=number)
    first = journal.sample(target, "name", JOB, "before")
    restarted = replace(journal)
    assert restarted.recorded(target, "name", JOB, "before") == first
    assert restarted.sample(target, "name", JOB, "after").sequence == 2
    for n in (number - 1, number + 1):
        with pytest.raises(Unobserved):
            restarted.sample(
                replace(target, cycle=n), "profile", digest("next"), "before"
            )
    assert restarted.debits() == 2 and fetch.call_count == 4


@pytest.mark.parametrize("number", [8, 9, 10, 11, 12, 13, 14])
@pytest.mark.parametrize("gap", [600, 601])
def test_takeover_rechecks_both_choices(tmp_path: Path, gap: int, number: int) -> None:
    batch = _batch(tmp_path, gap, number=number)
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
