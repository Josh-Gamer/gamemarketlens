"""A stopped pointer must not reveal sealed material before current authorization."""

from datetime import timedelta
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from test_experiment_lookup_retry import _sources
from test_experiment_sealed_restore import Context, signed_context

from game_market_intel.services import experiment_successor as successor
from game_market_intel.services.experiment_permissions import Terms
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.services.experiment_reference_reader import Reader


@pytest.fixture(scope="module")
def authorized() -> Context:
    return signed_context()[2]


def test_register_waits_for_operator(authorized: Context) -> None:
    from game_market_intel.services import experiment_control as control

    reg = authorized.reg
    link = reg.continuation
    assert link and link.sealed
    study = MagicMock()
    bridge = study.bridge
    bridge.registration = reg
    bridge.approval.scope.seal = reg.seal
    snapshot = bridge.snapshot.return_value
    snapshot.slices = snapshot.events = snapshot.ordinary = ()
    base = {"experiment": "controlled-pair-v1", "registration": reg.seal}
    run = control.Control()
    with patch.object(control, "independent") as confirm:
        register = control.Command.model_validate(dict(base, action="register"))
        assert run.enroll(study, register) == "recorded"
        read = control.Command.model_validate(dict(base, action="read"))
        waiting = run.enroll(study, read)
        assert isinstance(waiting, control.View)
        assert waiting.phase == "blocked" and waiting.ticket == link.ticket
        assert waiting.head == link.sealed.binding(reg.seal) and not waiting.contacts
        confirm.assert_called_once_with(bridge, snapshot)
        enter = control.Command.model_validate(
            dict(
                base,
                action="enter",
                ticket=link.ticket,
                expected=waiting.cursor,
                permission=uuid4(),
                lane="1",
            )
        )
        with pytest.raises(PermissionError):
            run.enroll(study, enter)
        snapshot.slices = (object(),)
        with pytest.raises(PermissionError):
            run.enroll(study, read)
        snapshot.slices = ()
        confirm.side_effect = ValueError("changed after registration")
        with pytest.raises(ValueError):
            run.enroll(study, read)
        study.register.assert_called_once_with()
        bridge.enter.assert_not_called()


@pytest.mark.parametrize(
    ("fault", "reads"),
    (
        ("inactive", ()),
        ("old-usage", ()),
        ("unexpected-citation", ()),
        ("unexpected-comparison", ()),
        ("allocation", ()),
        ("revoked", ()),
        ("spent", (False,)),
        ("changed-terms", (False,)),
        ("window-end", (False,)),
        ("different-commit", (False, True)),
        ("after-restore", (False, True)),
        ("", (False, True)),
    ),
)
def test_gate_before_material(
    authorized: Context, fault: str, reads: tuple[bool, ...]
) -> None:
    reg = authorized.reg
    link = reg.continuation
    assert link and link.sealed
    when = reg.order.opens + timedelta(seconds=5)
    deadline = when + timedelta(seconds=55)
    head = link.sealed.binding(reg.seal)
    decision = Decision(
        request=uuid4(),
        owner=reg.order.owner,
        origin=link.origin,
        ticket=link.ticket,
        operations=link.operations,
        old=link.original_seal,
        seal=reg.seal,
        release=reg.deployment,
        head=head,
        basis="1" * 64,
        rights="2" * 64,
        carry="3" * 64,
        expires=reg.order.closes,
    )
    bridge, data, snapshot, statement = (MagicMock() for _ in range(4))
    bridge.registration = reg
    bridge.clock.return_value = when
    data.archive.sealed_books = authorized.books
    data.sealed_use = authorized.use
    marker, active = MagicMock(), MagicMock()
    marker.ticket.stopped = reg.order.opens
    marker.head = head
    marker.entries = marker.records = marker.checks = active.records = ()
    active.ticket.stopped = None
    active.ticket.deadline = deadline
    snapshot.slices = (marker, active)
    sources = _sources(tuple(uuid4() for _ in range(8)))
    first, second = sources.order.lanes
    faults = {
        "unexpected-citation": {"reused_at": when},
        "unexpected-comparison": {"comparison_receipt": "4" * 64},
        "old-usage": {"prior": second.prior.model_copy(update={"business": 7})},
        "allocation": {"normal_ceiling": 23},
    }
    if fault in faults:
        sources.order.lanes = (first, second.model_copy(update=faults[fault]))
    store = bridge.factory.return_value.__enter__.return_value.evaluation
    seen: list[bool] = []

    def frames(*args: object, material: bool) -> tuple[tuple[object, ...], ...]:
        seen.append(material)
        meta = decision.model_dump(mode="json")
        if material and fault == "different-commit":
            meta["request"] = str(uuid4())
        return (("reference", 1, 0, meta, None),)

    store.sealed_frames.side_effect = frames
    with (
        patch.object(successor, "Confirmations") as confirmations,
        patch.object(Terms, "read") as terms,
        patch.object(Reader, "verify_use") as verify,
        patch.object(successor, "restore_sealed") as restore,
        patch.object(successor, "comparisons"),
    ):
        current = data.archive.citation.active
        terms.side_effect = [
            object() if fault == "revoked" else current,
            object() if fault == "changed-terms" else current,
        ]
        if fault == "inactive":
            confirmations.return_value.active.side_effect = PermissionError
        if fault == "spent":
            verify.side_effect = PermissionError
        if fault == "window-end":
            verify.side_effect = lambda *_: setattr(
                bridge.clock, "return_value", deadline
            )
        if fault == "after-restore":
            restore.side_effect = lambda *_: setattr(
                bridge.clock, "return_value", deadline
            )
        if fault:
            with pytest.raises(PermissionError):
                successor._inherited(bridge, data, sources, snapshot, statement)
        else:
            receipt = successor._inherited(bridge, data, sources, snapshot, statement)
            assert receipt.decision == decision.key
            verify.assert_called_once()
            confirmations.return_value.active.assert_called_once_with(
                reg.seal, active.ticket
            )
        assert tuple(seen) == reads
        assert restore.call_count == int(fault in ("", "after-restore"))
