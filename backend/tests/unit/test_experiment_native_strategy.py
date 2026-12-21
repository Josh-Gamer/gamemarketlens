"""Ordinary mock collectors, durable permit fixtures, independent host reads."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import shared
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services import experiment_native_root as root
from game_market_intel.services import experiment_native_strategy as strategy
from game_market_intel.services.experiment_capabilities import Plan
from game_market_intel.services.experiment_native import STEAM
from game_market_intel.services.experiment_native_capacity import Report, binding
from game_market_intel.services.experiment_native_reader import Material, Reader
from game_market_intel.services.experiment_native_request import Selection
from game_market_intel.services.experiment_permissions import Permissions
from game_market_intel.services.experiment_retained_sources import _Revalidated
from game_market_intel.sources.itad_projection import ItadSnapshot
from tools.verification.steam_store_fixtures import StoreFixture

if TYPE_CHECKING:
    from test_experiment_acquisition import Sources
    from test_experiment_custody import Consent
    from test_experiment_directory import sample
    from test_experiment_material_recovery import registered, restart
    from test_experiment_native import drive
    from test_experiment_native_reader import fixture, mapped_fixture
    from test_experiment_native_root import approve
    from test_itad_history import USE
    from test_native_collection import subject
else:
    from tests.unit.test_experiment_acquisition import Sources
    from tests.unit.test_experiment_custody import Consent
    from tests.unit.test_experiment_directory import sample
    from tests.unit.test_experiment_material_recovery import registered, restart
    from tests.unit.test_experiment_native import drive
    from tests.unit.test_experiment_native_reader import fixture, mapped_fixture
    from tests.unit.test_experiment_native_root import approve
    from tests.unit.test_itad_history import USE
    from tests.unit.test_native_collection import subject


def review(plan: Plan, cutoff: datetime | None, at: datetime) -> Selection:
    assert cutoff is not None
    _, rules, directory, decision = sample()
    rules = rules.model_copy(
        update=dict(plan=plan.key, cutoff=cutoff, opens=plan.opens, until=plan.closes)
    )
    directory = directory.model_copy(
        update=dict(
            rules=rules.key, captured=plan.opens, entries=(directory.entries[-1],)
        )
    )
    evidence = decision.assessments[0].model_copy(
        update=dict(as_of=cutoff, expires=plan.closes)
    )
    decision = decision.model_copy(
        update=dict(
            directory=directory.key, cutoff=cutoff, reviewed=at, assessments=(evidence,)
        )
    )
    return Selection(rules, directory, decision, rules.key, rules.key, decision.key)


def record(selection: Selection, trace: Trace, at: datetime) -> Report:
    s = selection
    return Report(
        s.rules,
        s.directory,
        s.review,
        s.approved_method,
        s.current_method,
        s.reviewed,
        at,
        trace,
        trace.key,
    )


def previous(reader: Reader) -> Report:
    from game_market_intel.research_reports.quality_pair.experiment_sources import (
        Attempt,
    )

    order = reader.route.allocation
    slot = order.lanes[0]
    state = reader.route.inventory[0]
    plan = state.plan
    at = plan.opens + timedelta(seconds=1)
    s = review(plan, state.generated, at)
    receipts = tuple(
        Attempt(
            call=c,
            permit=uuid4(),
            scope=binding(
                order,
                slot,
                s.directory.entries[0].steam if c.group else plan.target.steam,
                c,
                s.reviewed if c.group else None,
                cutoff=state.generated if c.stage == "history" else None,
            ),
            issued=at,
            observed=at,
            status=200,
            received=12,
            complete=True,
            cost_nano=0,
        )
        for c in slot.calls()
    )
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=plan.owner,
        study=plan.study,
        sample=plan.target.sample,
        approval=plan.approval,
        receipts=receipts,
    )
    return record(s, trace, at)


@pytest.mark.parametrize(
    "fault",
    (
        "mapped",
        "lookup",
        "replay",
        "restart",
        "history_bytes",
        "previous",
        "substituted",
        "absent",
        "wrong_id",
        "wrong_facts",
        "wrong_run",
        "wrong_scope",
        "wrong_report",
        "expired",
        "withdrawn",
    ),
)
def test_acquire_through_shared_strategy(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    clocks: list[Sources] = []
    if fault == "mapped":
        reader, scope, req, slots, wires = mapped_fixture(monkeypatch)
    else:
        reader, scope, req, _, slots, wires = fixture(monkeypatch, 2, clocks=clocks)

    old = previous(reader)
    if fault == "restart":
        reader = registered(monkeypatch, reader, old)
    issued: list[root.Grants] = []

    def remember(
        subject_scope: JointScope, pair: Material, quote: ItadSnapshot, trace: Trace
    ) -> root.Grants:
        grant = approve(subject_scope, pair, quote, trace)
        if fault == "restart":
            grant = root.TargetTerms(
                subject_scope,
                grant.scope.use_versions[-1],
                grant.manifest,
                grant.store,
                grant.reviews,
                grant.price,
            ).bind(reader.route.inventory[1].plan, quote, trace)
        issued.append(grant)
        return grant

    steam = scope
    target = asyncio.run(root.collect(reader, scope, remember))
    route = reader.route
    one, two = route.inventory
    plan = two.plan
    if fault in ("replay", "restart"):
        clocks[0].at += timedelta(seconds=2)
    now = reader.run.worker.bridge.clock()
    end = plan.closes
    original, answers = drive(
        target.root(expected=target.key, deadline=end, synthetic=True), range(1, 3)
    )
    use = USE.model_copy(
        update=dict(
            request_sha256=req.sha256,
            model_metrics=True,
            expires_at=end + timedelta(hours=2),
            retention_until=end + timedelta(days=2),
        )
    )
    terms = tuple(
        StrategySourceGrant(
            stream=u.stream,
            original_use_version=u.version,
            authorization_reference="controlled fixture",
            model_text=u.model_text,
            model_metrics=u.model_metrics,
            storage=True,
            display=True,
            export=True,
            expires_at=end + timedelta(hours=1),
            synthetic=True,
        )
        for u in target.descriptor.scope.use_versions
    )
    ref = review(plan, target.generated, now)
    app = ref.directory.entries[0]
    scope = subject(app.name, app.steam, STEAM).model_copy(
        update={"use_versions": scope.use_versions}
    )
    source = Sources()
    source.at = now
    source.data.store = StoreFixture(app.name, app.steam + 1, app.steam)
    native = reader.run.resources.transport_factory

    def factory(stream: Stream) -> httpx.MockTransport:
        if stream == "itad":
            assert native
            result = native(stream)
            assert isinstance(result, httpx.MockTransport)
            return result
        local = source.transport(stream)

        async def send(req: httpx.Request) -> httpx.Response:
            wires.append(stream)
            return await local.handle_async_request(req)

        return httpx.MockTransport(send)

    resources = replace(reader.run.resources, transport_factory=factory)
    ready = replace(
        reader,
        run=replace(reader.run, resources=resources),
        route=replace(
            route,
            selection=ref,
            inventory=(one, replace(two, generated=target.generated)),
        ),
    )
    grant = strategy.Reference(uuid4(), uuid4(), uuid4(), uuid4())
    lineage = strategy.Lineage(() if fault == "absent" else (old,), None)
    if fault in ("replay", "restart"):
        if TYPE_CHECKING:
            from test_experiment_native_replay import prepare_fresh, replay_fresh
        else:
            from tests.unit.test_experiment_native_replay import (
                prepare_fresh,
                replay_fresh,
            )
        ready, lane, log = prepare_fresh(ready, target, old)
        if fault == "restart":
            from game_market_intel.services.experiment_fresh_plan import (
                FreshPlan,
                HistoryRights,
                ScreeningBasis,
            )
            from game_market_intel.services.experiment_source_review import Witness

            fixed = issued[0]
            basis = ref.rules
            packet = FreshPlan(
                version="fresh-study-plan-v1",
                sample=target.sample,
                ticket=log.ticket.ticket,
                root=root.TargetTerms(
                    steam,
                    fixed.scope.use_versions[-1],
                    fixed.manifest,
                    fixed.store,
                    fixed.reviews,
                    fixed.price,
                ),
                screening=ScreeningBasis(
                    method=basis.method,
                    permission=basis.permission,
                    criteria=basis.criteria,
                    target_features=basis.target_features,
                    captured=ref.directory.captured,
                    entries=ref.directory.entries,
                    facts=ref.review.assessments,
                    through=end,
                ),
                history=HistoryRights.model_validate(
                    use.model_dump(exclude={"version", "request_sha256"})
                ),
                scopes=(scope,),
                grants=(grant,),
                terms=terms,
            )
            assert FreshPlan.model_validate_json(packet.model_dump_json()) == packet
            offer = packet.proposal(lane, log.ticket, target.generated)
            witness = Witness(
                **offer.model_dump(),
                inventory="b" * 64,
                proposed=target.generated,
                approved=now,
            )
            route2 = packet.comparisons(lane, log.ticket, witness, now)
            assert route2.plan.history == req and route2.plan.use == use
            for changed in (
                {"approved": None},
                {"prior": "f" * 64},
                {"proof": "a" * 64},
            ):
                with pytest.raises(PermissionError):
                    packet.comparisons(
                        lane, log.ticket, witness.model_copy(update=changed), now
                    )
            with pytest.raises(PermissionError):
                packet.model_copy(
                    update={"grants": (replace(grant, run=uuid4()),)}
                ).comparisons(lane, log.ticket, witness, now)
            assert len(wires) == len(slots) == 8
            held = route2.plan.route
            assert held.selection is not None
            ref = held.selection
            ready = replace(ready, route=held)
    if fault == "wrong_id":
        original = original.model_copy(
            update={
                "report": original.report.model_copy(
                    update={"report_id": "report-abcdef123456"}
                )
            }
        )
    if fault == "wrong_facts":
        original = original.model_copy(
            update={
                "report": original.report.model_copy(
                    update={"structured_facts": original.report.structured_facts[:-1]}
                )
            }
        )
    if fault == "wrong_run":
        target = target.model_copy(update={"run": uuid4()})

    def inspect(trace: Trace) -> strategy.Inspection:
        current = record(ref, trace, now)
        earlier = (previous(reader),) if fault == "substituted" else (old,)
        if fault == "history_bytes":
            rows = tuple(
                r.model_copy(update={"received": r.received + 1})
                if r.call.stage == "history" and r.received
                else r
                for r in trace.receipts
            )
            current = record(ref, trace.model_copy(update={"receipts": rows}), now)
        elif fault == "previous":
            return strategy.Inspection((current,), (grant,), terms, now)
        elif fault == "wrong_report":
            current = replace(current, reviewed="b" * 64)
        elif fault == "expired":
            return strategy.Inspection((old, current), (grant,), terms, end)
        return strategy.Inspection((*earlier, current), (grant,), terms, now)

    if fault == "withdrawn":
        ready = replace(ready, current=lambda *args: False)
    if fault == "wrong_scope":
        scope = subject("Different", 999, STEAM)

    def run() -> strategy.Result:
        return asyncio.run(
            strategy.collect(
                ready, target, original, req, use, (scope,), inspect, lineage=lineage
            )
        )

    if fault not in ("mapped", "lookup", "replay", "restart"):
        with pytest.raises((PermissionError, ValueError, JointStop)):
            run()
        assert (
            len(slots)
            == len(wires)
            == (
                8
                if fault
                in (
                    "withdrawn",
                    "wrong_scope",
                    "wrong_id",
                    "wrong_facts",
                    "wrong_run",
                    "absent",
                )
                else 14
            )
        )
        return
    result = run()
    tasks = 13 if fault == "mapped" else 14
    assert len(wires) == len(slots) == tasks
    assert slots[-6:] == list(range(52, 58))
    assert len(result.report.trace.receipts) == tasks
    proof = result.strategy
    assert proof.target_kind == "fresh"
    assert (
        proof.captured.base.scope.subjects[0].selection_reason
        == "Approved native Steam subject"
    )
    assert result.pin(ready, target, original) != replace(
        result, reports=(previous(reader), result.report)
    ).pin(ready, target, original)
    with pytest.raises(ValueError):
        wrong = proof.model_copy(update={"target_kind": None})
        wrong.validate_original(
            original, expected=wrong.key, deadline=end, synthetic=True
        )
    (_, common), _ = drive(
        shared(
            target,
            proof,
            (answers[0], answers[1]),
            expected_collection=target.key,
            expected_strategy=proof.key,
            deadline=end,
            synthetic=True,
        ),
        range(3, 4),
        subjects=2,
    )
    assert tuple(answers) == common[:2]
    ready = replace(ready, run=replace(ready.run))
    assert run() == result
    if fault == "replay":
        replay_fresh(ready, lane, log, result)
    if fault == "restart":
        # The old comparison is immutable. Its former use horizon cannot be
        # stretched just because the new task outlives an old grant.
        later = end + timedelta(hours=4)
        with pytest.raises(ValueError):
            proof.validate_original(
                original, expected=proof.key, deadline=later, synthetic=True
            )
        consent = Consent()
        reg = reader.run.worker.bridge.registration
        consent(reg.targets[0], reg.order)
        until = later + timedelta(minutes=1)
        profile = consent.data.policy.profile_permission
        history = consent.data.policy.history_permission
        assert profile and history
        fresh = Permissions(
            consent.rights.model_copy(update={"valid_until": until}),
            target.descriptor.scope.use_versions,
            tuple(g.model_copy(update={"expires_at": until}) for g in terms),
            profile,
            history.model_copy(update={"expires_at": until}),
        )
        retained = _Revalidated(
            **{k: getattr(proof, k) for k in type(proof).model_fields},
            pin=proof.key,
            previous_end=end,
            use_end=later,
            reviewed=later - timedelta(minutes=5),
            approved=fresh,
        )
        assert retained.model_dump_json() == proof.model_dump_json()
        retained.validate_original(
            original, expected=proof.key, deadline=later, synthetic=True
        )
        for change in (
            {"pin": "a" * 64},
            {"previous_end": later},
            {"approved": replace(fresh, grants=terms)},
            {
                "approved": replace(
                    fresh, history=history.model_copy(update={"expires_at": later})
                )
            },
        ):
            with pytest.raises((PermissionError, ValueError)):
                retained.model_copy(update=change).validate_original(
                    original, expected=proof.key, deadline=later, synthetic=True
                )
        restart(
            monkeypatch,
            reader,
            ready,
            steam,
            scope,
            target,
            original,
            issued[0],
            inspect(result.report.trace),
            result,
            old,
            lane,
            log,
        )
    assert len(wires) == len(slots) == tasks
