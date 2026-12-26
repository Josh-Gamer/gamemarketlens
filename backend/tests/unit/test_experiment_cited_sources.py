"""Exercise the SC137 startup plan and its per-command independent decisions."""

from dataclasses import replace
from datetime import datetime, timedelta
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import DBAPIError
from test_experiment_native_strategy import review
from test_experiment_reference_reader import setup_reader
from test_itad_history import REQUEST, USE
from test_native_collection import subject

from game_market_intel.api.bff_study_host import Channels, _cited
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services.experiment_bridge import Lease, Worker
from game_market_intel.services.experiment_cited_sources import CitedSources
from game_market_intel.services.experiment_deployment import (
    CitedPlan,
    Enrollment,
    Study,
)
from game_market_intel.services.experiment_native import STEAM
from game_market_intel.services.experiment_native_request import Selection
from game_market_intel.services.experiment_native_strategy import Reference
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_reference_reader import Reader
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.sources.itad_projection import ItadBinding


def prepared(monkeypatch: pytest.MonkeyPatch) -> tuple[Reader, CitedPlan, MagicMock]:
    chosen: list[Selection] = []

    def select(sources: SourceReview, at: datetime) -> str:
        one = sources.live[0]
        s = review(one.plan, one.generated, at)
        chosen.append(s)
        return s.directory.key

    reader, sql, _ = setup_reader(monkeypatch, select=select)
    reg = reader.bridge.registration
    at = reader.archive.prefix.generated
    order = reg.order
    (selection,) = chosen
    (picked,) = selection.directory.entries
    scope = subject(picked.name, picked.steam, STEAM)
    scope = scope.model_copy(
        update={
            "use_versions": tuple(
                u.model_copy(
                    update={"retention_until": order.closes + timedelta(days=2)}
                )
                for u in scope.use_versions
            )
        }
    )
    req = REQUEST.model_copy(
        update=dict(
            binding=ItadBinding(
                igdb_id=1234,
                steam_app_id=reg.targets[0].steam,
                itad_id=REQUEST.binding.itad_id,
                selection_revision=1,
            ),
            window_end=at,
            window_start=at - timedelta(days=365),
        )
    )
    use = USE.model_copy(
        update=dict(
            request_sha256=req.sha256,
            model_metrics=True,
            expires_at=order.closes + timedelta(hours=2),
            retention_until=order.closes + timedelta(days=2),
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
            expires_at=order.closes + timedelta(hours=1),
            synthetic=True,
        )
        for u in scope.use_versions
    )
    plan = CitedPlan(
        version="cited-source-plan-v1",
        archive=reader.archive,
        selection=selection,
        history=req,
        use=use,
        scopes=(scope,),
        grants=(Reference(uuid4(), uuid4(), uuid4(), uuid4()),),
        terms=terms,
    )
    parsed = CitedPlan.model_validate_json(plan.model_dump_json())
    assert parsed == plan
    return reader, parsed, sql


