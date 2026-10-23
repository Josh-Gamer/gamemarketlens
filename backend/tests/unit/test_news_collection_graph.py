"""Offline C identities use the retained competition scheduler and payload boundary."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_news_plan import bind_automatic_news
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.competition_source_turns import CompetitionSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_news_identity import IgdbNewsIdentityAdapter
from tools.verification.strategy_fixtures import originals as saved_originals
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_automatic_news_binding import saved
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import compile, context, target
    from test_competition_collection import Run, collect, setup
    from test_competition_collection_payload import prepared
    from test_competition_transport import Upstream, source
    from test_igdb_competitive_profile import reference
    from test_news_competitor_binding import identity_payload
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_binding import saved
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_competition_collection import Run, collect, setup
    from tests.unit.test_competition_collection_payload import prepared
    from tests.unit.test_competition_transport import Upstream, source
    from tests.unit.test_igdb_competitive_profile import reference
    from tests.unit.test_news_competitor_binding import identity_payload
    from tests.unit.test_strategy_core import NOW


class GraphUpstream(Upstream):
    def __init__(
        self, ledger: Run, failed: int | None, unknown: bool, *, excluded: bool = False
    ) -> None:
        super().__init__(ledger)
        self.failed, self.unknown, self.excluded = failed, unknown, excluded
        self.games: list[int] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        result = super().handle(request)
        if request.url.path.endswith("/games"):
            query = request.content.decode()
            number = int(query.split(";", 1)[0].split(" = ")[1])
            assert query == IgdbNewsIdentityAdapter().build_query(number)
            self.games.append(number)
            if number == self.failed:
                if self.unknown:
                    raise httpx.ReadTimeout("Synthetic uncertain profile response.")
                return httpx.Response(503, json={"error": "synthetic upstream"})
            payload = identity_payload(number)
            if number == 100:
                payload["similar_games"] = [reference(n) for n in (101, 102, 103)]
            elif self.excluded and number == 101:
                payload["platforms"] = [{"name": "Original synthetic console"}]
            elif self.excluded and number == 102:
                payload["genres"] = []
                payload["game_modes"] = []
            return httpx.Response(200, json=[payload])
        return result


def graph(
    *,
    failed: int | None = None,
    unknown: bool = False,
) -> tuple[
    CompetitionBundle, CompetitionCollectionRun, dict[str, bytes], GraphUpstream
]:
    async def run() -> tuple[
        CompetitionBundle, CompetitionCollectionRun, dict[str, bytes], GraphUpstream
    ]:
        prior, receipt, originals = prepared()
        _, request, _ = setup()
        request = CompetitionRequest.model_validate(
            {
                **request.model_dump(),
                "selections": (
                    {
                        "report_id": prior.base.scope.subjects[0].original_report_id,
                        "original_sha256": prior.base.scope.subjects[0].original_sha256,
                        "role": "target",
                        "selection_reason": "Original synthetic selection",
                    },
                ),
            }
        )
        current = CompetitionPlan.model_validate(
            {
                **receipt.plan.model_dump(),
                "version": "strategic-competition-plan-v4",
            }
        )
        ledger, scheduler = Run(current), SourceScheduler()
        upstream = GraphUpstream(ledger, failed, unknown)
        history = CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
            utc_clock=lambda: NOW,
        )
        try:
            result = await collect_competition(
                request,
                prior.base,
                current,
                ledger,
                profiles=source(upstream),
                history=history,
                history_subjects={current.histories[0].request.sha256: "subject-0"},
                source_gate=SourceAcquisitionGate(scheduler=scheduler),
                operation=receipt.run_id,
                source_deadline=asyncio.get_running_loop().time() + 600,
                clock=lambda: NOW,
                check=lambda: None,
            )
        except Exception:
            assert ledger.closed
            assert any(row.state == "dispatched" for row in ledger.rows.values())
            assert upstream.stages[-1] == "revoke"
            raise
        finally:
            assert scheduler.state.active == scheduler.state.waiting == 0
        assert not ledger.closed
        final = CompetitionCollectionRun.model_validate(
            {
                **receipt.model_dump(),
                "plan": current,
                "collection_receipts": tuple(ledger.rows.values()),
            }
        )
        return result, final, originals, upstream

    return asyncio.run(run())


@pytest.mark.parametrize("failed", [None, 100, 101])
def test_shared_collection_preserves_exact_identities_and_known_partial_results(
    failed: int | None,
) -> None:
    result, receipt, originals, upstream = graph(failed=failed)
    assert result.schema_version == "strategy_evidence_v3"
    assert result.news_identities is not None
    assert tuple(row.profile for row in result.news_identities) == result.all_profiles
    expected = (
        [100, 101, 102]
        if failed is None
        else [100]
        if failed == 100
        else [100, 101, 102]
    )
    assert upstream.games == expected
    assert len(result.profiles) == (2 if failed is None else 0 if failed == 100 else 1)
    assert result.histories and result.base.evidence
    if failed is not None:
        assert any(
            f"IGDB:{failed}: source_upstream" in row
            for row in result.collection_limitations
        )
    payload = collection_payload(
        result,
        receipt,
        expected_base=result.base,
        originals=originals,
        now=NOW,
    )
    restored = CompetitionBundle.model_validate_json(payload)
    assert restored == result
    assert all(
        row.disposition(NOW).steam_app_id for row in restored.news_identities or ()
    )
    assert "original-synthetic-token" not in payload.decode()
    assert all(
        row.state in {"settled", "released"} for row in receipt.collection_receipts
    )


def test_unknown_collection_keeps_risk_and_stops_later_sources() -> None:
    with pytest.raises(ResearchCostUncertain):
        graph(failed=101, unknown=True)


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "wrong-profile", "wrong-version"]
)
def test_bundle_rejects_dropped_or_substituted_identity_custody(change: str) -> None:
    result, _, _, _ = graph()
    data = result.model_dump(mode="json")
    identities = data["news_identities"]
    if change == "missing":
        identities.pop()
    elif change == "duplicate":
        identities.append(identities[-1])
    elif change == "wrong-profile":
        identities[1]["profile"] = identities[2]["profile"]
    else:
        data["schema_version"] = "strategy_evidence_v2"
    data["news_identities"] = identities
    with pytest.raises(ValueError):
        CompetitionBundle.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("old_receipts", [True, False])
def test_expanded_identity_payload_requires_expanded_query_receipts(
    old_receipts: bool,
) -> None:
    result, receipt, originals, _ = graph()
    if old_receipts:
        old = CompetitionPlan.model_validate(
            {
                **receipt.plan.model_dump(),
                "version": "strategic-competition-plan-v2",
            }
        )
        receipt = CompetitionCollectionRun.model_validate(
            {
                **receipt.model_dump(),
                "plan": old,
                "collection_receipts": tuple(
                    row.model_copy(update={"call": call})
                    for row, call in zip(
                        receipt.collection_receipts, old.calls, strict=True
                    )
                ),
            }
        )
    else:
        result = CompetitionBundle.model_validate(
            {
                **result.model_dump(),
                "schema_version": "strategy_evidence_v2",
                "news_identities": None,
            }
        )
    with pytest.raises(ValueError, match="publication binding"):
        collection_payload(
            result, receipt, expected_base=result.base, originals=originals, now=NOW
        )


def test_legacy_bundle_serialization_remains_without_new_identity_field() -> None:
    result, _, _, _ = collect()
    before = result.model_dump_json()
    assert result.schema_version == "strategy_evidence_v2"
    assert "news_identities" not in before
    assert CompetitionBundle.model_validate_json(before).model_dump_json() == before


@pytest.mark.parametrize("use_news", [True, False])
def test_wrong_version_method_rejects_before_scheduling_or_http(use_news: bool) -> None:
    async def run() -> None:
        _, _, old = setup()
        current = (
            old
            if use_news
            else CompetitionPlan.model_validate(
                {
                    **old.model_dump(),
                    "version": "strategic-competition-plan-v4",
                    "deadline_seconds": CompetitionBudget(
                        len(old.profiles), len(old.histories)
                    ).strategy_seconds,
                }
            )
        )
        ledger, scheduler = Run(current), SourceScheduler()
        upstream = GraphUpstream(ledger, None, False)
        turns = CompetitionSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            current,
            UUID(int=701),
            asyncio.get_running_loop().time() + 600,
            ledger,
            lambda: None,
        )
        method = turns.news_identity if use_news else turns.profile
        with pytest.raises(ResearchCostUnavailable):
            await method(source(upstream), current.profiles[0])
        assert not upstream.stages and not ledger.events
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("version", [4, 7])
@pytest.mark.parametrize("failed", [None, 100, 103])
@pytest.mark.parametrize("excluded", [False, True])
def test_automatic_graph_plans_news_from_retained_qualified_subjects(
    failed: int | None, excluded: bool, version: int
) -> None:
    async def run() -> None:
        execution = compile(
            news_policy(ongoing=True, version=f"uniform-research-policy-v{version}")
        )
        raw = saved_originals(NOW)[0]
        initial = target(execution, raw)
        assert initial.plan
        request = CompetitionRequest.model_validate_json(
            json.dumps(
                {
                    **request_for((raw,), NOW).model_dump(mode="json"),
                    "version": "strategic-competition-request-v1",
                    "maximum_comparisons": execution.policy.maximum_comparisons,
                    "history_days": execution.policy.history_days,
                }
            )
        )
        originals = {initial.original_report_id: raw}
        base = build_bundle(
            request, originals, execution.model_plan.source_grants, now=NOW
        )
        ledger, scheduler = Run(initial.plan), SourceScheduler()
        upstream = GraphUpstream(ledger, failed, False, excluded=excluded)
        target_rows: tuple[CollectionReceipt, ...] = ()
        candidate = initial

        class Expansion:
            async def freeze(
                self, discovery: RetainedCompetitiveProfile | None
            ) -> CompetitionPlan:
                nonlocal target_rows, candidate
                target_rows = tuple(ledger.rows.values())
                candidate, rows = append_candidate_receipts(
                    execution,
                    context(),
                    execution.policy,
                    initial,
                    target_rows,
                    discovery,
                    now=NOW,
                )
                assert candidate.plan
                # In-memory acknowledgement only; durable SQL remains a separate gate.
                ledger.rows = {row.call.call_id: row for row in rows}
                return candidate.plan

        result = await collect_competition(
            request,
            base,
            initial.plan,
            ledger,
            profiles=source(upstream),
            history=CompetitiveHistorySource(
                SecretStr("synthetic-history"),
                transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
                utc_clock=lambda: NOW,
            ),
            history_subjects={initial.plan.histories[0].request.sha256: "subject-0"},
            source_gate=SourceAcquisitionGate(scheduler=scheduler),
            operation=UUID(int=701),
            source_deadline=asyncio.get_running_loop().time() + 600,
            clock=lambda: NOW,
            check=lambda: None,
            candidate_expansion=Expansion(),
        )
        assert candidate.plan
        receipt = CompetitionCollectionRun(
            run_id=UUID(int=701),
            owner_user_id=execution.owner_user_id,
            report_id=initial.original_report_id,
            binding_sha256=candidate.sha256,
            plan=candidate.plan,
            state="collecting",
            collection_receipts=tuple(ledger.rows.values()),
            created_at=NOW,
            updated_at=NOW,
            deadline_at=NOW + timedelta(seconds=30),
            closed_at=None,
            bundle_sha256=None,
        )
        payload = collection_payload(
            result, receipt, expected_base=base, originals=originals, now=NOW
        )
        restored = CompetitionBundle.model_validate_json(payload)
        binding = bind_automatic_news(
            execution,
            context(),
            execution.policy,
            saved(execution, raw),
            raw,
            target_rows,
            restored.discovery,
            now=NOW,
            candidate_receipts=receipt.collection_receipts,
            competitor_identities=tuple(
                identity
                for identity in restored.news_identities or ()
                if identity.content.igdb_id != 100
            ),
        )
        assert binding.plan
        assert [row.request.subject_id for row in binding.plan.sources] == [
            row.subject_id for row in restored.scope.subjects
        ]
        assert sum(row.request.count for row in binding.plan.sources) == 20
        assert len(restored.scope.subjects) == (
            1
            if failed == 100
            else 1
            + sum(
                number != failed and (not excluded or number == 103)
                for number in (101, 102, 103)
            )
        )
        assert all(row.state in {"settled", "released"} for row in ledger.rows.values())
        assert upstream.games.count(100) == 1
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert not ledger.closed and restored.base.evidence

    asyncio.run(run())
