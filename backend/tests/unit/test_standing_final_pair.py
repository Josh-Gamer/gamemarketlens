"""Two stopped empty predecessors, synthetic qualification and no live transport."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
import test_standing_profile_choices as pairs
from pydantic import TypeAdapter, ValidationError
from test_choice_qualification import _CASES, _response
from test_standing_intake import debit
from test_standing_previous_cycle import _binding
from test_standing_profile_choices import Batch, _rebound
from test_standing_schedule import Rig

from game_market_intel.api.bff_choice_qualification import NativeCheck, inspect_list
from game_market_intel.api.bff_choice_wire import commitment
from game_market_intel.api.bff_lookup_exchange import name_pin
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_standing_delivery import challenge_pin, requires_client
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_choice import WitnessedChoice
from tools.standing_enrolment import Prior
from tools.standing_inventory import Startup
from tools.standing_schedule import Cycle
from tools.standing_tasks import Proposal, receiving_monitor


def _final(base: Cycle, at: datetime, rig: Rig) -> Cycle:
    third = _rebound(base, at, rig)
    previous = third.admission
    binding = previous.binding
    stopped = third.opening.model_copy(update={"stopped": True})
    reader = MagicMock()
    conn = reader.return_value.__enter__.return_value
    conn.in_transaction.return_value = True
    conn.exec_driver_sql.return_value.scalar_one.return_value = "on"
    conn.scalar.return_value = stopped.model_dump(mode="json")
    monitor = receiving_monitor(replace(third.watch, reader=reader), rig.owner)
    prior = Prior.recover(monitor, previous.target, rig.journal, stopped)
    conn.scalar.assert_called_once()
    assert not prior.verified and previous.prior is not None
    rig.at = start = at + timedelta(seconds=1)
    window = binding.window.model_copy(update={"starts": start})
    approval = digest("new final approval")
    new = replace(
        _binding(binding, window),
        registration=uuid4(),
        cycle=4,
        intake=(approval, previous.plan.supplement),
        pair_previous=(binding.registration, stopped),
        pair_second=binding.pair_previous,
    )
    target = replace(
        previous.target,
        cycle=4,
        start=start,
        scope=window.permission,
        boot=new.boot,
        created=Startup(start, start, digest("final startup")),
    )
    current = replace(
        previous, binding=new, target=target, prior=prior, second=previous.prior
    )
    return replace(
        third,
        admission=current,
        reviewed=current.pin(),
        watch=replace(third.watch, binding=new),
        previous=stopped,
        opening=third.opening.model_copy(update={"cycle": 4, "approval": approval}),
    )


def _batch(home: Path, gap: int = 615) -> Batch:
    # Construct all four tasks with the new scope, after both original readbacks.
    with patch.object(pairs, "_rebound", _final):
        return Batch(home, timedelta(seconds=gap), rebound=True)


def test_final_enrol_and_confirmation_keep_original_chain(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item, stopped, reviewed = cycle.admission, cycle.previous, cycle.reviewed
    assert item.check(stopped, r.journal, reviewed, r.at) == 68
    writer, reader = MagicMock(), MagicMock()
    for c in (writer, reader):
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.one.return_value = (r.at, True)
    opening = cycle.opening.model_dump(mode="json")
    writer.scalar.side_effect = [True, True, opening]
    item.enrol(writer, stopped, r.journal, reviewed)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    reader.scalar.return_value = opening
    restored = replace(item).confirm(reader, stopped, r.journal, reviewed)
    assert restored.history == item.plan.amendment.previous.history
    assert restored.reserved == (22, 5_836_800)
    assert cycle.predecessor(item.binding, restored) is r.prior.return_value
    r.prior.assert_called_once_with(item.binding, restored)
    assert batch.active(1)
    assert not batch.active(2)  # No fallback to a tuple-only grant.
    for lane in ("name", "profile"):
        assert requires_client("gml-security-v177-standing-final", lane)
    assert not requires_client("gml-security-v177-standing-final", "identity")
    r.clean()


def test_old_identities_and_wrong_proofs_are_denied(tmp_path: Path) -> None:
    batch = _batch(tmp_path)
    cycle, r = batch.base, batch.rig
    item, stopped = cycle.admission, cycle.previous
    b = item.binding
    assert b.pair_previous and b.pair_second and item.prior and item.second
    original = b.pair_second[1]
    adapter = TypeAdapter(Installation)
    current = adapter.dump_json(b, warnings="error")
    assert b"pair_second" in current and b"pair_previous" in current
    for prior in (item.second, item.prior):
        old = prior.monitor.watch.binding
        assert commitment(old) != commitment(b)
        assert b"pair_second" not in adapter.dump_json(old, warnings="error")
        assert str(old.registration).encode() not in current
        for broken in (
            replace(b, registration=old.registration),
            replace(b, intake=old.intake),
        ):
            with pytest.raises(Unsettled):
                broken.check()
    for broken in (
        replace(b, pair_second=None),
        replace(b, pair_previous=None),
        replace(b, pair_previous=b.pair_second, pair_second=b.pair_previous),
    ):
        with pytest.raises(Unsettled):
            broken.check()
    for number, (registration, cut) in enumerate((b.pair_second, b.pair_previous), 2):
        changes: tuple[dict[str, object], ...] = (
            {"withdrawn": True},
            {"stopped": False},
            {"history": (*cut.history, debit(number, 1, True))},
        )
        for change in changes:
            pin = registration, cut.model_copy(update=change)
            bad = (
                replace(b, pair_second=pin)
                if number == 2
                else replace(b, pair_previous=pin)
            )
            with pytest.raises(Unsettled):
                bad.check()
    for invalid in (
        replace(item, second=None),
        replace(item, prior=None),
        replace(item, prior=item.second, second=item.prior),
        replace(item, followon=None),
        replace(item, binding=replace(b, pair_second=(uuid4(), original))),
        replace(item, binding=replace(b, pair_previous=(uuid4(), stopped))),
        replace(
            item, binding=replace(b, registration=item.plan.amendment.registration)
        ),
    ):
        with pytest.raises(Denied):
            invalid.check(stopped, r.journal, invalid.pin(), r.at)
    with pytest.raises(Denied):
        item.activity(original, cycle.opening, cycle.opening, cycle.reviewed, r.at)
    with pytest.raises(Denied):
        item.check(stopped, r.journal, cycle.reviewed, item.target.until)
    with pytest.raises(Unsettled):
        cycle.opening.next_slot("profile", r.at)
    for extra in (debit(3, 1, True), debit(4, 1, True)):
        bad_head = cycle.opening.model_copy(
            update={"history": (*stopped.history, extra)}
        )
        with pytest.raises(ValidationError):
            Interval.model_validate_json(bad_head.model_dump_json())
    r.clean()


class _Observed(Proposal):
    """Model the trusted host's qualified subclass."""


