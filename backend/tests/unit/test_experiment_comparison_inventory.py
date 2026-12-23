"""SC152 unsigned prefix only. Synthetic evidence, closed trial, no database."""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import uuid4

import httpx
import pytest
from experiment_observer_worker import make_archive, make_scenario
from test_experiment_lookup_retry import _retry
from test_itad_history import event

from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_native import retained_history
from game_market_intel.services.experiment_native_capacity import binding
from game_market_intel.services.experiment_native_replay import FreshLane
from game_market_intel.services.experiment_projection_citation import documents
from game_market_intel.services.experiment_steps import Document, _digest, subset
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
)
from game_market_intel.sources.joint_native_bindings import NativePriceBinding
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import HttpxSteamStoreTransport
from tools.experiment_comparison_inventory import inspect_comparisons
from tools.experiment_observer_inventory import Projection
from tools.verification.steam_store_fixtures import StoreFixture

_BASE = datetime(2026, 12, 23, 7, 30, tzinfo=UTC)


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    initial = make_scenario(_BASE)
    link = initial.packet.continuation
    assert link and link.sealed
    archive = make_archive(
        initial,
        at=_BASE - timedelta(minutes=5),
        sample=uuid4(),
        retry=_retry(initial.permits[:14]),
    )
    prior = archive.original.trace
    case = initial.with_history(
        trial=initial.packet.trial,
        sealed=link.sealed,
        permits=archive.permits,
        retry=archive.retry,
        original_trace=prior,
    )
    packet, t, plan = case.packet, case.ticket, case.plan
    previous, earlier = (case.authority.expected.head,), (case.report,)
    root = replace(
        archive.original,
        packet=packet,
        ticket=t,
        plan=plan,
        sources=case.sources,
        previous=previous,
        earlier=earlier,
    )
    original = tuple((r.slot, r.content) for r in archive.rows)
    data = root.rebuild(list(documents(packet, original)))
    a, b = case.sources.live
    bound = replace(case.sources, live=(a, replace(b, generated=data.generated)))
    lane = FreshLane(packet, previous, earlier, bound, data, prior, rebound=data.key)
    approved = t.opens + timedelta(seconds=1)
    selection = plan.screening.resolve(lane, approved)
    current = data.sources[-1].prices
    assert current and isinstance(current.binding, NativePriceBinding)
    quote = current.binding
    request = HistoryRequest(
        binding=quote,
        window_start=data.generated - timedelta(days=365),
        window_end=data.generated,
    )
    at = approved + timedelta(seconds=2)
    use = plan.history.resolve(request, at, packet.order.closes)
    stamp = (data.generated - timedelta(days=3)).isoformat()
    raw = json.dumps([event(stamp)]).encode()
    history = project_history(raw, request, use, at)

    (scope,) = plan.scopes
    app = int(scope.research_object.canonical_source_id)
    title = scope.research_object.title
    store_time = at + timedelta(seconds=2)
    store = StoreFixture(title, app + 1, app)
    service = SteamStoreProductPageService(
        HttpxSteamStoreTransport(transport=httpx.MockTransport(store.handle)),
        utc_clock=lambda: store_time,
    )
    page = asyncio.run(service.acquire(app, title))
    row = project_joint_source(
        scope, "steam_store", page, scope.use_versions[0], synthetic=True
    )
    projected = Projected(replace(row, official_site_record=None), None, None)
    head = digest("checked two synthetic answers")
    order = case.sources.order
    route = order.lanes[1]
    calls = contacts((52, 53))
    keys = (
        binding(
            order, route, packet.targets[1].steam, calls[0], None, cutoff=data.generated
        ),
        binding(order, route, app, calls[1], selection.reviewed),
    )
    receipts = tuple(
        Attempt(
            call=call,
            permit=uuid4(),
            scope=key,
            issued=observed - timedelta(milliseconds=200),
            observed=observed,
            status=200,
            received=size,
            complete=True,
            cost_nano=0,
        )
        for call, key, observed, size in zip(
            calls,
            keys,
            (at, store_time),
            (len(raw), len(store.html.encode())),
            strict=True,
        )
    )
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=packet.order.owner,
        study=packet.order.rules.study,
        sample=plan.sample,
        approval=packet.order.approval,
        receipts=receipts,
    )
    projections = []
    for slot, receipt, value in zip(
        (52, 53), receipts, (history, projected), strict=True
    ):
        assert receipt.observed and isinstance(value, (HistorySnapshot, Projected))
        doc = Document(
            ticket=t.ticket,
            sample=plan.sample,
            prior=head,
            slot=slot,
            binding=receipt.scope,
            receipts=subset(trace, slot).key,
            captured=receipt.observed,
            data=value,
            context="0" * 64,
        )
        wire = doc.model_copy(update={"context": _digest(packet, t, doc)}).pack()
        projections.append(
            Projection(
                plan.sample,
                slot,
                receipt.scope,
                t.ticket,
                head,
                uuid4(),
                slot,
                doc.captured,
                sha256(wire).digest(),
                wire,
            )
        )
    closed = t.model_copy(update={"stopped": t.opens + timedelta(minutes=6)})
    return dict(
        packet=packet,
        ticket=closed,
        head=head,
        sources=case.sources,
        trace=trace,
        projections=tuple(projections),
        plan=plan,
        generated=data.generated,
        scope=data.key,
        approved=approved,
        quote=quote,
        previous=previous,
        earlier=earlier,
    )


