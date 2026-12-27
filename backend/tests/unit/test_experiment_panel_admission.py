"""Tamper checks for the two independent SC162 projection reads."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from hashlib import sha256
from unittest.mock import MagicMock, Mock

import pytest
import test_experiment_panel_projection as projections

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    ORDERED,
)
from game_market_intel.services import experiment_panel_accounts
from game_market_intel.services.experiment_panel_admission import (
    _fingerprint,
    _original,
    _split,
    verify_history,
)
from game_market_intel.services.experiment_panel_projection import project_panel
from game_market_intel.services.experiment_snapshot import Frame


def _rows() -> tuple[Frame, ...]:
    at = datetime(2026, 1, 1, tzinfo=UTC)
    stamp = dict(
        seal=digest("seal"),
        binding=digest("R1"),
        paid=123,
        signatures=[digest("a"), digest("b")],
        closed=[at.isoformat(), at.isoformat()],
        opened=(at + timedelta(minutes=1)).isoformat(),
        withdrawn=(at + timedelta(minutes=2)).isoformat(),
        heads=[digest("1"), digest("2")],
    )
    return (
        ("binding", 0, 0, stamp, None),
        ("first_entry", 1, 1, {}, b"left"),
        ("second_entry", 2, 2, {}, b"right"),
        ("panel", 0, 1, {"held": 1}, None),
        *(
            ("research", 1, k % 23, dict[str, object](position=k), None)
            for k in range(49)
        ),
    )


def _receipts(rows: tuple[Frame, ...]) -> tuple[Frame, ...]:
    return tuple(
        (name, lane, pos, data, None if body is None else sha256(body).digest())
        for name, lane, pos, data, body in reversed(rows)
    )


def test_both_readings_cover_each_historical_address_once() -> None:
    rows = _rows()
    info, first, second, books = _split(rows)
    assert info.paid == 123
    assert first == (("entry", 1, 1, {}, b"left"),)
    assert second == (("entry", 2, 2, {}, b"right"),)
    assert len(books) == 50
    pin = _fingerprint(rows, bodies=True)
    receipts = _receipts(rows)
    bridge, grant = MagicMock(), Mock(blocks=False)
    reader = bridge.factory.return_value.__enter__.return_value.evaluation
    reader.panel_research.return_value = receipts
    verify_history(bridge, grant, pin)
    assert reader.panel_research.call_args.kwargs == {"bodies": False, "preview": False}
    grant.preview = True
    verify_history(bridge, grant, pin)
    assert reader.panel_research.call_args.kwargs == {"bodies": False, "preview": True}
    for foreign in (
        receipts[:-1],
        receipts + receipts[:1],
        (*receipts[:-2], ("first_entry", 1, 1, {}, b"z" * 32), receipts[-1]),
        (receipts[1], *receipts[1:]),
    ):
        reader.panel_research.return_value = foreign
        with pytest.raises(PermissionError):
            verify_history(bridge, grant, pin)
    for unexpected in (
        rows + rows[:1],
        rows[:-1],
        (*rows[:3], ("panel", 0, 1, {}, b"disallowed"), *rows[4:]),
        (*rows, ("other", 0, 1, {}, None)),
    ):
        with pytest.raises(ValueError):
            _split(unexpected)
    with pytest.raises(ValueError):
        _fingerprint(rows, bodies=False)


def test_bounded_preview_keeps_one_observation_and_readback() -> None:
    from game_market_intel.services.experiment_panel_comparison import Unit

    grant = Mock(preview=True, blocks=True, projection="a" * 64)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    until = now + timedelta(seconds=90)
    rows = _rows()
    pin = _fingerprint(rows, bodies=True)
    units = tuple(
        Unit(i, 123, grant.projection, f"private-{i}") for i in range(4, 37, 3)
    )
    receipts = [(unit.receipt(),) for unit in units]
    for fault, calls in (
        ("none", 12),
        ("timeout", 10),
        ("late", 11),
        ("stale", 11),
        ("duplicate", 11),
        ("missing", 0),
        ("history", 12),
    ):
        bridge = MagicMock()
        reader = bridge.factory.return_value.__enter__.return_value.evaluation
        bridge.clock.side_effect = [now] * (calls * 2) + [until]
        replies = [*receipts, _receipts(rows)]
        if fault == "stale":
            replies[10] = (replace(units[-1], document="wrong").receipt(),)
        if fault == "duplicate":
            replies[10] = receipts[0]
        if fault == "history":
            replies[-1] = replies[-1][1:]
        reader.panel_research.side_effect = replies
        witness = units[:-1] if fault == "missing" else units

        verify = partial(
            verify_history,
            bridge,
            grant,
            pin,
            witness=witness,
            largest=123,
            until=until,
        )

        if fault == "none":
            verify()
        else:
            error = TimeoutError if fault in ("timeout", "late") else PermissionError
            with pytest.raises(error) as failed:
                verify()
            assert "private" not in str(failed.value)
        issued = reader.panel_research.call_args_list
        expected = [unit.projection() for unit in units] + [grant.projection]
        assert [call.args[3] for call in issued] == expected[:calls]
        assert all(call.kwargs == {"bodies": False, "preview": True} for call in issued)
        assert bridge.factory.call_count == calls
        assert bridge.factory.return_value.__exit__.call_count == calls
        assert bridge.current.call_count == calls * 2


@pytest.mark.parametrize("finished", [0, 10, 11])
def test_comparison_expires_during_authentication(finished: int) -> None:
    from game_market_intel.services.experiment_panel_comparison import Unit

    grant = Mock(preview=True, blocks=True, projection="b" * 64)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    until = now + timedelta(seconds=90)
    units = tuple(
        Unit(i, 123, grant.projection, f"private-{i}") for i in range(4, 37, 3)
    )
    bridge = MagicMock()
    reader = bridge.factory.return_value.__enter__.return_value.evaluation
    reader.panel_research.side_effect = [(unit.receipt(),) for unit in units]
    bridge.clock.side_effect = [now] * (2 * finished + 1) + [until]
    with pytest.raises(TimeoutError):
        verify_history(bridge, grant, "c" * 64, witness=units, largest=123, until=until)
    assert reader.panel_research.call_count == finished
    assert bridge.factory.return_value.__exit__.call_count == finished + 1


def _legacy_grant(protocol: str, **fields: object) -> Mock:
    grant = Mock(
        protocol=protocol, allocated=False, inline=False, blocks=False, renewed=False
    )
    grant.configure_mock(**fields)
    return grant


def test_both_exclusions_are_read_and_bound_separately() -> None:
    from test_experiment_panel_risk import HISTORY, ordered_case

    rows = _rows()
    _, _, history = ordered_case()
    first, second = history.exclusions
    stamp, *_ = _split(rows)
    assert "prior_combined" not in stamp.model_dump(mode="json")
    binding = rows[0][3]
    binding["excluded"] = first.model_dump(mode="json")
    binding["prior_combined"] = second.model_dump(mode="json")
    stamp, _, _, books = _split(rows)
    grant = _legacy_grant(ORDERED)
    assert stamp.attach(HISTORY, grant) == history
    assert len(books) == 50
    with pytest.raises(ValueError, match="already attached"):
        stamp.attach(history, grant)
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, _legacy_grant(ORDERED, seal=second.seal))
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, _legacy_grant(ORDERED, trial=first.ticket))

    original = _fingerprint(rows, bodies=True)
    for key in ("excluded", "prior_combined"):
        changed = dict(binding)
        changed.pop(key)
        missing: tuple[Frame, ...] = (("binding", 0, 0, changed, None), *rows[1:])
        assert _fingerprint(missing, bodies=True) != original
    binding["prior_combined"] = {"paid": second.paid}
    with pytest.raises(ValueError):
        _split(rows)


def test_choice_reads_the_r5_settlement_separately_from_the_r4_cell() -> None:
    from test_experiment_panel_risk import HISTORY, choice_case

    rows = _rows()
    _, _, history = choice_case()
    failed = history.prior_citation
    assert failed and history.prior_ordered
    binding = rows[0][3]
    binding.update(
        history.model_dump(
            mode="json",
            include={"excluded", "prior_combined", "prior_ordered", "prior_citation"},
        )
    )
    stamp, _, _, books = _split(rows)
    grant = _legacy_grant(CHOICE)
    assert len(books) == 50 and stamp.attach(HISTORY, grant) == history
    with pytest.raises(ValueError, match="R5 settlement"):
        stamp.attach(HISTORY, _legacy_grant(CITATION))
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, _legacy_grant(CHOICE, trial=failed.ticket))
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, _legacy_grant(CHOICE, seal=failed.pin))
    pin = _fingerprint(rows, bodies=True)
    del binding["prior_citation"]
    assert pin != _fingerprint(rows, bodies=True)
    previous, *_ = _split(rows)
    assert "prior_citation" not in previous.model_dump(mode="json")
    with pytest.raises(ValueError, match="R5 settlement"):
        previous.attach(HISTORY, grant)
    binding["prior_citation"] = {"paid": failed.paid}
    with pytest.raises(ValueError):
        _split(rows)


def test_replacement_binds_the_closed_r6_execution_without_changing_old_book(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_experiment_panel_risk import HISTORY, HOLD, replacement_case

    from game_market_intel.research_reports.quality_pair.experiment_budget import (
        Budget,
    )
    from game_market_intel.services import experiment_panel_admission as admission

    order, target, history = replacement_case()
    choice = history.prior_choice
    assert choice
    budget = Budget.quoted(order, daily=None)
    rows = _rows()
    binding = rows[0][3]
    binding.update(
        history.model_dump(
            mode="json",
            include={
                "excluded",
                "prior_combined",
                "prior_ordered",
                "prior_citation",
                "heads",
            },
        ),
        binding=HISTORY.ticket.binding,
        withdrawn=HISTORY.withdrawn.isoformat(),
        opened=HISTORY.ticket.opens.isoformat(),
    )
    old, *_ = _split(rows)
    original = old.model_dump_json()
    assert "prior_choice" not in old.model_dump(mode="json")
    old_pin = _fingerprint(rows, bodies=True)
    legacy = _legacy_grant(CHOICE, version="independent-panel-v6", execution=None)
    assert old.attach(HISTORY, legacy) == history.model_copy(
        update={"prior_choice": None}
    )
    grant = _legacy_grant(
        CHOICE,
        version="independent-panel-v6b",
        allocated=True,
        execution=digest("independent replacement draw"),
        owner=order.owner,
        study=order.rules.study,
        ticket=target.ticket,
        deadline=target.deadline,
        lanes=tuple(Mock(closed=t) for t in old.closed),
        history=history.pin(HOLD, order, budget, target.ticket, target.deadline),
    )
    with pytest.raises(ValueError, match="unresolved R6"):
        old.attach(HISTORY, grant)
    binding["prior_choice"] = choice.model_dump(mode="json")
    stamp, *_ = _split(rows)
    assert stamp.attach(HISTORY, grant) == history
    with monkeypatch.context() as patch:
        patch.setattr(grant, "blocks", True)
        with pytest.raises(ValueError, match="unresolved R6"):
            stamp.attach(HISTORY, grant)
    with pytest.raises(ValueError, match="unresolved R6"):
        stamp.attach(HISTORY, legacy)
    with pytest.raises(ValueError, match="already attached"):
        stamp.attach(history, grant)

    def reject(field: str, value: object) -> None:
        with monkeypatch.context() as patch:
            patch.setattr(grant, field, value)
            with pytest.raises(ValueError, match="Conflicting historical"):
                stamp.attach(HISTORY, grant)

    for field in ("trial", "owner", "study", "ticket"):
        for identity in choice.identities:
            reject(field, identity)
    for field in ("seal", "approval", "history", "projection", "ledger", "execution"):
        for pin in choice.pins:
            reject(field, pin)
    reject("execution", None)

    # Exercise the real history pin before allowing access to the prior panel.
    lane = Mock()
    reg = lane.study.bridge.registration
    reg.order, reg.budget = order, budget
    previous = Mock()
    monkeypatch.setattr(admission, "_original", Mock())
    monkeypatch.setattr(admission, "_previous", previous)
    monkeypatch.setattr(
        experiment_panel_accounts, "read", Mock(return_value=(HISTORY, HOLD))
    )
    assert admission._history(lane, grant, rows) == (
        stamp,
        history,
        HOLD,
        previous.return_value,
    )
    expected = _fingerprint(rows, bodies=True)
    assert expected != old_pin
    bridge = MagicMock()
    reader = bridge.factory.return_value.__enter__.return_value.evaluation
    grant.preview = True
    reader.panel_research.return_value = _receipts(rows)
    verify_history(bridge, grant, expected)
    assert reader.panel_research.call_args.kwargs == {"bodies": False, "preview": True}
    for field in ("seal", "request", "decision", "binding", "pin"):
        binding["prior_choice"] = {
            **choice.model_dump(mode="json"),
            field: digest(["different", field]),
        }
        reader.panel_research.return_value = _receipts(rows)
        with pytest.raises(PermissionError, match="Historical binding changed"):
            verify_history(bridge, grant, expected)
        with pytest.raises(PermissionError, match="historical costs"):
            admission._history(lane, grant, rows)
    previous.assert_called_once()
    binding["prior_choice"] = {"held": choice.held}
    with pytest.raises(ValueError):
        _split(rows)
    del binding["prior_choice"]
    restored, *_ = _split(rows)
    assert restored.model_dump_json() == original
    assert _fingerprint(rows, bodies=True) == old_pin


sample = projections.sample


def test_only_renewed_admission_requires_the_sc171_contact() -> None:
    from uuid import uuid4

    from test_experiment_panel_risk import HISTORY, renewed_case

    from game_market_intel.services.experiment_panel_runtime import PanelGrant

    order, target, history = renewed_case()
    assert history.prior_blocks is not None
    rows = _rows()
    rows[0][3].update(
        history.model_dump(
            mode="json",
            include={
                "excluded",
                "prior_combined",
                "prior_ordered",
                "prior_citation",
                "prior_choice",
                "prior_launch",
                "prior_inline",
                "prior_blocks",
            },
        )
    )
    stamp, *_ = _split(rows)
    prior = stamp.model_copy(update={"prior_blocks": None})
    # Isolate the binding check with the actual version-derived properties.
    renewed = PanelGrant.model_construct(
        version="independent-panel-v6e",
        protocol=CHOICE,
        execution=digest("renewed draw"),
        trial=uuid4(),
        ticket=target.ticket,
        study=order.rules.study,
        owner=order.owner,
        seal=digest("renewed seal"),
        approval=order.approval,
        history=digest("renewed history"),
        projection=digest("renewed projection"),
        ledger=digest("renewed ledger"),
    )
    blocks = renewed.model_copy(update={"version": "independent-panel-v6d"})
    assert stamp.attach(HISTORY, renewed).contacts == history.contacts
    assert prior.attach(HISTORY, blocks).prior_blocks is None
    with pytest.raises(ValueError, match="unresolved R6"):
        prior.attach(HISTORY, renewed)
    with pytest.raises(ValueError, match="unresolved R6"):
        stamp.attach(HISTORY, blocks)


def test_old_packet_is_an_independent_anchor_for_the_first_signature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        Registration,
    )

    stamp, *_ = _split(_rows())
    raw = b"canonical packet"
    stamp = stamp.model_copy(update={"seal": sha256(raw).hexdigest()})
    old = Mock(spec=Registration)
    old.pack.return_value = raw
    old.frozen = object()
    old.continuation = Mock()
    old.continuation.sealed.receipt = stamp.signatures[0]
    monkeypatch.setattr(Registration, "model_validate_json", lambda data: old)
    rows: tuple[Frame, ...] = (("packet", -1, 0, {}, raw),)
    assert _original(rows, stamp) is old
    changed = (digest("wrong sign-off"), stamp.signatures[1])
    with pytest.raises(ValueError, match="first-lane sign-off"):
        _original(rows, stamp.model_copy(update={"signatures": changed}))
    old.continuation.sealed = None
    with pytest.raises(ValueError, match="first-lane sign-off"):
        _original(rows, stamp)


def test_only_the_current_verified_allocation_may_change(
    sample: projections.Projection,
) -> None:
    link = sample.registration.continuation
    assert link
    new = digest("new approved allocation")
    changed = replace(
        sample,
        registration=sample.registration.model_copy(
            update={"continuation": link.model_copy(update={"allocation": new})}
        ),
    )

    def project(pin: str | None) -> None:
        project_panel(
            changed.previous,
            changed.registration,
            changed.lanes,
            expected=changed.pin,
            heads=changed.heads,
            signatures=changed.signatures,
            withdrawn=changed.withdrawn,
            opened=changed.opened,
            at=changed.opened,
            allocation=pin,
        )

    for wrong in (None, link.allocation):
        with pytest.raises(ValueError):
            project(wrong)
    project(new)
