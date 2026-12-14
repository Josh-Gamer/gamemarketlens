"""Actual comparison adapters behind synthetic receipts and fixed authorization."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import JointStop, Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import core
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Root,
    Strategic,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_comparison import compare
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_prices import ItadSourceError

if TYPE_CHECKING:
    from test_experiment_acquisition import Sources, setup
    from test_itad_history import event
else:
    from tests.unit.test_experiment_acquisition import Sources, setup
    from tests.unit.test_itad_history import event


class Comparisons:
    def __init__(self, provider: Sources) -> None:
        self.provider = provider
        self.ids: list[int] = []
        self.history_count = 0
        self.missing = False
        self.deny = 0
        self.cap = 7
        self.http_status = 200
        self.revoke = False

    def grants(self, root: Root) -> tuple[StrategySourceGrant, ...]:
        return tuple(
            StrategySourceGrant(
                stream=u.stream,
                original_use_version=u.version,
                authorization_reference="isolated comparison",
                model_text=True,
                model_metrics=True,
                display=True,
                export=True,
                storage=True,
                synthetic=True,
                expires_at=root.intake.lookup.closes + timedelta(days=2),
            )
            for u in root.collection.descriptor.scope.use_versions
        )

    def profile(self, root: Root, number: int) -> CompetitiveProfileUse:
        end = root.intake.lookup.closes + timedelta(days=2)
        return CompetitiveProfileUse(
            igdb_id=number,
            authorization_reference="isolated",
            expires_at=end,
            retention_until=end,
            collection=True,
            storage=True,
            model_text=True,
            display=number != self.deny,
            export=True,
            synthetic=True,
        )

    def history(self, root: Root, request: HistoryRequest) -> HistoryUse:
        end = root.intake.lookup.closes + timedelta(days=2)
        return HistoryUse(
            request_sha256=digest("wrong") if self.missing else request.sha256,
            authorization_reference="isolated",
            expires_at=end,
            retention_until=end,
            collection=True,
            storage=True,
            model_metrics=True,
            display=True,
            export=True,
            synthetic=True,
        )

    def reference(self, n: int) -> dict[str, Any]:
        return dict(
            id=n,
            name="Clockwork Orchard" if n == 1950 else f"Fixture {n}",
            url=f"https://www.igdb.com/games/fixture-{n}",
        )

    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = self.provider.transport(stream)

        async def send(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v4/games":
                n = 1950 if not self.ids else 2100 + len(self.ids)
                assert (
                    request.content
                    == IgdbCompetitiveProfileAdapter().build_query(n).encode()
                )
                self.ids.append(n)
                if self.revoke:
                    self.provider.revoked = True
                row = self.reference(n)
                row.update(
                    platforms=[{"name": "PC (Microsoft Windows)"}],
                    game_type={"type": "Main Game"},
                    genres=[{"name": "Puzzle" if n == 2101 else "Simulator"}],
                    summary="A synthetic workshop with bounded sessions.",
                )
                if n == 1950:
                    row["similar_games"] = [
                        self.reference(i) for i in range(2101, 2101 + self.cap)
                    ]
                return httpx.Response(200, json=[row])
            if request.url.path == "/games/history/v2":
                self.history_count += 1
                assert request.method == "GET" and stream == "itad"
                at = self.provider.at - timedelta(days=1)
                return httpx.Response(self.http_status, json=[event(at.isoformat())])
            return await inner.handle_async_request(request)

        return httpx.MockTransport(send)


def upstream(root: Root) -> tuple[core.Answer, core.Answer, JointReportExport]:
    data = root.collection
    flow = data.root(
        expected=data.key, deadline=root.intake.lookup.closes, synthetic=True
    )
    step = next(flow)
    facts = json.loads(step.packet.wire["input"])["facts"]
    one = core.Answer(
        step.packet.fingerprint,
        "resp_one",
        dict(
            selected_fact_ids={r["fact_id"]: True for r in facts},
            critic_selection=dict(high={}, low={}, opinion=None),
        ),
    )
    step = flow.send(one)
    rows = json.loads(step.packet.wire["input"])["candidates"]
    two = core.Answer(
        step.packet.fingerprint,
        "resp_two",
        dict(primary_fact_ids={r["fact_id"]: i == 0 for i, r in enumerate(rows)}),
    )
    with pytest.raises(StopIteration) as done:
        flow.send(two)
    assert isinstance(done.value.value, JointReportExport)
    return one, two, done.value.value


def prepared(
    monkeypatch: pytest.MonkeyPatch, maximum: int = 5
) -> tuple[Acquisition, Need, Root, Comparisons, list[int]]:
    run, lookup, provider, issued = setup(monkeypatch, maximum=maximum)
    root = asyncio.run(run.root(lookup, ()))
    run.head = digest("after joint synthesis")
    run.worker = replace(
        run.worker, lease=run.worker.lease.model_copy(update={"head": run.head})
    )
    mock = Comparisons(provider)
    run.resources = replace(run.resources, transport_factory=mock.transport)
    return run, Need("strategy", run.head, upstream(root)[2]), root, mock, issued


@pytest.mark.parametrize("count", [0, 1, 7])
@pytest.mark.parametrize("maximum", [1, 3, 5])
def test_discovery_receipts_and_history(
    monkeypatch: pytest.MonkeyPatch, count: int, maximum: int
) -> None:
    run, need, root, mock, issued = prepared(monkeypatch, maximum)
    mock.cap = count
    saved = asyncio.run(compare(run, need, root, (), mock))
    restored = Strategic.model_validate_json(saved.model_dump_json())
    assert restored == saved
    bundle = restored.data.captured
    n = min(maximum, count)
    assert mock.ids == [1950, *range(2101, 2101 + n)]
    assert len(bundle.decisions) == count and len(bundle.profiles) == n
    if count:
        assert bundle.decisions[0].role is None
    assert all(d.role == "experience_reference" for d in bundle.decisions[1:n])
    assert all(d.role is None for d in bundle.decisions[n:])
    assert mock.history_count == 1 and mock.provider.revoke == 3 + n
    assert issued[16:] == [*range(17, 21 + 4 * n), 41]
    assert all(r.confirmed for r in restored.trace.receipts)
    request = bundle.histories[0].snapshot.request
    assert request.window_end == root.collection.generated
    assert request.since == request.window_end - timedelta(days=395)
    with pytest.raises(JointStop):
        asyncio.run(compare(run, need, root, (), mock))
    assert len(issued) == 21 + 4 * n


@pytest.mark.parametrize("error", ["history", "profile", "root", "head", "withdraw"])
def test_no_unapproved_collection(monkeypatch: pytest.MonkeyPatch, error: str) -> None:
    run, need, root, mock, issued = prepared(monkeypatch)
    if error == "history":
        mock.missing = True
    elif error == "profile":
        mock.deny = 1950
    elif error == "root":
        root = root.model_copy(
            update={"selected": root.selected.model_copy(update={"igdb": 999})}
        )
    elif error == "head":
        need = replace(need, head=digest("different"))
    else:
        mock.provider.revoked = True
    with pytest.raises((JointStop, ValueError, PermissionError)):
        asyncio.run(compare(run, need, root, (), mock))
    assert len(issued) == 16 and not mock.ids and not mock.history_count


def test_no_new_profile_after_revocation(monkeypatch: pytest.MonkeyPatch) -> None:
    run, need, root, mock, issued = prepared(monkeypatch)
    mock.revoke = True
    with pytest.raises((PermissionError, JointStop)):
        asyncio.run(compare(run, need, root, (), mock))
    assert mock.ids == [1950] and mock.history_count == 0
    assert issued[16:] == [17, 18, 19, 20] and mock.provider.revoke == 3


def test_failed_history_stays_occupied(monkeypatch: pytest.MonkeyPatch) -> None:
    run, need, root, mock, issued = prepared(monkeypatch)
    mock.http_status = 429
    with pytest.raises(ItadSourceError) as failed:
        asyncio.run(compare(run, need, root, (), mock))
    assert failed.value.category == "itad_rate_limited"
    receipts = run.worker.trace(strategy=True).receipts
    assert receipts[-1].status == 429 and not receipts[-1].confirmed
    with pytest.raises(JointStop) as repeated:
        asyncio.run(compare(run, need, root, (), mock))
    assert repeated.value.reason == "dispatch_unknown"
    assert issued.count(41) == mock.history_count == 1


@pytest.mark.parametrize("change", ["order", "cutoff", "exclusion", "short", "extra"])
@pytest.mark.parametrize("maximum", [3, 5])
def test_recheck_comparison_after_restart(
    monkeypatch: pytest.MonkeyPatch, change: str, maximum: int
) -> None:
    run, need, root, mock, _ = prepared(monkeypatch, maximum)
    mock.cap = 7
    saved = asyncio.run(compare(run, need, root, (), mock))
    bundle = saved.data.captured
    if change == "short":
        bundle = bundle.model_copy(update={"profiles": bundle.profiles[:-1]})
    elif change == "extra":
        bundle = bundle.model_copy(update={"profiles": bundle.profiles * 2})
    elif change == "order":
        bundle = bundle.model_copy(
            update={"profiles": tuple(reversed(bundle.profiles))}
        )
    elif change == "cutoff":
        scope = bundle.base.scope
        base = bundle.base.model_copy(
            update={
                "scope": scope.model_copy(
                    update={"as_of": scope.as_of - timedelta(seconds=1)}
                )
            }
        )
        bundle = bundle.model_copy(update={"base": base})
    else:
        decision = bundle.decisions[1].model_copy(update={"role": None})
        bundle = bundle.model_copy(
            update={"decisions": (bundle.decisions[0], decision, *bundle.decisions[2:])}
        )
    bad = saved.model_copy(
        update={"data": saved.data.model_copy(update={"captured": bundle})}
    )
    at = mock.provider.at
    order = run.worker.bridge.registration.order
    batch = root.intake.lookup.bind(
        order,
        root.intake.target,
        (),
        root.selected,
        expected=run.worker.ticket.binding,
        owner=order.owner,
        at=at,
    )
    assert isinstance(need.source, JointReportExport)
    with pytest.raises(ValueError, match="Different profile order|Unbound competition"):
        bad.check(batch, root, need.source, at, order.closes, synthetic=True)