def test_historical_only_no_proposal_or_endorsement(evidence: dict[str, Any]) -> None:
    result = inspect_comparisons(**evidence)
    assert result.verified and result.reason == "verified_unsigned"
    assert result == inspect_comparisons(**evidence)
    assert [x.slot for x in result.groups] == [52, 53]
    for group, row in zip(result.groups, evidence["projections"], strict=True):
        assert group.verified and group.projection
        assert group.status == "verified_unsigned"
        assert group.captured == group.recorded == row.recorded
        assert group.checksum == row.checksum.hex()
        assert str(row.ticket) not in repr(result) and row.prior not in repr(result)
    assert result.groups[0].reviewed is None and result.groups[1].reviewed is True


def test_only_rebound_key_and_screening_match(evidence: dict[str, Any]) -> None:
    missing = inspect_comparisons(**(evidence | {"scope": None}))
    history, store = missing.groups
    assert not missing.verified and history.verified
    assert store.projection and not store.verified and store.reviewed is None
    assert store.status == "review_pending"
    old = evidence["packet"].citation.scope
    assert old != evidence["scope"]
    for update in (
        {"scope": old},
        {"scope": digest("unrelated")},
        {"approved": evidence["approved"] + timedelta(milliseconds=10)},
    ):
        altered = inspect_comparisons(**(evidence | update))
        assert not altered.verified and altered.groups[0].verified
        assert not altered.groups[1].verified


def test_history_check_uses_fresh_rights_without_changing_projection(
    evidence: dict[str, Any],
) -> None:
    projection = evidence["projections"][0]
    doc = Document.model_validate_json(projection.content)
    price = doc.data
    assert isinstance(price, HistorySnapshot)
    at = price.retrieved_at + timedelta(hours=10)
    end = at + timedelta(hours=9)
    original = price.use.model_copy(
        update={
            "version": "strategic-itad-history-use-v2",
            "retention_until": None,
            "expires_at": at - timedelta(minutes=1),
        }
    )
    old = price.model_copy(update={"use": original})
    new = original.model_copy(update={"expires_at": end + timedelta(minutes=1)})
    recovered = retained_history(old, new, at, end, True)
    assert recovered.use == new and old.use == original
    assert recovered.model_dump(exclude={"use"}) == price.model_dump(exclude={"use"})
    assert recovered.sha256 != old.sha256
    assert retained_history(old, new, at, end, True) == recovered
    for change in (
        {"storage": False},
        {"model_metrics": False},
        {"expires_at": end},
        {"authorization_reference": "unrelated"},
        {"synthetic": False},
        {"request_sha256": "0" * 64},
    ):
        with pytest.raises((ValueError, PermissionError)):
            retained_history(old, new.model_copy(update=change), at, end, True)
    finite = old.model_copy(
        update={
            "use": original.model_copy(
                update={
                    "version": "strategic-itad-history-use-v1",
                    "retention_until": at,
                }
            )
        }
    )
    with pytest.raises(PermissionError, match="rights"):
        retained_history(finite, new, at, end, True)
    with pytest.raises(ValueError):
        retained_history(old, original, at, end, True)


def test_history_requires_original_native_quote(evidence: dict[str, Any]) -> None:
    quote = evidence["quote"].model_copy(update={"itad_id": str(uuid4())})
    result = inspect_comparisons(**(evidence | {"quote": quote}))
    assert not result.verified and result.groups[0].status == "history"
    assert result.groups[1].verified


def test_http_success_without_valid_projection(evidence: dict[str, Any]) -> None:
    a, b = evidence["projections"]
    invalid = b"synthetic body must not escape"
    bad = replace(b, content=invalid, checksum=sha256(invalid).digest())
    for rows, status in (
        ((a,), "missing"),
        ((a, b, b), "duplicate"),
        ((a, bad), "document"),
        ((a, replace(b, content=invalid)), "projection_binding"),
        ((a, replace(b, ticket=uuid4())), "projection_binding"),
        ((a, replace(b, sample=uuid4())), "projection_binding"),
        ((a, replace(b, prior=digest("other head"))), "projection_binding"),
    ):
        result = inspect_comparisons(**(evidence | {"projections": rows}))
        assert not result.verified and result.groups[0].verified
        assert not result.groups[1].verified and result.groups[1].status == status
        assert invalid.decode() not in repr(result)


def test_refuse_replay_bad_clock_and_broken_trace(evidence: dict[str, Any]) -> None:
    a, b = evidence["projections"]
    trace, t = evidence["trace"], evidence["ticket"]
    first, second = trace.receipts
    same = second.model_copy(update={"permit": first.permit})
    incomplete = second.model_copy(update={"complete": False})
    for update in (
        {"ticket": t.model_copy(update={"stopped": None})},
        {"head": digest("wrong answers")},
        {"trace": trace.model_copy(update={"receipts": (first, same)})},
        {"trace": trace.model_copy(update={"receipts": (first, incomplete)})},
        {"trace": trace.model_copy(update={"receipts": (first,)})},
        {"projections": (a, replace(b, recorded=t.stopped))},
        {"projections": (a, replace(b, generation=a.generation))},
        {"generated": evidence["generated"] + timedelta(microseconds=1)},
        {"earlier": ()},
    ):
        result = inspect_comparisons(**(evidence | update))
        assert not result.verified and result.reason != "unknown"
