"""Initial root binding is resolved from one real selection/detail, offline here."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_opencritic_config import opencritic_configuration
from game_market_intel.api.igdb_opencritic_report import opencritic_run_data
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticInitialScope,
    OpenCriticSourceError,
)
from tools.verification.opencritic_fixtures import NOW, CriticFixture, CriticModel

if TYPE_CHECKING:
    from test_opencritic_boundaries import NoCrossIdFixture
    from test_opencritic_report import (
        OWNER,
        binding,
        profile_inputs,
        selected,
        service,
    )
else:
    from tests.unit.test_opencritic_boundaries import NoCrossIdFixture
    from tests.unit.test_opencritic_report import (
        OWNER,
        binding,
        profile_inputs,
        selected,
        service,
    )


def initial_scope(fixture: CriticFixture) -> OpenCriticInitialScope:
    return OpenCriticInitialScope(
        igdb_id=fixture.igdb_id,
        steam_app_id=fixture.app_id,
        opencritic_game_id=fixture.game_id,
        selection_method="resolve_from_detail",
    )


def initial_inputs(fixture: CriticFixture) -> dict[str, str]:
    values = profile_inputs(fixture)
    profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
    profile["critic"].update(
        binding=initial_scope(fixture).model_dump(mode="json"),
        max_generations=1,
        max_source_requests=3,
    )
    values["GMI_BFF_RESEARCH_OPENCRITIC"] = json.dumps(profile)
    return values


@pytest.mark.parametrize("missing", ["neither", "igdb", "opencritic", "both"])
def test_first_detail_resolves_method_and_actual_revision(missing: str) -> None:
    fixture = NoCrossIdFixture() if missing in {"igdb", "both"} else CriticFixture()
    if missing in {"opencritic", "both"}:
        fixture.detail.pop("steamId")
    model = CriticModel()
    request = selected(fixture).model_copy(update={"research_object_revision": 7})
    scope = initial_scope(fixture)
    result = asyncio.run(service(fixture, model, confirmed=scope).run(request))
    resolved = result.snapshot.binding
    assert resolved.selection_revision == 7
    assert resolved.igdb_id == fixture.igdb_id
    assert resolved.opencritic_game_id == fixture.game_id
    assert resolved.steam_app_id == (
        None if missing in {"igdb", "both"} else fixture.app_id
    )
    assert resolved.selection_method == (
        "official_steam_cross_id"
        if missing == "neither"
        else "author_confirmed_candidate"
    )
    assert len(fixture.queries) == 1 and len(fixture.requests) == 3
    assert model.calls == ["extraction", "selection"]
    assert [request.url.path for request in fixture.requests] == [
        f"/game/{fixture.game_id}",
        f"/review/game/{fixture.game_id}",
        f"/review/game/{fixture.game_id}",
    ]
    data, descriptor = opencritic_run_data(request, result)
    assert descriptor.binding == resolved
    assert "resolve_from_detail" not in json.dumps(data)
    assert descriptor.binding.contract == scope.contract


@pytest.mark.parametrize(
    "change",
    [
        {"steamId": "999"},
        {"steamId": 123456},
        {"name": "Clockwork Orchard Remastered"},
        {"type": "DLC"},
        {"id": 43},
    ],
)
def test_initial_scope_never_overrides_conflicting_detail(
    change: dict[str, Any],
) -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.detail.update(change)
    with pytest.raises(OpenCriticSourceError):
        asyncio.run(
            service(fixture, model, confirmed=initial_scope(fixture)).run(
                selected(fixture)
            )
        )
    assert len(fixture.requests) == 1
    assert not model.calls


def test_initial_scope_rejects_conflicting_igdb_before_critic() -> None:
    fixture, model = CriticFixture(), CriticModel()
    scope = initial_scope(fixture).model_copy(update={"steam_app_id": 999})
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(service(fixture, model, confirmed=scope).run(selected(fixture)))
    assert len(fixture.queries) == 1
    assert not fixture.requests and not model.calls


def test_initial_scope_is_not_a_child_binding_or_stored_provenance() -> None:
    fixture, model = CriticFixture(), CriticModel()
    scope = initial_scope(fixture)
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(
            service(fixture, model, confirmed=scope).run(
                selected(fixture), expected_binding=binding(fixture)
            )
        )
    assert not fixture.queries and not fixture.requests and not model.calls
    with pytest.raises(ValidationError):
        OpenCriticBinding.model_validate_json(scope.model_dump_json(), strict=True)


def test_configuration_accepts_actual_selection_once_and_freezes_it() -> None:
    fixture = CriticFixture()
    values = initial_inputs(fixture)
    config = opencritic_configuration(values)
    gate = ControlledResearchAdmission(config, lambda: NOW)
    gate.search(OWNER, fixture.title, "en", (None, None, None))
    request = selected(fixture).model_copy(update={"research_object_revision": 9})
    execution = gate.select(OWNER, "igdb_opencritic_critic_evidence", request)
    assert execution.revision == 9
    gate.consume_source_attempt(OWNER)
    gate.check_selection(execution, "igdb_opencritic_critic_evidence", request)
    with pytest.raises(ResearchCostUnavailable):
        gate.check_selection(
            execution,
            "igdb_opencritic_critic_evidence",
            request.model_copy(update={"research_object_revision": 10}),
        )
    with pytest.raises(ResearchCostUnavailable):
        gate.consume_source_attempt(OWNER)
    with pytest.raises(ResearchCostUnavailable):
        gate.select(
            OWNER,
            "igdb_opencritic_critic_evidence",
            request.model_copy(update={"igdb_id": 999}),
        )
    with pytest.raises(ResearchCostUnavailable):
        gate.search(OWNER, "Another game", "en", (None, None, None))
    profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
    profile["critic"].update(max_generations=4, max_source_requests=12)
    values["GMI_BFF_RESEARCH_OPENCRITIC"] = json.dumps(profile)
    with pytest.raises(ValueError):
        opencritic_configuration(values)


@pytest.mark.parametrize("attempts", [2, 3])
def test_explicit_initial_retry_count_stops_at_configured_limit(attempts: int) -> None:
    fixture = CriticFixture()
    values = initial_inputs(fixture)
    profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
    profile["critic"].update(max_generations=attempts, max_source_requests=attempts * 3)
    values["GMI_BFF_RESEARCH_OPENCRITIC"] = json.dumps(profile)
    gate = ControlledResearchAdmission(opencritic_configuration(values), lambda: NOW)
    for _ in range(attempts):
        gate.consume_source_attempt(OWNER)
    with pytest.raises(ResearchCostUnavailable):
        gate.consume_source_attempt(OWNER)
    assert not fixture.requests and not fixture.queries


def test_successful_initial_publication_stops_remaining_attempts() -> None:
    fixture = CriticFixture()
    values = initial_inputs(fixture)
    profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
    profile["critic"].update(max_generations=3, max_source_requests=9)
    values["GMI_BFF_RESEARCH_OPENCRITIC"] = json.dumps(profile)
    gate = ControlledResearchAdmission(opencritic_configuration(values), lambda: NOW)
    gate.consume_source_attempt(OWNER)
    gate.remember_parent(OWNER, OWNER, "report-0123456789ab", "synthetic-scope")
    with pytest.raises(ResearchCostUnavailable):
        gate.consume_source_attempt(OWNER)
    assert not fixture.requests and not fixture.queries


def test_initial_scope_rejects_guessed_revision_and_missing_method() -> None:
    raw = initial_scope(CriticFixture()).model_dump(mode="json")
    raw["selection_revision"] = 1
    with pytest.raises(ValidationError):
        OpenCriticInitialScope.model_validate_json(json.dumps(raw), strict=True)
    raw.pop("selection_revision")
    raw.pop("selection_method")
    with pytest.raises(ValidationError):
        OpenCriticInitialScope.model_validate_json(json.dumps(raw), strict=True)
