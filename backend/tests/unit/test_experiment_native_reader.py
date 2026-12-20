"""Use the real collector, permit gate, checkpoint reader and offline HTTP only."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_native import REQUIRED, STEAM
from game_market_intel.services.experiment_native_reader import PendingReader, Reader
from game_market_intel.services.experiment_native_request import Route, Selection
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.sources.joint_native_bindings import (
    NativePriceBinding,
)
from game_market_intel.storage.postgresql.evaluation_store import Method
from tools.verification.steam_store_fixtures import StoreFixture

if TYPE_CHECKING:
    from test_experiment_acquisition import Sources, setup
    from test_experiment_directory import sample
    from test_experiment_prefix_decision import _case, _sources
    from test_itad_history import REQUEST, USE, event
    from test_native_collection import subject
else:
    from tests.unit.test_experiment_acquisition import Sources, setup
    from tests.unit.test_experiment_directory import sample
    from tests.unit.test_experiment_prefix_decision import _case, _sources
    from tests.unit.test_itad_history import REQUEST, USE, event
    from tests.unit.test_native_collection import subject


def fixture(
    patch: pytest.MonkeyPatch, lane: int, *, clocks: list[Sources] | None = None
) -> tuple[Reader, JointScope, HistoryRequest, HistoryUse, list[int], list[str]]:
    incident, _, current = _case(patch)
    reg = current.suffix.target
    review = _sources(incident, current, reg.targets)
    run, _, source, issued = setup(patch)
    if clocks is not None:
        clocks.append(source)
    w = run.worker
    at = source.at = reg.order.opens + timedelta(seconds=4)
    stop = reg.order.closes
    clock = w.bridge.clock
    assert clock() == at
    ticket = w.ticket.model_copy(
        update={"lane": lane, "opens": reg.order.opens, "deadline": stop}
    )
    scope = replace(
        w.bridge.approval.scope,
        owner=reg.order.owner,
        study=reg.order.rules.study,
        seal=reg.seal,
    )
    bridge = replace(
        w.bridge, registration=reg, approval=replace(w.bridge.approval, scope=scope)
    )
    worker = replace(
        w,
        bridge=bridge,
        ticket=ticket,
        lease=w.lease.model_copy(update={"until": at + timedelta(seconds=60)}),
    )
    snap = review.live[lane - 1]
    plan = snap.plan
    target = plan.target
    cutoff = current.cutoff if lane == 1 else at
    request = HistoryRequest(
        binding=ItadBinding(
            igdb_id=1234,
            steam_app_id=target.steam,
            selection_revision=1,
            itad_id=REQUEST.binding.itad_id,
        )
        if lane == 1
        else NativePriceBinding(
            steam_app_id=target.steam,
            selection_revision=1,
            itad_id=REQUEST.binding.itad_id,
        ),
        window_start=cutoff - timedelta(days=365),
        window_end=cutoff,
    )
    use = USE.model_copy(
        update=dict(
            request_sha256=request.sha256,
            model_metrics=True,
            expires_at=stop + timedelta(hours=2),
            retention_until=stop + timedelta(days=2),
        )
    )
    ref = None
    if lane == 1:
        _, rules, index, screen = sample()
        rules = rules.model_copy(
            update=dict(plan=plan.key, opens=plan.opens, until=stop, cutoff=cutoff)
        )
        pick = index.entries[-1]
        index = index.model_copy(
            update=dict(entries=(pick,), rules=rules.key, captured=plan.opens)
        )
        fact = screen.assessments[0].model_copy(update=dict(as_of=cutoff, expires=stop))
        screen = screen.model_copy(
            update=dict(
                directory=index.key, cutoff=cutoff, reviewed=at, assessments=(fact,)
            )
        )
        ref = Selection(rules, index, screen, rules.key, rules.key, screen.key)
        title, app = pick.name, pick.steam
    else:
        title, app = target.title, target.steam
    fixtures = source.data
    fixtures.itad.title, fixtures.itad.app_id = title, app
    fixtures.itad.lookup["game"]["title"] = title
    fixtures.itad.info.update(title=title, appid=app)
    fixtures.store = StoreFixture(title, app + 1, app)
    wires: list[str] = []

    def mock(stream: Stream) -> httpx.MockTransport:
        assert stream in REQUIRED
        local = source.transport(stream)

        async def send(req: httpx.Request) -> httpx.Response:
            wires.append(stream)
            assert "igdb" not in req.url.host and "twitch" not in req.url.host
            if req.url.path == "/games/history/v2":
                return httpx.Response(
                    200, json=[event((cutoff - timedelta(days=3)).isoformat())]
                )
            return await local.handle_async_request(req)

        return httpx.MockTransport(send)

    resources = replace(
        run.resources,
        configured_streams=REQUIRED,
        igdb_credentials=None,
        transport_factory=mock,
    )
    run = replace(run, worker=worker, resources=resources)
    live = (review.live[0], replace(review.live[1], generated=None))
    route = Route(
        review.order,
        live,
        review.ledger,
        reg.seal,
        ticket.ticket,
        ref,
        history_request=request.sha256,
        quote=request.binding,
    )
    scoped = subject(title, app, STEAM)
    scoped = scoped.model_copy(
        update={
            "use_versions": tuple(
                u.model_copy(update={"retention_until": stop + timedelta(days=1)})
                for u in scoped.use_versions
            )
        }
    )
    return (
        Reader(run, route, lambda *args: True),
        scoped,
        request,
        use,
        issued,
        wires,
    )


def test_fresh_target_and_reopening_the_same_material(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, scope, _, _, slots, wires = fixture(monkeypatch, 2)
    pair, prices = asyncio.run(reader.root(scope))
    assert pair.store.source.stream == "steam_store" and pair.reviews.received
    assert prices.binding.steam_app_id == int(scope.research_object.canonical_source_id)
    assert slots == list(range(42, 50))
    assert wires == ["steam_store"] + ["steam_reviews"] * 4 + ["itad"] * 3
    restored = replace(reader, run=replace(reader.run))
    assert asyncio.run(restored.root(scope)) == (pair, prices)
    assert len(slots) == len(wires) == 8


def test_cited_source_only_history_and_approved_comparison(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, scope, req, use, slots, wires = fixture(monkeypatch, 1)
    history, pairs = asyncio.run(reader.comparisons(req, use, (scope,)))
    assert history.request == req and len(pairs) == 1
    assert slots == list(range(52, 58))
    assert wires == ["itad", "steam_store"] + ["steam_reviews"] * 4
    restored = replace(reader, run=replace(reader.run))
    assert asyncio.run(restored.comparisons(req, use, (scope,))) == (history, pairs)
    # A proposal awaiting endorsement has no network path. Reconstruct each
    # group on the lease and reject absent or withdrawn material.
    monkeypatch.setattr(Bridge, "current", lambda b: None)
    w = reader.worker
    pending = PendingReader(
        w, reader.route, reader.parent, w.lease.until, reader.current
    )
    assert pending.comparisons(req, use, (scope,)) == (history, pairs)
    with pytest.raises(JointStop):
        replace(pending, current=lambda *a: False).comparisons(req, use, (scope,))
    with pytest.raises(JointStop):
        replace(pending, parent="9" * 64).comparisons(req, use, (scope,))
    apply = Bridge.apply

    def incomplete(b: Bridge, method: Method, *args: object) -> object:
        assert method in ("source_read", "source_trace")
        if method == "source_read" and args[6] == 54:
            return None
        return apply(b, method, *args)

    monkeypatch.setattr(Bridge, "apply", incomplete)
    with pytest.raises(JointStop):
        pending.comparisons(req, use, (scope,))
    assert len(slots) == len(wires) == 6


@pytest.mark.parametrize(
    "fault",
    [
        "subject",
        "store_rights",
        "review_rights",
        "cutoff",
        "ticket",
        "directory",
        "withdrawn",
        "study",
        "history",
        "slot",
    ],
)
def test_wrong_authority_never_reaches_http(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    reader, scope, req, use, slots, wires = fixture(monkeypatch, 1)
    route = reader.route
    if fault == "subject":
        scope = subject("Another title", 87, STEAM)
    elif fault in ("store_rights", "review_rights"):
        versions = list(scope.use_versions)
        index = 0 if fault == "store_rights" else 1
        versions[index] = versions[index].model_copy(update={"model_text": False})
        scope = scope.model_copy(update={"use_versions": tuple(versions)})
    elif fault == "cutoff":
        req = req.model_copy(
            update={"window_end": req.window_end + timedelta(seconds=1)}
        )
        route = replace(route, history_request=req.sha256)
        use = use.model_copy(update={"request_sha256": req.sha256})
    elif fault == "ticket":
        route = replace(route, ticket=uuid4())
    elif fault == "directory":
        route = replace(route, selection=None)
    elif fault == "withdrawn":
        reader = replace(reader, current=lambda *args: False)
    elif fault == "study":
        route = replace(route, registration="a" * 64)
    elif fault == "history":
        route = replace(route, history_request=None)
    reader = replace(reader, route=route)
    with pytest.raises((ValueError, PermissionError, JointStop)):
        if fault == "slot":
            asyncio.run(reader.root(scope))
        else:
            asyncio.run(reader.comparisons(req, use, (scope,)))
    assert not wires and not slots


@pytest.mark.parametrize(
    "fault", ["expired", "no_export", "policy", "changed_scope", "deadline"]
)
def test_historical_recovery_requires_current_and_original_terms(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    reader, scope, req, use, slots, wires = fixture(monkeypatch, 1)
    asyncio.run(reader.comparisons(req, use, (scope,)))
    assert len(wires) == 6
    changes: dict[str, object] = {}
    if fault == "expired":
        changes["expires_at"] = reader.run.worker.bridge.clock()
    elif fault == "no_export":
        changes["export"] = False
    elif fault == "policy":
        changes["authorization_reference"] = "different granted use"
    elif fault == "deadline":
        changes["retention_until"] = reader.run.worker.bridge.registration.order.closes
    else:
        altered = tuple(
            u.model_copy(
                update={"retention_until": use.expires_at + timedelta(days=10)}
            )
            for u in scope.use_versions
        )
        scope = scope.model_copy(update={"use_versions": altered})
    changed = use.model_copy(update=changes)
    restarted = replace(reader, run=replace(reader.run))
    with pytest.raises((ValueError, PermissionError, JointStop)):
        asyncio.run(restarted.comparisons(req, changed, (scope,)))
    assert len(wires) == len(slots) == 6


def mapped_fixture(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Reader, JointScope, HistoryRequest, list[int], list[str]]:
    from game_market_intel.research_reports.model_recovery import (
        canonical_sha256 as pin,
    )

    engine, scope, request, _, slots, wires = fixture(monkeypatch, 2)
    p = engine.route
    binding = request.binding
    assert isinstance(binding, NativePriceBinding)
    mark = pin(binding.model_dump(mode="json"))
    before, after = p.allocation.lanes
    second = after.model_copy(update={"mapping": mark})
    order = p.allocation.model_copy(update={"lanes": (before, second)})
    live = (p.inventory[0], replace(p.inventory[1], mapping=mark))
    worker = engine.run.worker
    reg = worker.bridge.registration
    grant = reg.continuation
    assert grant is not None
    next_grant = grant.model_copy(
        update={"paths": (before.path, second.path), "allocation": order.key}
    )
    reg = reg.model_copy(update={"continuation": next_grant})
    approval = worker.bridge.approval
    approval = replace(approval, scope=replace(approval.scope, seal=reg.seal))
    worker = replace(
        worker, bridge=replace(worker.bridge, registration=reg, approval=approval)
    )
    route = replace(
        p, registration=reg.seal, inventory=live, allocation=order, mapping=binding
    )
    reader = replace(engine, run=replace(engine.run, worker=worker), route=route)
    return reader, scope, request, slots, wires


def test_mapped_quote_only_skips_lookup_and_keeps_the_same_history_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, scope, request, slots, wires = mapped_fixture(monkeypatch)
    route = reader.route
    live = route.inventory
    binding = request.binding
    pair, snap = asyncio.run(reader.root(scope))
    assert snap.binding == binding
    assert slots == [42, 43, 44, 45, 46, 50, 51]
    assert wires == ["steam_store"] + ["steam_reviews"] * 4 + ["itad"] * 2
    ready = replace(
        route, inventory=(live[0], replace(live[1], generated=pair.captured))
    )
    ready.proof(reader.run.worker, 52, "itad", history=request)
    changed = binding.model_copy(update={"itad_id": str(uuid4())})
    wrong = request.model_copy(update={"binding": changed})
    with pytest.raises(PermissionError):
        replace(ready, quote=changed, history_request=wrong.sha256).proof(
            reader.run.worker, 52, "itad", history=wrong
        )
    assert len(slots) == len(wires) == 7


@pytest.mark.parametrize(
    "field", ["model_metrics", "display", "collection", "storage", "export"]
)
def test_rights_stop_before_history(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    reader, scope, req, use, slots, wires = fixture(monkeypatch, 1)
    with pytest.raises(ValueError):
        asyncio.run(
            reader.comparisons(req, use.model_copy(update={field: False}), (scope,))
        )
    assert not slots and not wires
