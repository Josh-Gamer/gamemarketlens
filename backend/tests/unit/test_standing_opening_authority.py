"""Opening receipts must belong to the current task and the current check."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from tools.standing_control import Controller, OpeningAuthority
from tools.standing_inventory import Unobserved
from tools.standing_render import Reader

if TYPE_CHECKING:
    from test_standing_control import Rig
    from test_standing_inventory import KEY
    from test_standing_queue import setup
else:
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_inventory import KEY
    from tests.unit.test_standing_queue import setup


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "claim",
        "first",
        "skip",
        "twice",
        "denied",
        "peer",
        "intent",
        "view",
        "bool",
        "copy",
    ],
)
def test_opening_requires_one_fresh_approval_before_each_send(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    setup(r)
    intent, view = r.intent, r.shared.loop.view
    link = MagicMock()
    monkeypatch.setattr(
        "tools.standing_render.HTTPSConnection", MagicMock(return_value=link)
    )

    def response() -> MagicMock:
        reply = MagicMock()
        body = reply.__enter__.return_value
        body.status = 200
        body.getheader.side_effect = {"Content-Type": "application/json"}.get
        body.read.return_value = r.get(link.request.call_args.args[1])
        return reply

    link.getresponse.side_effect = response
    grant = MagicMock(return_value=True)
    handoff = 1 if fault == "first" else 2

    def active(*_: object) -> bool:
        if fault == "claim" and not link.connect.call_count:
            return True  # Skipped the paired check before claiming.
        # An earlier successful check cannot cover a broken TLS handoff.
        if link.connect.call_count != handoff or link.request.call_count == handoff:
            return authority(intent, view)
        if fault in ("first", "skip"):
            return True
        if fault == "twice":
            authority(intent, view)
        grant.return_value = fault != "denied"
        check = replace(authority) if fault == "peer" else authority
        item = replace(intent, ordinal=2) if fault == "intent" else intent
        prior = view.model_copy(update={"stopped": True}) if fault == "view" else view
        if fault == "bool":
            item = replace(intent, ordinal=True)
        if fault == "copy":
            prior = view.model_copy(update={"withdrawn": 0})
        check(item, prior)
        # A true return alone cannot establish the required matching call.
        return True

    plan = replace(r.plan, active=active, turn_clock=lambda: r.clock)
    authority = OpeningAuthority(plan, view, grant)
    reader = Reader(plan, KEY, lambda p: p is plan, lambda: r.clock)
    control = Controller(r.monitor, reader, authority)
    try:
        if fault == "ok":
            work = control.prepare(
                intent, lambda cut: replace(r.compose(cut), parent=intent.parent)
            )
            assert work.parent == intent.parent and link.request.call_count == 2
            # One paired claim, two independent sends and completion.
            assert grant.call_count == 4
        else:
            with pytest.raises(Unobserved):
                control.prepare(intent, r.compose)
            if fault == "claim":
                assert not link.connect.called and not link.request.called
                assert not (plan.directory / "1.start").exists()
            else:
                assert link.connect.call_count == handoff
                assert link.request.call_count == handoff - 1
            assert not (plan.directory / "1.done").exists()
    finally:
        reader.close()


def test_exception_discards_approval_and_releases_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = Rig(monkeypatch, tmp_path)
    intent, view = r.intent, r.shared.loop.view
    key = intent.key(r.monitor.watch.binding)
    action = MagicMock(side_effect=[RuntimeError(), True, True])

    def active(*_: object) -> bool:
        if action.call_count != 1:
            authority(intent, view)
        return action() is True

    plan = replace(r.plan, active=active)
    authority = OpeningAuthority(plan, view, lambda *_: True)
    reader = Reader(plan, KEY, lambda p: p is plan, lambda: r.clock)
    control = Controller(r.monitor, reader, authority)
    try:
        # The internal path now reports the rejection to the controller.
        with pytest.raises(Unobserved):
            control._before(intent, view, key)  # Exception after approval.
        with pytest.raises(Unobserved):
            control._before(intent, view, key)  # Missing new approval.
        assert control._before(intent, view, key)  # Independent new approval.
        assert action.call_count == 3
    finally:
        reader.close()