def test_bound_channels_and_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    reader, data, sql = prepared(monkeypatch)
    b = reader.bridge
    assert isinstance(b, MagicMock)
    reg = b.registration
    route = data.route(reg, reader.sources)
    for wrong in (
        data.model_copy(update={"grants": ()}),
        data.model_copy(
            update={"archive": data.archive.model_copy(update={"carry": "b" * 64})}
        ),
        data.model_copy(update={"history": REQUEST}),
    ):
        with pytest.raises(PermissionError):
            wrong.route(reg, reader.sources)
    entry = Enrollment.freeze(reg, reader.sources)
    connect = _cited(entry, data)
    study = Mock(spec=Study, bridge=b, panel=Study.panel)
    bound = connect.channels(study)
    again = connect.channels(study)
    assert isinstance(bound, Channels) and isinstance(again, Channels)
    assert bound.inventory is not again.inventory
    assert bound.gate.expected == again.gate.expected
    assert sql.reference.call_count == 2
    channel = bound.custody
    assert isinstance(channel, CitedSources)
    pin = channel.expected
    assert channel.original(pin) == data.archive.original
    with pytest.raises(PermissionError):
        channel.original(pin.model_copy(update={"owner": uuid4()}))
    sql.cited.assert_not_called()
    sql.apply.assert_not_called()
    # Only a confirmed missing prefix on a pristine issued ticket can
    # return to the blocked enrollment read. No lease or new entry follows.
    error = Mock(sqlstate="P0002")
    sql.reference.side_effect = DBAPIError(None, None, error)
    assert connect.channels(study) is None
    error.sqlstate = "08006"
    with pytest.raises(DBAPIError):
        connect.channels(study)
    sql.reference.side_effect = None
    changed = dict(sql.reference.return_value)
    changed["head"] = "a" * 64
    sql.reference.return_value = changed
    with pytest.raises(PermissionError):
        connect.channels(study)

    b.custody, b.reference_gate = channel, bound.gate
    task = b.snapshot().slices[0].ticket
    now = b.clock()
    root = "2" * 64
    lease = Lease(permit=uuid4(), fence=1, until=now + timedelta(seconds=20), head=root)
    w = Worker(b, task, uuid4(), lease)
    state = Mock(until=lease.until)
    state.journal.ticket = task
    state.journal.head = root
    state.journal.checkpoints = (Mock(head=root),)
    state.evidence.observed = pin
    state.evidence.sources = reader.sources
    state.evidence.current.directory = data.selection.directory.key
    state.evidence.current.cutoff = data.history.window_end
    state.evidence.current.prior.now = now
    state.paid.report.descriptor.scope = data.scopes[0]
    state.paid.report.report.source_records = tuple(Mock(stream=s) for s in STEAM)
    state.paid.root.collection.run = pin.origin
    b.apply.return_value = None
    materials = channel.materials
    first, second = data.terms
    (grant,) = data.grants
    for invalid in (
        replace(materials, terms=(first,)),
        replace(materials, terms=(*data.terms, first)),
        replace(materials, terms=(first, second.model_copy(update={"storage": False}))),
        replace(
            materials,
            terms=(first, second.model_copy(update={"expires_at": reg.order.closes})),
        ),
        replace(materials, grants=(replace(grant, run=pin.origin),)),
        replace(
            materials, grants=(replace(grant, run=reader.sources.live[0].plan.run),)
        ),
        replace(materials, grants=(replace(grant, reviews=UUID(int=0)),)),
    ):
        bad = replace(channel, materials=invalid)
        b.custody = bad
        with pytest.raises((ValueError, PermissionError)):
            bad.plan(w, state)
    b.apply.assert_not_called()
    b.custody = channel
    assert channel.current(w, root, route, 53, data.scopes[0].sha256)
    one, two = data.scopes[0].use_versions
    wrong_scope = data.scopes[0].model_copy(
        update={"use_versions": (one, two.model_copy(update={"version": "other"}))}
    )
    assert not channel.current(w, root, route, 54, wrong_scope.sha256)
    assert channel.plan(w, state) == channel.materials.plan
    waiting = Witness(
        prior=root,
        checked=now,
        proposed=now,
        approved=None,
        scope="1" * 64,
        receipt="2" * 64,
        review="3" * 64,
        proof="4" * 64,
        inventory="5" * 64,
    )
    b.apply.return_value = waiting.model_dump(mode="json")
    assert channel.plan(w, state) == "pending"
    with pytest.raises(PermissionError):
        channel.strategy(w, state)
    b.apply.return_value = waiting.model_copy(update={"approved": now}).model_dump(
        mode="json"
    )
    assert channel.plan(w, state) == "approved"
    state.journal.head = "7" * 64
    with pytest.raises(PermissionError):
        channel.plan(w, state)
    assert not channel.current(w, root, replace(route, ticket=uuid4()), 52, pin.key)
    assert {c.args[0] for c in b.apply.call_args_list} == {"source_review"}


