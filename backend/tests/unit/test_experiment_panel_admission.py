"""Tamper checks for the two independent SC162 projection reads."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import MagicMock, Mock

import pytest
import test_experiment_panel_projection as projections

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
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


def test_both_readings_cover_each_historical_address_once() -> None:
    rows = _rows()
    info, first, second, books = _split(rows)
    assert info.paid == 123
    assert first == (("entry", 1, 1, {}, b"left"),)
    assert second == (("entry", 2, 2, {}, b"right"),)
    assert len(books) == 50
    pin = _fingerprint(rows, bodies=True)
    receipts = tuple(
        (name, lane, pos, data, None if body is None else sha256(body).digest())
        for name, lane, pos, data, body in reversed(rows)
    )
    bridge, grant = MagicMock(), Mock()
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
    grant = Mock()
    assert stamp.attach(HISTORY, grant) == history
    assert len(books) == 50
    with pytest.raises(ValueError, match="already attached"):
        stamp.attach(history, grant)
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, Mock(seal=second.seal))
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, Mock(trial=first.ticket))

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
    grant = Mock(protocol=CHOICE)
    assert len(books) == 50 and stamp.attach(HISTORY, grant) == history
    with pytest.raises(ValueError, match="R5 settlement"):
        stamp.attach(HISTORY, Mock(protocol=CITATION))
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, Mock(protocol=CHOICE, trial=failed.ticket))
    with pytest.raises(ValueError, match="Reused"):
        stamp.attach(HISTORY, Mock(protocol=CHOICE, seal=failed.pin))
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


sample = projections.sample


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