def _grants(batch: Batch) -> tuple[dict[int, Proposal], dict[int, WitnessedChoice]]:
    grants: dict[int, Proposal] = {}
    choices: dict[int, WitnessedChoice] = {}
    for n in (1, 3):
        game, title, store = _CASES[n // 2]
        source, target = batch.tasks[n - 1 : n + 1]
        owner = batch.owner[n]
        check = NativeCheck(source.parent, n)
        data = _response(check)
        result = NameResult(data)
        query = name_pin(
            NameIdentityRequest(mode="name", game_name=title, language="en")
        )
        scope = batch.base.admission.binding.window
        operation = digest(["provider-draw-v1", scope.pin, str(owner.request)])
        proof = result.proof(operation, query)
        key = challenge_pin(
            source.scope, n, source.parent, owner.observation, proof, None, None
        )
        batch.owner[n] = replace(
            owner,
            proof=proof,
            client_receipt=digest(
                ["standing-client-receipt-v1", key, result.client_receipt(key)]
            ),
        )
        batch.tasks[n - 1] = source.model_copy(
            update={"intent": query, "receipt": proof}
        )
        request = ProfileRequest(
            action="review_profile", igdb_id=game, selected_title=title
        )
        use = batch.grants[n + 1][1]
        rights = digest(
            [
                "selected-profile-v1",
                request.model_dump(mode="json"),
                use.model_dump(mode="json"),
            ]
        )
        batch.tasks[n] = target.model_copy(update={"intent": rights})
        grants[n + 1] = _Observed(request, use, store, lambda a, b, c: True)
        row = inspect_list(
            data,
            native=check,
            ordinal=n,
            name=source.parent,
            query=title,
            challenge=key,
            pairs=result._pairs,
        )
        assert row is not None and source.received is not None
        stamp = source.received + timedelta(seconds=1)
        ack = row.attest(
            key, game, row.candidate, (row.client, row.title), target.parent, stamp
        )
        choices[n + 1] = WitnessedChoice(
            key, target.parent, result._pairs, game, row.candidate, stamp, ack
        )
    return grants, choices


@pytest.mark.parametrize("gap", [600, 601])
def test_takeover_rechecks_both_qualified_pairs(tmp_path: Path, gap: int) -> None:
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
        for pos in (2, 4):
            original = choices[pos]
            choices[pos] = replace(original, qualification=None)
            assert not allowed(4)
            choices[pos] = original
        assert allowed(4)
    batch.rig.clean()