def test_claimed_quote_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """A service restart resolves the same historical request without a lookup."""
    from game_market_intel.services.experiment_deployment import ArchivedWindow
    from game_market_intel.services.experiment_fresh_plan import HistoryRights
    from game_market_intel.services.experiment_linked_supervisor import Plan
    from game_market_intel.sources.itad_history_contract import HistoryRequest

    reader, data, sql = prepared(monkeypatch)
    b = reader.bridge
    assert isinstance(b, MagicMock)
    reg = b.registration
    archived = data.archive
    prefix = archived.prefix
    target = data.history
    assert isinstance(target, HistoryRequest)
    assert isinstance(target.binding, ItadBinding)
    use = HistoryRights.model_validate(
        data.use.model_dump(exclude={"version", "request_sha256"})
    )
    window = ArchivedWindow(archive=archived.key, window_end=prefix.generated)
    new = data.model_copy(
        update={"version": "cited-archive-plan-v2", "history": window, "use": use}
    )
    restored = CitedPlan.model_validate_json(new.model_dump_json())
    assert restored == new
    unresolved = restored.route(reg, reader.sources)
    assert unresolved.quote is None and unresolved.history_request is None
    for updates in (
        dict(version=data.version),
        dict(use=data.use),
        dict(history=target),
        dict(history=window.model_copy(update={"archive": "d" * 64})),
        dict(history=window.model_copy(update={"window_end": reg.order.opens})),
    ):
        with pytest.raises(PermissionError):
            restored.model_copy(update=updates).route(reg, reader.sources)
    entry = Enrollment.freeze(reg, reader.sources)
    study = Mock(spec=Study, bridge=b, panel=Study.panel)
    task = b.snapshot().slices[0].ticket
    now = b.clock()
    head = "2" * 64
    lease = Lease(permit=uuid4(), fence=1, until=now + timedelta(seconds=25), head=head)
    worker = Worker(b, task, uuid4(), lease)
    state = Mock(until=lease.until)
    state.journal.ticket = task
    state.journal.head = head
    state.journal.checkpoints = (Mock(head=head),)
    state.evidence.sources = reader.sources
    state.evidence.current.directory = new.selection.directory.key
    state.evidence.current.cutoff = prefix.generated
    state.evidence.current.prior.now = now
    state.destination.successor = reg
    paid = state.paid
    paid.prefix = prefix
    paid.root.key = prefix.collection
    collection = paid.root.collection
    collection.generated = prefix.generated
    collection.run = prefix.ticket
    quote = Mock(binding=target.binding)
    collection.sources = (Mock(prices=None), Mock(prices=quote))
    paid.report.pricing = quote
    paid.report.report.generated_at = prefix.generated
    paid.report.descriptor.scope = data.scopes[0]
    paid.report.report.source_records = tuple(Mock(stream=s) for s in STEAM)
    b.apply.return_value = None

    def activate(plan: CitedPlan) -> CitedSources:
        bound = _cited(entry, plan).channels(study)
        assert isinstance(bound, Channels)
        channel = bound.custody
        assert isinstance(channel, CitedSources)
        b.custody, b.reference_gate = channel, bound.gate
        state.evidence.observed = channel.expected
        return channel

    channel = activate(restored)
    actual = channel.plan(worker, state)
    assert isinstance(actual, Plan)
    assert actual.history == target and actual.use == data.use
    assert actual.route == data.route(reg, reader.sources)
    assert not channel.current(worker, head, actual.route, 52, target.sha256)
    assert channel.current(worker, head, actual.route, 52, target.sha256, state=state)
    assert not channel.current(worker, head, unresolved, 52, target.sha256, state=state)
    reopened = activate(new)
    assert reopened.plan(worker, state) == actual
    with pytest.raises(PermissionError):
        channel.plan(worker, state)
    for obj, name, bad in (
        (state, "until", now),
        (state.journal, "head", "c" * 64),
        (state.paid.root, "key", "f" * 64),
        (collection, "run", uuid4()),
        (collection, "generated", prefix.generated + timedelta(seconds=1)),
        (collection, "sources", (Mock(prices=quote), Mock(prices=quote))),
        (paid.report, "pricing", None),
        (
            quote,
            "binding",
            target.binding.model_copy(
                update={"steam_app_id": target.binding.steam_app_id + 1}
            ),
        ),
        (quote, "binding", target.binding.model_copy(update={"selection_revision": 2})),
    ):
        with monkeypatch.context() as local:
            assert getattr(obj, name) != bad, name
            local.setattr(obj, name, bad)
            with pytest.raises(PermissionError):
                reopened.plan(worker, state)
    for change in (dict(storage=False), dict(expires_at=reg.order.closes)):
        invalid = activate(
            new.model_copy(update={"use": use.model_copy(update=change)})
        )
        with pytest.raises(ValueError):
            invalid.plan(worker, state)
    b.current.side_effect = PermissionError
    with pytest.raises(PermissionError):
        reopened.plan(worker, state)
    sql.cited.assert_not_called()
    assert {c.args[0] for c in b.apply.call_args_list} == {"source_review"}


