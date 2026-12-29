"""Independent receipt, explicit choice and task checks for the title-free handoff."""

from __future__ import annotations

import pickle
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from test_standing_profile_choices import Batch

from game_market_intel.api.bff_search_admission import search_draw
from game_market_intel.api.bff_standing_delivery import challenge_pin
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from tools.standing_choice import WitnessedChoice

if TYPE_CHECKING:
    from pathlib import Path

    from test_standing_result import _rows

    from tools.standing_control import Intent
    from tools.standing_inventory import Phase
    from tools.standing_schedule import Cycle
else:
    from tests.unit.test_standing_result import _rows

_STEP = timedelta(seconds=1)


def _proofs(batch: Batch) -> dict[int, WitnessedChoice]:
    first, second = _rows()
    pairs = tuple((r.source_game_id, r.candidate_id) for r in (first, second))
    proofs: dict[int, WitnessedChoice] = {}
    for pos, selected in ((2, second), (4, first)):
        name, profile = batch.tasks[pos - 2 : pos]
        assert name.received is not None and name.observation is not None
        assert name.receipt is not None
        challenge = (
            "0"
            + pin(
                [
                    "gml-client-challenge-v1",
                    name.scope,
                    name.ordinal,
                    str(name.parent),
                    name.observation,
                    name.receipt,
                    None,
                    None,
                ]
            )[1:]
        )
        received = pin(["gml-client-name-v1", challenge, pairs])
        assert batch.owner[name.ordinal].client_receipt == pin(
            ["standing-client-receipt-v1", challenge, received]
        )
        proofs[pos] = WitnessedChoice(
            challenge=challenge,
            parent=profile.parent,
            pairs=pairs,
            game=selected.source_game_id,
            candidate=selected.candidate_id,
            witnessed=name.received + _STEP,
        )
    return proofs


def _reopen(
    batch: Batch, proofs: dict[int, WitnessedChoice], n: int, phase: Phase
) -> tuple[Cycle, Intent]:
    original, intent = batch.restart(n, phase)
    cycle = replace(batch.base, watch=original.watch).bind_profiles(
        audit=lambda task: batch.owner.get(task.ordinal),
        client=lambda name, profile: proofs.get(profile.ordinal),
        eligibility=batch.grants.get,
    )
    return cycle, intent


def test_only_ordered_ids_and_event_on_rebinding(tmp_path: Path) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    batch.client.clear()
    proofs = _proofs(batch)
    for n in (2, 4):
        item = proofs[n]
        assert item.candidate not in repr(item)
        with pytest.raises(TypeError, match="Transient selection"):
            pickle.dumps(item)
        before, intent = _reopen(batch, proofs, n, "before")
        job = intent.key(before.watch.binding)
        assert before.authorized(intent, batch.rig.head)
        assert before.active(before.admission.target, "profile", job, "before")
        after, closed = _reopen(batch, proofs, n, "after")
        assert after.watch is not before.watch
        assert after.active(after.admission.target, "profile", job, "after")
        assert not after.authorized(closed, batch.rig.head)
    batch.rig.clean()


@pytest.mark.parametrize(
    ("extra", "valid"),
    [
        ((103, "idc-0000000000e1"), False),
        ((225, "idc-000000000067"), False),
        ((225, "idc-0000000000e1"), True),
        ((2**31, "idc-0000000000e1"), True),
        ((2**53 - 1, "idc-0000000000e1"), True),
        ((2**53, "idc-0000000000e1"), False),
    ],
)
def test_unselected_rows_even_with_matching_receipts(
    tmp_path: Path, extra: tuple[int, str], valid: bool
) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    good = _proofs(batch)[2]
    assert good.game == 9 and good.pairs[0] == (103, "idc-000000000067")
    pairs = (*good.pairs, extra)
    name, profile = batch.tasks[:2]
    scope = batch.base.admission.binding.window.pin
    operation = pin(["provider-draw-v1", scope, str(search_draw(name.parent))])
    proof = pin(["igdb-name-result-v1", operation, name.intent, pairs])
    assert name.observation is not None
    challenge = challenge_pin(
        name.scope, 1, name.parent, name.observation, proof, None, None
    )
    received = pin(["gml-client-name-v1", challenge, pairs])
    audit = pin(["standing-client-receipt-v1", challenge, received])
    batch.tasks[0] = name.model_copy(update={"receipt": proof})
    batch.owner[1] = replace(batch.owner[1], proof=proof, client_receipt=audit)
    item = replace(good, challenge=challenge, pairs=pairs)
    assert item.parent == profile.parent
    cycle, intent = _reopen(batch, {2: item}, 2, "before")
    assert cycle.authorized(intent, batch.rig.head) is valid
    batch.rig.clean()


@pytest.mark.parametrize("pos", [2, 4])
def test_each_binding_before_and_after_confirmation(tmp_path: Path, pos: int) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    batch.client.clear()
    proofs = _proofs(batch)
    good, other = proofs[pos], proofs[6 - pos]
    name, profile = batch.tasks[pos - 2 : pos]
    assert name.received is not None
    changed = {
        "challenge": replace(good, challenge=other.challenge),
        "parent": replace(good, parent=other.parent),
        "order": replace(good, pairs=good.pairs[::-1]),
        "partial": replace(good, pairs=((good.game, good.candidate),)),
        "duplicate": replace(good, pairs=good.pairs + good.pairs[:1]),
        "empty": replace(good, pairs=()),
        "game": replace(good, game=other.game),
        "candidate": replace(good, candidate=other.candidate),
        "valid-other": replace(good, candidate=other.candidate, game=other.game),
        "early": replace(good, witnessed=name.received - timedelta(microseconds=1)),
        "late": replace(good, witnessed=profile.submitted),
    }
    for fault, bad in changed.items():
        assert bad != good
        proofs[pos] = bad
        cycle, intent = _reopen(batch, proofs, 4, "before")
        job = intent.key(cycle.watch.binding)
        assert not cycle.authorized(intent, batch.rig.head), fault
        assert not cycle.active(cycle.admission.target, "profile", job, "before"), fault
        closed, _ = _reopen(batch, proofs, 4, "after")
        target = closed.admission.target
        assert not closed.active(target, "profile", job, "after"), fault
        proofs[pos] = good
        fresh, original = _reopen(batch, proofs, 4, "before")
        assert fresh.authorized(original, batch.rig.head), fault
    batch.rig.clean()
