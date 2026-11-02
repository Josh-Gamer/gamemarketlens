"""Offline language query, scheduler, custody and publication integration."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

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
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.igdb_language_profile import LanguageProfileRequest
from game_market_intel.sources.igdb_news_identity import IgdbNewsIdentityAdapter

if TYPE_CHECKING:
    from test_competition_collection import Run, setup
    from test_competition_collection_payload import prepared
    from test_competition_transport import Ledger, Upstream, source
    from test_igdb_competitive_profile import reference
    from test_igdb_language_support import row
    from test_news_competitor_binding import expanded_plan, identity_payload
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_collection import Run, setup
    from tests.unit.test_competition_collection_payload import prepared
    from tests.unit.test_competition_transport import Ledger, Upstream, source
    from tests.unit.test_igdb_competitive_profile import reference
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_news_competitor_binding import expanded_plan, identity_payload
    from tests.unit.test_strategy_core import NOW


def language_plan(prior: CompetitionPlan | None = None) -> CompetitionPlan:
    data = (prior or expanded_plan(7)).model_dump()
    data["model_plan"].update(version="strategic-plan-v3", deadline_seconds=270)
    data.update(
        version="strategic-competition-plan-v8",
        deadline_seconds=CompetitionBudget(
            len(data["profiles"]), len(data["histories"]), 270
        ).strategy_seconds,
    )
    return CompetitionPlan.model_validate(data)


class LanguageUpstream(Upstream):
    def __init__(self, ledger: Ledger, scenario: str = "available") -> None:
        super().__init__(ledger)
        self.scenario = scenario
        self.games: list[int] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        response = super().handle(request)
        if not request.url.path.endswith("/games"):
            return response
        query = request.content.decode()
        number = int(query.split(";", 1)[0].split(" = ")[1])
        assert query == LanguageProfileRequest(igdb_id=number).query
        self.games.append(number)
        if number == 101 and self.scenario == "unavailable":
            return httpx.Response(503, json={"error": "synthetic upstream"})
        if number == 101 and self.scenario == "unknown":
            raise httpx.ReadTimeout("Synthetic unknown language-query response.")
        payload = identity_payload(number)
        if number == 100:
            payload["similar_games"] = [reference(n) for n in (101, 102, 103)]
        relation = {
            **row(),
            "game": number,
            "updated_at": int((NOW - timedelta(days=1)).timestamp()),
        }
        if self.scenario != "missing":
            payload["language_supports"] = (
                "invalid"
                if self.scenario == "malformed"
                else [relation] * 193
                if self.scenario == "too-many"
                else [relation]
            )
        if self.scenario == "wrong-identity":
            payload["id"] = number + 9000
        return httpx.Response(200, json=[payload])


def graph(
    scenario: str = "available",
) -> tuple[
    CompetitionBundle, CompetitionCollectionRun, dict[str, bytes], LanguageUpstream
]:
    async def run() -> tuple[
        CompetitionBundle, CompetitionCollectionRun, dict[str, bytes], LanguageUpstream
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
        current = language_plan(receipt.plan)
        ledger, scheduler = Run(current), SourceScheduler()
        upstream = LanguageUpstream(ledger, scenario)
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
            assert upstream.stages[-1] == "revoke"
            assert 102 not in upstream.games
            if scenario == "unknown":
                assert ledger.rows["igdb-101-games"].state == "dispatched"
            raise
        finally:
            assert scheduler.state.active == scheduler.state.waiting == 0
        final = CompetitionCollectionRun.model_validate(
            {
                **receipt.model_dump(),
                "plan": current,
                "collection_receipts": tuple(ledger.rows.values()),
            }
        )
        assert not ledger.closed
        return result, final, originals, upstream

    return asyncio.run(run())


def test_explicit_query_changes_binding_without_increasing_calls_or_cost() -> None:
    prior = expanded_plan(7)
    old_bytes = prior.model_dump_json()
    current = language_plan()
    number = prior.profiles[0].igdb_id
    assert prior.profile_query(number) == IgdbNewsIdentityAdapter().build_query(number)
    assert current.profile_query(number) == LanguageProfileRequest(igdb_id=number).query
    assert current.source_calls == prior.source_calls == 5
    assert current.source_response_bytes == prior.source_response_bytes
    assert current.deadline_seconds == prior.deadline_seconds
    assert current.reservation_usd_nano == prior.reservation_usd_nano
    assert current.calls[-1] == prior.calls[-1]
    assert current.calls[0].request_sha256 != prior.calls[0].request_sha256
    assert prior.model_dump_json() == old_bytes
    assert CompetitionPlan.model_validate_json(old_bytes).model_dump_json() == old_bytes
    with pytest.raises(ValueError):
        prior.language_use(prior.profiles[0])
    with pytest.raises(ValueError):
        current.profile_query(9999)


@pytest.mark.parametrize("old", [True, False])
def test_wrong_entry_point_rejected_before_dispatch(old: bool) -> None:
    current = expanded_plan(7) if old else language_plan()
    ledger = Ledger(current)
    upstream = LanguageUpstream(ledger)
    service = source(upstream)
    call = service.acquire_language_profile if old else service.acquire_news_identity
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(call(current, current.profiles[0], ledger, check=lambda: None))
    assert upstream.stages == [] and ledger.events == []


@pytest.mark.parametrize(
    ("scenario", "state"),
    [
        ("available", "available"),
        ("missing", "unavailable"),
        ("malformed", "unavailable"),
        ("too-many", "unavailable"),
        ("unavailable", "available"),
    ],
)
def test_language_gaps_preserve_profiles_and_exact_publication(
    scenario: str, state: str
) -> None:
    result, receipt, originals, upstream = graph(scenario)
    assert result.schema_version == "strategy_evidence_v6"
    assert result.base.evidence and result.histories
    assert upstream.games == [100, 101, 102]
    assert len(result.profiles) == (1 if scenario == "unavailable" else 2)
    assert result.news_identities is not None
    assert result.language_profiles is not None
    assert len(result.language_profiles) == len(result.all_profiles)
    assert {item.coverage.state for item in result.language_profiles} == {state}
    for item, identity in zip(
        result.language_profiles, result.news_identities, strict=True
    ):
        joined = item.bind(identity)
        assert joined.use == receipt.plan.language_use(identity.profile.use)
        assert item.coverage.absence == "unknown_not_unsupported"
    payload = collection_payload(
        result, receipt, expected_base=result.base, originals=originals, now=NOW
    )
    assert CompetitionBundle.model_validate_json(payload) == result
    assert b"original-synthetic-token" not in payload
    assert all(
        r.state in {"settled", "released"} and r.spent_usd_nano == 0
        for r in receipt.collection_receipts
    )


@pytest.mark.parametrize("scenario", ["unknown", "wrong-identity"])
def test_unknown_outcome_and_hard_identity_stops_are_preserved(scenario: str) -> None:
    expected = (
        ResearchCostUncertain if scenario == "unknown" else IgdbGameProfileSourceError
    )
    with pytest.raises(expected):
        graph(scenario)


@pytest.mark.parametrize(
    "change",
    ["missing", "duplicate", "identity", "request", "purpose", "value", "version"],
)
def test_saved_language_tampering_is_rejected(change: str) -> None:
    result, _, _, _ = graph()
    value: dict[str, Any] = result.model_dump(mode="json")
    languages = value["language_profiles"]
    if change == "missing":
        languages.pop()
    elif change == "duplicate":
        languages[1] = languages[0]
    elif change == "identity":
        languages[0]["identity_sha256"] = "a" * 64
    elif change == "request":
        languages[0]["request"]["igdb_id"] = 999
    elif change == "purpose":
        languages[0]["use"]["profile_use"]["export"] = False
    elif change == "value":
        languages[0]["coverage"]["rows"][0]["language"]["name"] = "Tampered"
    else:
        value["schema_version"] = "strategy_evidence_v3"
    with pytest.raises(ValidationError):
        CompetitionBundle.model_validate_json(json.dumps(value))


@pytest.mark.parametrize("cancel", [False, True])
def test_lost_language_receipt_still_cleans_token_and_retains_unknown(
    cancel: bool,
) -> None:
    current = language_plan()
    ledger = Ledger(current, fail=("games", "returned"), cancel=cancel)
    upstream = LanguageUpstream(ledger)
    expected = asyncio.CancelledError if cancel else ResearchCostUncertain
    with pytest.raises(expected):
        asyncio.run(
            source(upstream).acquire_language_profile(
                current, current.profiles[0], ledger, check=lambda: None
            )
        )
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    number = current.profiles[0].igdb_id
    assert ledger.rows[f"igdb-{number}-games"].state == "dispatched"
    assert ledger.rows[f"igdb-{number}-revoke"].state == "settled"


def test_language_cleanup_uncertainty_keeps_process_latch() -> None:
    current = language_plan()
    ledger = Ledger(current)
    upstream = LanguageUpstream(ledger)
    upstream.failure = "revoke"
    service = source(upstream)
    with pytest.raises(IgdbGameProfileSourceError):
        asyncio.run(
            service.acquire_language_profile(
                current, current.profiles[0], ledger, check=lambda: None
            )
        )
    calls = list(upstream.stages)
    with pytest.raises(IgdbGameProfileSourceError) as caught:
        asyncio.run(
            service.acquire_language_profile(
                current, current.profiles[0], ledger, check=lambda: None
            )
        )
    assert caught.value.category == "identity_cleanup_uncertain"
    assert upstream.stages == calls
    revoke = ledger.rows[f"igdb-{current.profiles[0].igdb_id}-revoke"]
    assert revoke.state == "dispatched"


def test_new_bundle_cannot_publish_against_old_query_receipts() -> None:
    result, receipt, originals, _ = graph()
    old_plan = CompetitionPlan.model_validate(
        {**receipt.plan.model_dump(), "version": "strategic-competition-plan-v7"}
    )
    old = CompetitionCollectionRun.model_validate(
        {
            **receipt.model_dump(),
            "plan": old_plan,
            "collection_receipts": tuple(
                item.model_copy(update={"call": call})
                for item, call in zip(
                    receipt.collection_receipts, old_plan.calls, strict=True
                )
            ),
        }
    )
    with pytest.raises(ValueError, match="publication binding"):
        collection_payload(
            result, old, expected_base=result.base, originals=originals, now=NOW
        )
