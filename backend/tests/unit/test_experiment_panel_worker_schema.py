"""SC170 and SC171 synthetic listener admission before the first checkpoint.

No PostgreSQL or provider. The queue/commit adapters and legacy read projections
are synthetic. The panel, inherited cell, journal, Worker pickup, requests,
schema checks, observer and independent exposure arithmetic are real.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4, uuid5

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    UNIT,
    PanelExposure,
    UnresolvedChoice,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.services import experiment_panel_admission as admission
from game_market_intel.services import experiment_panel_preflight as preflight
from game_market_intel.services.experiment_control import View
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_panel_runtime import PanelGrant
from game_market_intel.services.experiment_review import ReviewCall
from game_market_intel.services.experiment_successor import Successor
from game_market_intel.services.experiment_timing import monitor
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    import test_experiment_panel_launch as launch
    import test_experiment_panel_queue as queue
    import test_experiment_panel_risk as risk
    from test_experiment_panel_cell import _history
    from test_experiment_panel_inline import _PRIVATE
    from test_experiment_panel_projection import Projection
    from test_experiment_panel_runtime import _elapsed, _with_receipt
    from test_experiment_panel_schema_diagnostics import _break_packet, _candidate
    from test_experiment_progress import POLICY
else:
    from tests.unit import test_experiment_panel_launch as launch
    from tests.unit import test_experiment_panel_queue as queue
    from tests.unit import test_experiment_panel_risk as risk
    from tests.unit.test_experiment_panel_cell import _history
    from tests.unit.test_experiment_panel_inline import _PRIVATE
    from tests.unit.test_experiment_panel_projection import Projection
    from tests.unit.test_experiment_panel_runtime import _elapsed, _with_receipt
    from tests.unit.test_experiment_panel_schema_diagnostics import (
        _break_packet,
        _candidate,
    )
    from tests.unit.test_experiment_progress import POLICY


@pytest.fixture(scope="module", params=("inline", "blocks"))
def frozen_pair(request: pytest.FixtureRequest) -> tuple[Projection, CitedPanel]:
    blocks = request.param == "blocks"
    first = probe._original(uuid4(), uuid4())
    old = probe._projection(
        first, uuid4(), first.batch.closes + timedelta(hours=1), ORDERED
    ).build()
    plan = probe._projection(
        first, uuid4(), old.batch.closes + timedelta(hours=1), CHOICE
    )
    panel = replace(
        plan.build(),
        execution=digest("synthetic SC171" if blocks else "synthetic SC170"),
        inline=not blocks,
        blocks=blocks,
    )
    records = probe.ordered_rows(old, uuid4(), history="b" * 64)
    history, frames = _history(old, records)
    cell = verify_cell(old, panel, history, frames, POLICY)
    assert len(cell.references) == 3
    return plan, replace(panel, inherited=cell)


def _listener(
    mp: pytest.MonkeyPatch, plan: Projection, panel: CitedPanel
) -> launch._Launch:
    """Reuse the durable adapter with this exact synthetic ticket and grant."""
    now = panel.opened + timedelta(seconds=10)
    for module in (queue, launch):
        mp.setattr(module, "NOW", now)
        mp.setattr(module, "BOUND", panel.key)
    mp.setattr(queue, "registration", lambda at: plan.registration)

    version = "independent-panel-v6d" if panel.blocks else "independent-panel-v6c"

    def authorized(g: PanelGrant) -> PanelGrant:
        return _with_receipt(
            g.model_copy(
                update=dict(
                    version=version,
                    execution=panel.execution,
                    projection=plan.pin,
                    lanes=plan.lanes,
                )
            )
        )

    mp.setattr(launch, "_with_receipt", authorized)
    run = launch._Launch(mp)
    grant = run.runtime.grant
    assert grant.inline is panel.inline and grant.blocks is panel.blocks
    assert grant.seal == plan.registration.seal
    assert grant.accepts_profile(replacement=False, execution=True)
    assert run.part.ticket.opens == panel.opened
    assert run.part.ticket.binding == panel.key
    refs = tuple(Mock(ticket=t, head=t.binding) for t in markers(plan.registration))
    run.snap.slices = (*refs, run.part)
    run.state.prior.head = refs[0].head
    run.view = View.following(run.state, grant.seal)
    run.row["cursor"] = run.view.cursor
    run.command = run.command.model_copy(update={"expected": run.view.cursor})
    assert run.view == View.initial_panel(run.lane, run.snap)

    # Synthetic calibration only at the projection and journal boundary.
    # Keep the existing launch fixture's session guard and durable queue checks.
    base = run.job.bridge
    reader = replace(
        base, policy=POLICY, approval=replace(base.approval, reviewers=panel.reviewers)
    )
    study = Mock(bridge=reader, panel=grant, roster=run.lane.study.roster)
    link = plan.registration.continuation
    assert link is not None
    run.lane.review.order.key = link.allocation
    lane = Successor(study, Mock(), Mock(), run.lane.review)
    stamp = Mock(heads=plan.heads, signatures=plan.signatures, withdrawn=plan.withdrawn)
    mp.setattr(admission, "independent", Mock())
    mp.setattr(admission, "_read", Mock(return_value=()))
    mp.setattr(admission, "_fingerprint", Mock(return_value=digest("fixture")))
    mp.setattr(admission, "verify_history", Mock())
    mp.setattr(
        admission,
        "_history",
        Mock(return_value=(stamp, Mock(), Mock(), plan.previous)),
    )
    mp.setattr(admission, "Confirmations", Mock())

    def inherited(_previous: object, rebuilt: CitedPanel, *_: object) -> CitedPanel:
        assert rebuilt.inline is panel.inline and rebuilt.blocks is panel.blocks
        assert rebuilt.execution == panel.execution
        assert rebuilt.key == panel.key and rebuilt.inherited is None
        return replace(rebuilt, inherited=panel.inherited)

    mp.setattr(admission, "inherit", inherited)

    def position() -> object:
        # The request and rejection must come from Successor.position ->
        # Round.read -> advance -> check_remaining, never a scripted exception.
        actual = lane.position()
        vote = actual.vote
        assert vote is not None and isinstance(vote.step, Checkpoint)
        assert vote.phase(run.snap) == "advance"
        assert vote.step.kind == "panel" and vote.step.proof == panel.key
        assert vote.journal.ticket == run.part.ticket and not vote.journal.checkpoints
        run.vote.step = vote.step
        run.vote.journal = run.state.journal = vote.journal
        run.vote.panel = run.gate.panel = vote.panel
        return run.state

    run.lane.position.side_effect = position
    return run


def _books(run: launch._Launch) -> Callable[[int], PanelExposure]:
    # Separate synthetic historical principal/dates. Bind its audit to the
    # listener ticket, panel key and observed records, not to a hardcoded pass.
    order, original, source = risk.inline_case()
    count = 3
    if run.runtime.grant.blocks:
        pending = UnresolvedChoice(
            study=order.rules.study,
            ticket=original.ticket,
            operation=uuid5(original.ticket, "blind-v1/4"),
            seal=digest("inline registration"),
            pin=digest("inline fourth"),
            request=digest("inline request"),
            decision=digest("inline withdrawal"),
            binding=original.binding,
            held=UNIT,
            checked=original.opens + timedelta(seconds=20),
            closed=original.opens + timedelta(minutes=1),
        )
        source = source.model_copy(update=dict(prior_inline=pending))
        order = order.model_copy(
            update=dict(
                rules=order.rules.model_copy(update=dict(study=uuid4())),
                approval=digest("blocks registration"),
                opens=original.opens + timedelta(minutes=2),
            )
        )
        original = risk.ticket(order)
        count = 4
    target = original.model_copy(
        update=dict(ticket=run.part.ticket.ticket, binding=run.part.ticket.binding)
    )
    research = 137_718_320
    history = source.model_copy(
        update=dict(research_paid=research, exposure=research + UNIT)
    )
    assert history.prior_choice and history.prior_launch
    operations = (risk.HOLD.operation, *(entry.operation for entry in history.contacts))
    assert len(set(operations)) == len(operations) == count
    paid = research + 97_273_170
    yesterday = history.checks[-1].checked.date()
    today = target.opens.date()
    assert yesterday < today and {c.checked.date() for c in history.contacts} == {today}
    for day, past in ((yesterday, count - 1), (today, 1)):
        balances = risk.books(count * UNIT, paid, past=past * UNIT)
        assert history.covered(balances, day, paid, reserved=False)
        a, s, d = balances
        x, y, z = risk.books((count - 1) * UNIT, paid, past=past * UNIT)
        for wrong in ((x, s, d), (a, y, d), (a, s, z)):
            assert not history.covered(wrong, day, paid, reserved=False)

    def read(held: int = count * UNIT) -> PanelExposure:
        return risk.audit(
            *run.part.records,
            order=order,
            target=target,
            binding=target.binding,
            history=history,
            protocol=CHOICE,
            gates=risk.checks(target, (), paid, held=held),
        )

    assert read() == PanelExposure(count * UNIT, research, 97_273_170, 53 + count, 33)
    for wrong_hold in (count - 1, count + 1):
        with pytest.raises(ValueError):
            read(wrong_hold * UNIT)
    return read


@pytest.mark.parametrize(
    ("generation", "fault", "boundary"),
    [
        (0, "schema_reference", 1),
        (0, "schema_reference", 65),
        (1, "schema_expansion", 66),
        (1, "sink", 2),
        (0, "ok", 66),
        (1, "ok", 66),
    ],
)
def test_precheckpoint_validation_through_listener(
    monkeypatch: pytest.MonkeyPatch,
    frozen_pair: tuple[Projection, CitedPanel],
    generation: int,
    fault: str,
    boundary: int,
) -> None:
    plan, panel = frozen_pair
    run = _listener(monkeypatch, plan, panel)
    job = run.job
    audit = _books(run)
    held = (4 if panel.blocks else 3) * UNIT
    baseline = audit(held)
    assert run.submit() == "recovering"
    assert run.methods == ["panel_launch"]
    run.lane.position.assert_not_called()
    if generation:
        # Emulate a committed, now abandoned first lease, without a checkpoint.
        run.row.update(
            generation=1,
            occupied_until=(job.clock() + timedelta(seconds=60)).isoformat(),
        )
    fresh = replace(run.runtime)
    fresh._started = True
    waits = _elapsed(job, fresh, monkeypatch)
    observed: list[str] = []
    failed: list[Exception] = []
    lost: list[str] = []
    secrets = {
        _PRIVATE,
        panel.key,
        fresh.grant.seal,
        run.view.cursor,
        str(job.proof.owner),
        str(job.queue.ticket),
        str(job.proof.session),
    }

    def sink(line: str) -> None:
        if fault == "sink" and json.loads(line)["event"] == "study_failure":
            lost.append(line)
            raise RuntimeError(_PRIVATE)
        observed.append(line)

    observer = BffResearchObservation(sink)
    fresh._observe = observer.study_worker

    def on_failure(error: Exception) -> None:
        failed.append(error)
        observer.study_failure(error)

    reads: list[str] = []

    def read() -> object:
        assert len(reads) < 9
        query = str(job.conn.execute.call_args.args[0])
        if "study_panel_launch_wake" in query:
            assert not run.accepted
            reads.append("intent")
            return dict(run.row)
        assert "study_panel_wake" in query
        if not run.accepted:
            reads.append("empty")
            return None
        reads.append("accepted")
        # The last independent wake decodes the accepted row. Stop this test
        # before entering an actual review, even for the positive controls.
        fresh.close()
        return {
            **job.row,
            "accepted": job.clock().isoformat(),
            "occupied_until": run.row["occupied_until"],
        }

    job.scalar.side_effect = read
    client = Mock()
    paid = Mock(side_effect=AssertionError("Unexpected paid execution"))
    monkeypatch.setattr(fresh, "_run", paid)
    original = ReviewCall.envelope
    orientations: list[str] = []
    checked = Mock(wraps=preflight.check_remaining)
    monkeypatch.setattr(preflight, "check_remaining", checked)

    def intercept(call: ReviewCall) -> Row:
        envelope = original(call)
        assert checked.call_count == 1
        assert call.ask.inline is panel.inline and call.ask.blocks is panel.blocks
        assert run.methods == ["panel_launch"] and not run.part.entries
        n = _candidate(call, job.queue.ticket, orientations)
        op = call.binding.operation_id
        secrets.update({call.ask.packet.code, call.binding.request_sha256, str(op)})
        if n < boundary or fault == "ok":
            return envelope
        assert n == boundary
        _break_packet(envelope, fault)
        return envelope

    monkeypatch.setattr(ReviewCall, "envelope", intercept)
    reference = str(uuid4())
    with monitor(observer.study_timing, request_id=reference):
        fresh._listen(job.engine, run.bind, client, None, on_failure)
    assert current_authorization() is None
    checked.assert_called_once()
    actual, ticket, policy = checked.call_args.args
    assert actual.key == panel.key
    assert actual.inline is panel.inline and actual.blocks is panel.blocks
    assert actual.inherited == panel.inherited
    assert ticket == run.part.ticket.ticket and policy is POLICY
    assert len(orientations) == boundary
    assert waits == ([60.0] if generation else [])
    assert reads == ["empty", "intent"] * (1 + generation) + [
        "accepted" if fault == "ok" else "empty"
    ]
    assert not client.mock_calls and not paid.mock_calls
    assert not run.part.records and not run.snap.events
    job.committed.assert_not_called()
    assert audit(held) == baseline
    assert run.methods.count("panel_launch") == 1
    assert set(run.methods) <= {
        "panel_launch",
        "panel_pending",
        "panel_launch_claim",
        "authorized",
        "checkpoint",
        "panel_status",
        "panel_accept",
    }
    lines = observed + lost
    wire = "".join(lines)
    assert all(secret not in wire for secret in secrets)
    rows = [json.loads(line) for line in lines]
    assert all(r["request_id"] == reference for r in rows)
    (summary,) = [r for r in rows if r["event"] == "study_request"]
    assert summary["action"] == "worker" and summary["response_status"] is None
    assert "schema_rule" not in summary
    diagnostics = [r for r in rows if r["event"] == "study_failure"]
    if fault == "ok":
        assert not diagnostics and not failed and not lost
        assert summary["first_stop"] is None and summary["first_reason"] is None
        assert run.claims == [generation] and run.accepted
        assert run.methods.count("checkpoint") == run.methods.count("panel_accept") == 1
        assert len(run.part.entries) == 1 and run.part.entries[0].kind == "panel"
        assert not fresh._attention.is_set()
        return

    assert run.methods == ["panel_launch"]
    assert not run.claims and not run.part.entries and not run.accepted
    assert run.row["generation"] == generation and fresh._attention.is_set()
    (first_error,) = failed
    assert type(first_error) is preflight.PanelSchemaError
    expected = "schema_reference" if fault == "sink" else fault
    assert first_error.code == expected
    assert summary["first_stop"] == "worker"
    assert summary["first_reason"] == "structure"
    assert summary["last_ok"] == "inheritance"
    assert diagnostics and bool(lost) is (fault == "sink")
    if fault == "sink":
        assert all(json.loads(line)["event"] != "study_failure" for line in observed)
    for diagnostic in diagnostics:
        assert diagnostic["reason"] == "structure"
        assert diagnostic["schema_rule"] == expected
