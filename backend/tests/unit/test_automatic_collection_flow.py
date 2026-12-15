"""Offline collection graph using the owned adapter and synthetic transactions."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel import igdb_maintenance
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionReceipt,
    CollectionState,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.storage.postgresql.automatic_candidates import (
    AutomaticCollectionPhase,
)

if TYPE_CHECKING:
    from test_automatic_collection_accounting import Transactions
    from test_competition_collection import ProfileFixture, setup
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_collection_accounting import Transactions
    from tests.unit.test_competition_collection import ProfileFixture, setup
    from tests.unit.test_strategy_core import NOW


class CollectionTransactions(Transactions):
    """Stateful receipt double; real SQL is covered by the isolated PG runner."""

    def __init__(self, *, lost_append: bool) -> None:
        super().__init__()
        self.current = replace(
            self.current,
            receipt=self.current.receipt.model_copy(
                update=dict(
                    collection_receipts=tuple(
                        CollectionReceipt(call=c)
                        for c in self.current.receipt.plan.calls
                    )
                )
            ),
        )
        self.lost_append = lost_append

    def append(
        self, execution: Any, target: Any, prior: Any, source: Any, **kwargs: Any
    ) -> AutomaticCollectionPhase:
        self.event("append")
        assert prior == self.current.receipt
        assert self.operation.product is not None
        binding, rows = append_candidate_receipts(
            execution,
            self.operation.product,
            execution.policy,
            target,
            prior.collection_receipts,
            source,
            now=kwargs["now"],
        )
        self.pending = AutomaticCollectionPhase(
            binding,
            AutomaticCollectionRun.model_validate_json(
                prior.model_copy(
                    update=dict(
                        plan=binding.plan,
                        binding_sha256=binding.sha256,
                        collection_receipts=rows,
                    )
                ).model_dump_json()
            ),
        )
        if self.lost_append:
            self.fail_commit = "after"
        return self.pending

    def command(
        self, report: str, run: Any, action: str, **kwargs: Any
    ) -> AutomaticCollectionRun:
        self.event(action)
        prior = self.current.receipt
        assert (report, run, kwargs["binding"], kwargs["plan"]) == (
            prior.report_id,
            prior.run_id,
            prior.binding_sha256,
            prior.plan,
        )
        if action == "inspect":
            return prior
        updates: dict[str, Any] = {}
        if action in {"fail", "expire", "release_unused"}:
            rows = tuple(
                row.advance("released") if row.state == "reserved" else row
                for row in prior.collection_receipts
            )
            if action != "release_unused":
                updates.update(
                    state="uncertain" if collection_unresolved(rows) else "failed",
                    closed_at=prior.closed_at or NOW,
                )
        else:
            states: dict[str, CollectionState] = {
                "source_dispatch": "dispatched",
                "source_return": "returned",
                "source_settle": "settled",
                "source_release": "released",
                "source_timeout": "transport_timeout",
                "source_failure": "transport_failure",
            }
            rows = tuple(
                row.advance(states[action], observation=kwargs.get("observation"))
                if row.call == kwargs["call"]
                else row
                for row in prior.collection_receipts
            )
        receipt = AutomaticCollectionRun.model_validate_json(
            prior.model_copy(
                update=dict(collection_receipts=rows, **updates)
            ).model_dump_json()
        )
        self.pending = replace(self.current, receipt=receipt)
        return receipt


@pytest.mark.parametrize(
    "discovery,references", [(False, True), (True, False), (True, True)]
)
def test_scoped_automatic_append_rechecks_authority_and_keeps_history(
    discovery: bool, references: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy = igdb_maintenance.IssuanceHold()
    policy.bind("9" * 64)
    monkeypatch.setattr(igdb_maintenance, "issuance", policy)

    async def run() -> None:
        db = CollectionTransactions(lost_append=False)
        adapter = db.adapter()
        initial = db.current.receipt
        profiles, scheduler = ProfileFixture(), SourceScheduler()
        reviewed = Mock()
        profiles.reviewed = reviewed

        def allowed(*, reference: bool) -> bool:
            assert not db.open
            phase = db.current.receipt
            live = adapter.provider_binding(initial.run_id, phase.plan)
            assert live == phase.binding_sha256
            if reference:
                assert phase.binding_sha256 != initial.binding_sha256
                with pytest.raises(ResearchCostUnavailable):
                    adapter.provider_binding(initial.run_id, initial.plan)
            return references if reference else discovery

        reviewed.available.side_effect = allowed
        base, request, _ = setup(maximum=db.execution.policy.maximum_comparisons)
        calls: list[httpx.Request] = []

        def handle(request: httpx.Request) -> httpx.Response:
            assert not db.open
            calls.append(request)
            return httpx.Response(200, json=[])

        result = await collect_competition(
            request,
            base,
            initial.plan,
            adapter,
            profiles=profiles,
            history=CompetitiveHistorySource(
                SecretStr("synthetic-history"),
                transport=httpx.MockTransport(handle),
                utc_clock=lambda: NOW,
            ),
            history_subjects={initial.plan.histories[0].request.sha256: "subject-0"},
            source_gate=SourceAcquisitionGate(scheduler=scheduler),
            operation=initial.run_id,
            source_deadline=asyncio.get_running_loop().time() + 600,
            clock=lambda: NOW,
            check=db.check,
            candidate_expansion=adapter,
        )
        assert len(calls) == 1 and result.histories
        expected = [100] if discovery else []
        if references and discovery:
            expected.extend([101, 102, 103])
        assert profiles.called == expected
        assert reviewed.available.call_count == (4 if discovery else 1)
        for row in db.current.receipt.collection_receipts:
            if row.call.stage == "history" or any(
                row.call.call_id.startswith(f"igdb-{n}-") for n in profiles.called
            ):
                assert row.state == "settled"
            else:
                assert row.state == "released" and row.observation is None
        assert db.strategy.append_automatic_phase.call_count == 1
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("lost_append", [False, True])
@pytest.mark.parametrize("history_status", [200, 400])
@pytest.mark.parametrize(
    ("held", "lost_release"), [(False, False), (True, False), (True, True)]
)
def test_graph_waits_for_phase_commit_and_does_not_reacquire_target(
    lost_append: bool,
    history_status: int,
    held: bool,
    lost_release: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if held:
        policy = igdb_maintenance.IssuanceHold()
        policy.bind("d" * 64)
        monkeypatch.setattr(igdb_maintenance, "issuance", policy)

    async def run() -> None:
        db = CollectionTransactions(lost_append=lost_append)
        adapter = db.adapter()
        initial = db.current.receipt
        profiles, scheduler = ProfileFixture(), SourceScheduler()
        base, request, _ = setup(maximum=db.execution.policy.maximum_comparisons)
        calls: list[httpx.Request] = []

        def handle(request: httpx.Request) -> httpx.Response:
            assert not db.open
            calls.append(request)
            return httpx.Response(history_status, json=[])

        history = CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=httpx.MockTransport(handle),
            utc_clock=lambda: NOW,
        )
        task = collect_competition(
            request,
            base,
            initial.plan,
            adapter,
            profiles=profiles,
            history=history,
            history_subjects={initial.plan.histories[0].request.sha256: "subject-0"},
            source_gate=SourceAcquisitionGate(scheduler=scheduler),
            operation=initial.run_id,
            source_deadline=asyncio.get_running_loop().time() + 600,
            clock=lambda: NOW,
            check=db.check,
            candidate_expansion=adapter,
        )
        if lost_release:

            def lose_release_ack() -> None:
                if db.events[-2][0] == "source_release":
                    db.fail_commit = "after"

            db.before_commit = lose_release_ack
            with pytest.raises(ResearchCostUncertain):
                await task
            assert not profiles.called and not calls
            assert [event[0] for event in db.events].count("source_release") == 1
            assert not any(row[0] == "source_dispatch" for row in db.events)
            assert db.current.receipt.state == "failed"
        elif lost_append:
            with pytest.raises(ResearchCostUncertain):
                await task
            assert profiles.called == ([] if held else [100]) and not calls
            assert db.current.receipt.state == "failed"
            assert all(
                row.state == "released"
                for row in db.current.receipt.collection_receipts
                if row.call not in initial.plan.calls[:4]
            )
        elif held:
            result = await task
            assert profiles.called == [] and len(calls) == 1
            assert result.base == base and result.discovery is None
            assert not result.profiles and not result.decisions
            assert bool(result.histories) == (history_status == 200)
            assert any("maintenance" in row for row in result.limitations)
            assert all(
                row.state == "settled"
                for row in db.current.receipt.collection_receipts
                if row.call.stage == "history"
            )
        else:
            result = await task
            assert profiles.called == [100, 101, 102, 103]
            assert len(calls) == 1
            assert result.base == base and result.discovery
            assert bool(result.histories) == (history_status == 200)
            if history_status == 400:
                assert any("itad_request_rejected" in row for row in result.limitations)
            assert len(result.profiles) == 3
            assert all(
                row.state == "settled" for row in db.current.receipt.collection_receipts
            )
        if held:
            target = [
                row
                for row in db.current.receipt.collection_receipts
                if row.call.stage != "history"
            ]
            assert len(target) == 4 and all(r.state == "released" for r in target)
            assert all(r.observation is None for r in target)
        assert db.strategy.append_automatic_phase.call_count == int(not lost_release)
        assert initial.automatic_budget == db.current.receipt.automatic_budget
        assert db.current.receipt.deadline_at == initial.deadline_at
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert not db.open and db.operation.execution
        assert cast(Mock, db.operation.execution).mock_calls == []

    asyncio.run(run())
