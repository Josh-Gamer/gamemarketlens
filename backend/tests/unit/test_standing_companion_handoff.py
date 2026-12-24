"""Isolated, single-use intake from the original login to the receiving product."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.api import bff_product_channel as product
from game_market_intel.api import bff_provider_window as windows
from game_market_intel.api import bff_standing_exchange as exchange
from game_market_intel.api import bff_standing_lanes as lanes
from game_market_intel.api import bff_standing_wait as wait
from game_market_intel.api.bff_lookup_host import Host
from game_market_intel.api.bff_standing_selection import Selection
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.operator_recovery_catalog import (
    CONTRACT as OPERATOR_RECOVERY,
)
from game_market_intel.storage.postgresql.registered_recovery_catalog import (
    CONTRACT,
)
from game_market_intel.storage.postgresql.seal_recovery_catalog import (
    CONTRACT as SEAL_RECOVERY,
)
from game_market_intel.storage.postgresql.standing_extension_catalog import (
    CONTRACT as EXTENDED,
)

if TYPE_CHECKING:
    from test_standing_bound import _discovery
    from test_standing_name_adapter import Harness
    from test_standing_products import _read
else:
    from tests.unit.test_standing_bound import _discovery
    from tests.unit.test_standing_name_adapter import Harness
    from tests.unit.test_standing_products import _read


_DRAW_CASES = (
    "ok",
    "before-submit",
    "no-receiver",
    "unguarded",
    "late",
    "claim-limit",
    "capture-limit",
    "wrong-session",
    "wrong-controller",
    "lost-draw",
    "unsettled",
    "lost-lease",
    "second-draw",
)
_RECEIPT_CASES = (
    "withdraw-after",
    "login",
    "elapsed",
    "withdraw-before",
    "ack",
    "revoked-at-commit",
)


@pytest.mark.parametrize(
    ("lane", "fault"),
    [(lane, mode) for lane in ("identity", "prepared") for mode in _DRAW_CASES]
    + [("identity", mode) for mode in _RECEIPT_CASES],
)
@pytest.mark.parametrize(
    "catalog", [CONTRACT, EXTENDED, OPERATOR_RECOVERY, SEAL_RECOVERY]
)
def test_task_handoff(
    monkeypatch: pytest.MonkeyPatch, lane: lanes.Lane, fault: str, catalog: str
) -> None:
    h = Harness(monkeypatch, image=lane == "prepared")
    proof = h.proof
    now = Mock()
    now.now.side_effect = lambda *_: h.now
    monkeypatch.setattr(lanes, "datetime", now)
    monkeypatch.setattr(windows, "datetime", now)
    clock = Mock(return_value=1.0)
    monkeypatch.setattr(wait, "monotonic", clock)
    monkeypatch.setattr(lanes, "monotonic", clock)
    current = Mock(return_value=fault != "before-submit")
    sink = None if fault == "no-receiver" else Mock()
    source = replace(
        _discovery(h, catalog),
        companion_current=current,
        companion_intake=True,
        selection_result=sink,
        preview_delivery=sink,
    )
    query = _read(h, lane)
    row = json.loads(h.raw)
    row.update(lane=lane, purpose=lanes.LANES[lane], intent=query.rights)
    tasks, draws = MagicMock(), MagicMock()
    for code, session in ((exchange, tasks), (product, draws)):
        monkeypatch.setattr(code, "Session", session)
        monkeypatch.setattr(code, "bind_transaction_authorization", h.bind)
    orders = tasks.return_value.__enter__.return_value
    orders.scalar.side_effect = (5, True)
    db = draws.return_value.__enter__.return_value

    def consumed(*args: object) -> str:
        if fault == "capture-limit":
            clock.return_value = 157.0
        return json.dumps(row)

    db.scalar.side_effect = consumed
    if fault == "lost-draw":
        db.begin.return_value.__exit__.side_effect = TimeoutError("synthetic")

    def offer(job: exchange.Job, remaining: Callable[[], float]) -> wait.Handoff:
        assert remaining() > 24
        submitted = job.submit()
        if fault == "late":
            clock.return_value = 181.0
        return wait.Handoff(submitted)

    monkeypatch.setattr(wait, "await_offer", offer)
    worker = Mock()

    def run(*args: object, output: list[object], **kwargs: object) -> None:
        worker()
        if fault == "unsettled":
            raise Unconfirmed()
        output.append(())
        if fault == "lost-lease":
            current.return_value = False

    monkeypatch.setattr(Host, "run", run)

    def start() -> wait.Handoff:
        return wait.stage_companion(
            source, query, proof.session, lambda: 180.0, lambda: True
        )

    with authorization_scope(proof):
        if fault in ("before-submit", "late", "no-receiver"):
            with pytest.raises(Unconfirmed):
                start()
            assert orders.scalar.call_count == int(fault == "late")
            draws.assert_not_called()
            return
        note = start()
        if fault == "claim-limit":
            clock.return_value = 157.0
        route = replace(source) if fault == "wrong-controller" else source
        login = uuid4() if fault == "wrong-session" else proof.session

        def run_draw() -> None:
            route.read(
                query,
                login,
                lambda _: True,
                retain=Mock(),
                consume=Mock(return_value=True) if lane == "prepared" else None,
                companion_task=note,
            )

        with pytest.raises(Unconfirmed):
            route.read(query, login, lambda _: True, retain=Mock())
        draws.assert_not_called()
        passed = fault in ("ok", "second-draw", "unguarded", *_RECEIPT_CASES)
        if passed:
            run_draw()
            assert note.observation is not None and note._lease is not None
            if fault == "second-draw":
                with pytest.raises(Unconfirmed):
                    run_draw()
        else:
            with pytest.raises(Unconfirmed):
                run_draw()
            assert note._lease is None
            with pytest.raises(Unconfirmed):
                note.deliver(Mock(spec=Selection), lambda: True)
        assert db.scalar.call_count == int(
            fault not in ("wrong-controller", "wrong-session", "claim-limit")
        )
        if fault == "capture-limit":
            assert db.begin.return_value.__exit__.call_args.args[0] is Unconfirmed
        assert worker.call_count == int(passed or fault in ("unsettled", "lost-lease"))
        assert orders.scalar.call_count == 1
        if fault == "unguarded":
            assert note.observation is not None
            projected = Mock(return_value=digest("projection"))
            monkeypatch.setattr(exchange.Submitted, "_digest", projected)
            with pytest.raises(Unconfirmed):
                note.task.receive(note.observation, Mock(spec=Selection))
            projected.assert_not_called()
            assert orders.scalar.call_count == 1
            return
        if lane != "identity" or not passed or fault == "second-draw":
            return
        result = Selection(
            query.parent,
            query.game,
            query.key,
            digest("projection"),
            1,
            digest("scope"),
            h.now,
            query.until,
            4,
        )
        # The completion endpoint rebinds an equivalent login on its own worker.
        h.proof = (
            replace(proof, session=uuid4()) if fault == "login" else replace(proof)
        )
        if fault == "elapsed":
            clock.return_value = 181.0
        if fault == "ack":
            orders.begin.return_value.__exit__.side_effect = TimeoutError("synthetic")
        if fault == "revoked-at-commit":

            def revoke(*args: object) -> bool:
                current.return_value = False
                return False

            orders.begin.return_value.__exit__.side_effect = revoke
        authorized = Mock(return_value=fault != "withdraw-before")
        if fault == "withdraw-after":
            authorized.side_effect = (True, False)
        with authorization_scope(h.proof):
            if fault == "ok":
                note.deliver(result, authorized)
            else:
                with pytest.raises(Unconfirmed):
                    note.deliver(result, authorized)
            with pytest.raises(Unconfirmed):
                note.deliver(result, lambda: True)
        received = fault in ("ok", "withdraw-after", "ack", "revoked-at-commit")
        assert orders.scalar.call_count == 1 + int(received)
        if received:
            assert orders.scalar.call_args.args[1]["observation"] == note.observation
        if fault == "withdraw-after":
            assert orders.begin.return_value.__exit__.call_args.args[0] is Unconfirmed
