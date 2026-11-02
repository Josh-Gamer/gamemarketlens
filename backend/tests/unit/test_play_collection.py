"""Offline v2 profile acquisition, automatic binding and exact saved reopening."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.igdb_language_profile import LanguageProfileRequest
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    import test_language_collection as language
    from test_automatic_gamalytic_planning import gamalytic_policy
    from test_automatic_language_profile import language_document
    from test_automatic_news_binding import READY
    from test_automatic_research_planning import compile, context, target
    from test_competition_transport import Ledger, Upstream, source
    from test_igdb_competitive_profile import reference
    from test_igdb_language_support import row
    from test_news_competitor_binding import identity_payload
    from test_strategy_core import NOW
else:
    from tests.unit import test_language_collection as language
    from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
    from tests.unit.test_automatic_language_profile import language_document
    from tests.unit.test_automatic_news_binding import READY
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_competition_transport import Ledger, Upstream, source
    from tests.unit.test_igdb_competitive_profile import reference
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_news_competitor_binding import identity_payload
    from tests.unit.test_strategy_core import NOW


def play_plan(prior: CompetitionPlan | None = None) -> CompetitionPlan:
    return CompetitionPlan.model_validate(
        {
            **BASE_LANGUAGE_PLAN(prior).model_dump(),
            "version": "strategic-competition-plan-v9",
        }
    )


BASE_LANGUAGE_PLAN = language.language_plan


class PlayUpstream(language.LanguageUpstream):
    def handle(self, request: httpx.Request) -> httpx.Response:
        response = Upstream.handle(self, request)
        if not request.url.path.endswith("/games"):
            return response
        number = int(request.content.decode().split(";", 1)[0].split(" = ")[1])
        expected = LanguageProfileRequest(
            version="igdb-language-profile-request-v2", igdb_id=number
        )
        assert request.content.decode() == expected.query
        self.games.append(number)
        if number == 101 and self.scenario == "unavailable":
            return httpx.Response(503, json={"error": "synthetic upstream"})
        if number == 101 and self.scenario == "unknown":
            raise httpx.ReadTimeout("Synthetic unknown v2 response.")
        payload = identity_payload(number)
        if number == 100:
            payload["similar_games"] = [reference(n) for n in (101, 102, 103)]
        payload["language_supports"] = [{**row(), "game": number}]
        play = {
            "id": number,
            "game": number,
            "platform": {"id": 6, "name": "PC"},
            "offlinecoop": True,
            "offlinecoopmax": 2,
        }
        if self.scenario != "missing":
            payload["multiplayer_modes"] = (
                [False]
                if self.scenario == "malformed"
                else [play] * 65
                if self.scenario == "too-many"
                else [play]
            )
        if self.scenario == "wrong-identity":
            payload["id"] = number + 9000
        return httpx.Response(200, json=[payload])


@pytest.fixture
def play_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(language, "language_plan", play_plan)
    monkeypatch.setattr(language, "LanguageUpstream", PlayUpstream)


@pytest.mark.usefixtures("play_graph")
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
def test_collected_play_is_exact_and_independent_fields_survive(
    scenario: str, state: str
) -> None:
    bundle, receipt, originals, upstream = language.graph(scenario)
    assert bundle.schema_version == receipt.plan.collection_schema_version
    assert bundle.schema_version == "strategy_evidence_v7"
    assert bundle.base.evidence and bundle.histories
    assert upstream.games == [100, 101, 102]
    assert len(bundle.all_profiles) == (2 if scenario == "unavailable" else 3)
    assert bundle.news_identities is not None and bundle.language_profiles is not None
    for item, identity in zip(
        bundle.language_profiles, bundle.news_identities, strict=True
    ):
        saved = item.bind(identity)
        assert saved.request.version == "igdb-language-profile-request-v2"
        assert saved.use == receipt.plan.language_use(identity.profile.use)
        assert saved.coverage.state == "available"
        assert saved.multiplayer is not None and saved.multiplayer.state == state
    raw = collection_payload(
        bundle, receipt, expected_base=bundle.base, originals=originals, now=NOW
    )
    assert CompetitionBundle.model_validate_json(raw) == bundle
    assert all(
        r.state in {"settled", "released"} and r.spent_usd_nano == 0
        for r in receipt.collection_receipts
    )


@pytest.mark.usefixtures("play_graph")
@pytest.mark.parametrize("scenario", ["unknown", "wrong-identity"])
def test_unknown_cost_and_identity_remain_hard_stops(scenario: str) -> None:
    expected = (
        ResearchCostUncertain if scenario == "unknown" else IgdbGameProfileSourceError
    )
    with pytest.raises(expected):
        language.graph(scenario)


@pytest.mark.usefixtures("play_graph")
@pytest.mark.parametrize("change", ["version", "missing", "value", "query", "identity"])
def test_saved_play_cannot_be_downgraded_or_cross_bound(change: str) -> None:
    bundle, _, _, _ = language.graph()
    data: dict[str, Any] = bundle.model_dump(mode="json")
    item = data["language_profiles"][0]
    if change == "version":
        data["schema_version"] = "strategy_evidence_v6"
    elif change == "missing":
        item.pop("multiplayer")
    elif change == "value":
        item["multiplayer"]["rows"][0]["features"]["offlinecoopmax"] = 1
    elif change == "query":
        item["request"]["version"] = "igdb-language-profile-request-v1"
    else:
        item["identity_sha256"] = "f" * 64
    with pytest.raises(ValidationError):
        CompetitionBundle.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("game", [0, 1])
def test_automatic_play_selection_preserves_per_request_bounds(
    owner: int, game: int
) -> None:
    old = compile(
        gamalytic_policy(language_profile="igdb-language-profile-request-v1"),
        owner=owner,
        game=game,
    )
    new = compile(
        gamalytic_policy(language_profile="igdb-language-profile-request-v2"),
        owner=owner,
        game=game,
    )
    assert old.sha256 != new.sha256
    assert old.owner_user_id == new.owner_user_id
    assert old.attempt_id == new.attempt_id and old.request_sha256 == new.request_sha256
    assert old.reserved_usd_nano == new.reserved_usd_nano
    assert old.deadline_at == new.deadline_at and old.stages == new.stages
    assert old.budget.model_dump(exclude={"plan_sha256"}) == new.budget.model_dump(
        exclude={"plan_sha256"}
    )
    raw = originals(NOW)[game]
    prior, current = target(old, raw).plan, target(new, raw).plan
    assert prior is not None and current is not None
    assert current.version == "strategic-competition-plan-v9"
    assert current.source_calls == prior.source_calls
    assert current.source_response_bytes == prior.source_response_bytes
    assert current.reservation_usd_nano == prior.reservation_usd_nano
    assert current.calls[0].request_sha256 != prior.calls[0].request_sha256
    with pytest.raises(ValueError):
        new.require_bound(context(owner), old.policy, NOW)


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("missing", [False, True])
def test_saved_automatic_play_continues_with_owner_and_request_binding(
    owner: int, missing: bool
) -> None:
    captured = AutomaticNewsInput.capture(
        language_document(owner=owner, missing=missing, play=True)
    )
    binding = captured.prepare(context(owner), captured.execution.policy, now=READY)
    assert binding.plan is not None
    assert len(binding.plan.sources) == 4
    assert captured.bundle is not None and captured.bundle.language_profiles is not None
    assert captured.collection is not None
    assert captured.collection.plan.supports_play_structure
    assert captured.bundle.schema_version == "strategy_evidence_v7"
    for item in captured.bundle.language_profiles:
        assert item.multiplayer is not None
        assert item.multiplayer.state == ("unavailable" if missing else "available")
    with pytest.raises(ValueError):
        captured.prepare(context(owner + 1), captured.execution.policy, now=READY)
    payload = json.dumps(
        {
            "schema_version": "saved_strategic_research_v3",
            "artifact": {
                "analysis_id": "strategy-" + UUID(int=123).hex,
                "bundle": captured.bundle.model_dump(mode="json"),
            },
        }
    ).encode()
    hint = StoredStrategyPayload.capture(payload)
    assert hint.competition and hint.reports == (captured.target.original_report_id,)


@pytest.mark.parametrize("cancel", [False, True])
def test_lost_play_receipt_preserves_unknown_dispatch_and_token_cleanup(
    cancel: bool,
) -> None:
    plan = play_plan()
    ledger = Ledger(plan, fail=("games", "returned"), cancel=cancel)
    upstream = PlayUpstream(ledger)
    expected = asyncio.CancelledError if cancel else ResearchCostUncertain
    with pytest.raises(expected):
        asyncio.run(
            source(upstream).acquire_language_profile(
                plan, plan.profiles[0], ledger, check=lambda: None
            )
        )
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    number = plan.profiles[0].igdb_id
    assert ledger.rows[f"igdb-{number}-games"].state == "dispatched"
    assert ledger.rows[f"igdb-{number}-revoke"].state == "settled"