def test_pinned_startup_selects_sc137_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from hashlib import sha256

    from game_market_intel.api import bff_study_host as host
    from game_market_intel.api.bff_study_config import Deployment
    from game_market_intel.services.experiment_deployment import Manifest
    from game_market_intel.services.experiment_enrollment import Mandate

    reader, data, _ = prepared(monkeypatch)
    reg = reader.bridge.registration
    order = reg.order
    day = reg.budget.daily
    mandate = Mandate(
        version="controlled-enrollment-v1",
        owner=order.owner,
        trial=reg.trial,
        deployment=reg.deployment,
        rules=order.rules,
        seal=reg.seal,
        scope=order.key,
        decision=order.approval,
        budget=reg.budget.key,
        day=day.receipt if day else None,
        reviewers=("1" * 64, "2" * 64, "3" * 64),
    )
    manifest = Manifest(
        version="controlled-deployment-v1",
        enrollment=Enrollment.freeze(reg, reader.sources),
        mandate=mandate,
        licenses=(reader.archive.original.source.rights,),
        cited=data,
    )
    blocked = Mock(side_effect=AssertionError)
    keys = Mock()
    keys.configured.return_value = True
    keys.igdb = blocked

    def load(m: Manifest, profile: str) -> host.Host | None:
        raw = m.model_dump_json().encode()
        config = Deployment(sha256(raw).hexdigest(), raw, reg.pack(), reg.deployment)
        active_host = host.configured_host(
            config,
            profiles={profile},
            trial=reg.trial,
            factory=blocked,
            clock=reader.bridge.clock,
            keys=keys,
            client=blocked,
            continuation=None,
        )
        assert active_host is None or isinstance(active_host, host.Host)
        return active_host

    # Route selection cannot confer runtime authority or accept synthetic grants.
    assert load(manifest, host.REVIEWED_PROFILE) is None
    planned = data.model_copy(
        update={
            "use": data.use.model_copy(update={"synthetic": False}),
            "terms": tuple(
                t.model_copy(update={"synthetic": False}) for t in data.terms
            ),
        }
    )
    draft = manifest.model_copy(update={"cited": planned})
    assert load(draft, host.CITED_PROFILE) is None
    assert (
        load(draft.model_copy(update={"enrollment": None}), host.REVIEWED_PROFILE)
        is None
    )
    keys.configured.assert_not_called()
    active = load(draft, host.REVIEWED_PROFILE)
    assert active is not None and isinstance(active.continuation, host.Continuation)
    assert active.continuation.enrollment == manifest.enrollment
    assert active.resources.igdb_credentials is None
    blocked.assert_not_called()
