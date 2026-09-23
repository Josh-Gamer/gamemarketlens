"""Bounded surplus review rows and one fixed initial acceptance window."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_opencritic_config import opencritic_configuration
from game_market_intel.api.igdb_opencritic_report import opencritic_run_data
from game_market_intel.sources.opencritic_critic import OpenCriticSourceError
from tools.verification.opencritic_fixtures import NOW, CriticFixture, CriticModel

if TYPE_CHECKING:
    from test_opencritic_initial_root import initial_inputs
    from test_opencritic_report import profile_inputs, selected, service
else:
    from tests.unit.test_opencritic_initial_root import initial_inputs
    from tests.unit.test_opencritic_report import profile_inputs, selected, service


@pytest.mark.parametrize("page_size", [11, 20, 128])
def test_surplus_rows_are_counted_but_never_inspected_or_model_visible(
    page_size: int,
) -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.high = [
        fixture.review(i, 100 - i, "The invented paths reward exploration.")
        for i in range(1, 11)
    ]
    fixture.low = [
        fixture.review(i, i, "The invented journeys contain repetitive sections.")
        for i in range(11, 21)
    ]
    for page in (fixture.high, fixture.low):
        page.extend(
            {
                "game": {"id": 999},
                "snippet": "UNINSPECTED_PRIVATE_SENTINEL",
                "externalUrl": "http://127.0.0.1/never-fetch",
            }
            for _ in range(page_size - 10)
        )
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    snapshot = result.snapshot
    assert snapshot.returned_review_count == page_size * 2
    assert len(snapshot.reviews) == 10
    assert snapshot.excluded_review_count == page_size * 2 - 10
    assert [r.outlet_id for r in snapshot.reviews] == [
        1,
        2,
        3,
        4,
        5,
        11,
        12,
        13,
        14,
        15,
    ]
    assert snapshot.top_critic_average == 84.25
    assert snapshot.all_review_count == 25
    assert snapshot.top_critic_review_count == 12
    assert len(fixture.requests) == 3 and len(fixture.queries) == 1
    assert model.calls == ["extraction", "selection"]
    data, _ = opencritic_run_data(selected(fixture), result)
    assert "first ten returned entries per page" in data["rendered_markdown"]
    assert "UNINSPECTED_PRIVATE_SENTINEL" not in json.dumps(data)
    assert "UNINSPECTED_PRIVATE_SENTINEL" not in json.dumps(model.composite_requests)


def test_existing_json_array_bound_stops_before_second_review_page_or_model() -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.high = [{} for _ in range(129)]
    with pytest.raises(OpenCriticSourceError) as caught:
        asyncio.run(service(fixture, model).run(selected(fixture)))
    assert caught.value.category == "opencritic_response_invalid"
    assert len(fixture.requests) == 2 and not model.calls


@pytest.mark.parametrize(
    ("initial", "seconds", "accepted"),
    [
        (True, 7200, True),
        (True, 7201, False),
        (False, 3600, True),
        (False, 3601, False),
        (True, 0, False),
    ],
)
def test_fixed_window_does_not_widen_stored_scope(
    initial: bool, seconds: int, accepted: bool
) -> None:
    fixture = CriticFixture()
    values = initial_inputs(fixture) if initial else profile_inputs(fixture)
    profile = json.loads(values["GMI_BFF_RESEARCH_OPENCRITIC"])
    profile["end"] = (
        (NOW + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")
    )
    values["GMI_BFF_RESEARCH_OPENCRITIC"] = json.dumps(profile)
    if accepted:
        config = opencritic_configuration(values)
        assert config.starts_at == NOW
        assert config.ends_at == NOW + timedelta(seconds=seconds)
        assert config.opencritic is not None
        assert config.opencritic.max_generations == (1 if initial else 2)
    else:
        with pytest.raises(ValueError):
            opencritic_configuration(values)
    assert not fixture.requests and not fixture.queries
