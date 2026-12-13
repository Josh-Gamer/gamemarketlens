"""A missing acknowledgement never implies permission to dispatch again."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Never
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    SLOTS,
    Lease,
    Operation,
    Receipt,
    Run,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
)
from game_market_intel.research_reports.quality_pair.experiment_worker import (
    Action,
    Claim,
    Snapshot,
    advance,
)

if TYPE_CHECKING:
    from test_experiment_delivery import fixture
else:
    from tests.unit.test_experiment_delivery import fixture


@pytest.mark.parametrize("partial", [False, True])
def test_material_roundtrip_is_bound_to_the_admitted_sample(partial: bool) -> None:
    pair = fixture(partial=partial)
    en, cn, tw = pair.baseline
    archive = FixedMaterial(
        canonical=pair.canonical, baseline=(en, cn, tw), result=pair.result
    )
    wire = archive.model_dump_json().encode()
    pin = sha256(wire).hexdigest()
    spec = pair.run.spec
    recovered = FixedMaterial.restore(wire, pin, spec)
    assert recovered == archive
    recovered.result.verify(pair.run)
    with pytest.raises(ValueError, match="digest"):
        FixedMaterial.restore(wire + b" ", pin, spec)
    with pytest.raises(ValueError, match="Unbound"):
        FixedMaterial.restore(wire, pin, spec.model_copy(update={"sample": uuid4()}))


def refused(*args: object) -> Never:
    raise AssertionError("Unexpected worker side effect.")


def test_commit_ambiguity_does_not_invoke_or_replay() -> None:
    pair = fixture()
    now = datetime.now(UTC)
    end = now + timedelta(minutes=3)
    grant = pair.run.grant.model_copy(
        update={"opened": now, "deadline": end, "closed": None}
    )
    start = Run(spec=pair.run.spec, grant=grant, history=())
    lease = Lease(
        owner=grant.owner, grant_id=grant.grant_id, worker=uuid4(), fence=1, until=end
    )
    claim = Claim(
        lease=lease,
        snapshot=Snapshot(run=start, closure=None),
        permit=SecretStr("synthetic-capability"),
    )
    assert "synthetic-capability" not in repr(claim) + claim.model_dump_json()
    step = pair.result.steps[0]
    assert step
    op = start.next_operation(lease, now, step.input_sha256)
    hold = Receipt(
        operation=op,
        worker=lease.worker,
        fence=1,
        at=now,
        day=now.date(),
        state="reserved",
        held=SLOTS[0].node.reserve,
        actual=None,
        observation_sha256=None,
        output_sha256=None,
        decision=None,
    )

    def saved(row: Receipt) -> Snapshot:
        return Snapshot(
            run=Run(spec=start.spec, grant=grant, history=(row,)), closure=None
        )

    calls = []
    permit = uuid4()

    def stop(
        c: Claim, action: Action, request: Operation | None, key: UUID | None
    ) -> Snapshot:
        assert c == claim and request == op
        calls.append(action)
        if action == "reserve":
            assert key is None
            return saved(hold)
        assert action == "dispatch" and key == permit
        raise TimeoutError

    with pytest.raises(TimeoutError):
        advance(claim, pair.result, stop, lambda _: permit, refused)
    assert calls == ["reserve", "dispatch"]
    lost = hold.model_copy(update={"state": "unknown"})
    next_claim = claim.model_copy(
        update={
            "lease": lease.model_copy(update={"worker": uuid4(), "fence": 2}),
            "snapshot": saved(lost),
        }
    )
    with pytest.raises(ValueError, match="Unknown or released"):
        advance(next_claim, pair.result, refused, refused, refused)

    observed = lost.model_copy(
        update={"state": "bound", "observation_sha256": "e" * 64}
    )
    recovered = next_claim.model_copy(update={"snapshot": saved(observed)})

    def settle(
        c: Claim, action: Action, request: Operation | None, key: UUID | None
    ) -> Snapshot:
        assert c == recovered and request == op and key is None and action == "settle"
        return saved(
            observed.model_copy(
                update={
                    "state": "settled",
                    "decision": step.decision,
                    "actual": 321,
                    "held": 0,
                    "output_sha256": step.output_sha256,
                }
            )
        )

    assert (
        advance(recovered, pair.result, settle, refused, refused).run.history[-1].actual
        == 321
    )
