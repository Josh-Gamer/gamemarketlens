"""Unsafe attribution links exclude their rows, with identity and costs intact."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.igdb_opencritic_report import opencritic_run_data
from game_market_intel.sources.itad_projection import safe_url
from game_market_intel.sources.opencritic_critic import OpenCriticSourceError
from tools.verification.opencritic_fixtures import CriticFixture, CriticModel

if TYPE_CHECKING:
    from test_opencritic_report import selected, service
else:
    from tests.unit.test_opencritic_report import selected, service


@pytest.mark.parametrize(
    "url",
    [
        "http://reviews.example.org/old-review",
        "http://127.0.0.1/private",
        "javascript:alert(1)",
        "https://user:password@reviews.example.org/private",
        "https://reviews.example.org:8443/review",
        "https://reviews.example.org/%0Aprivate",
        "https://reviews.example.org/<script>",
        "https://reviews.example.org/review space",
        "https://reviews.example.org/\\private",
        "=HYPERLINK(private)",
        "",
    ],
)
def test_invalid_link_does_not_discard_other_evidence_or_reach_model(url: str) -> None:
    with pytest.raises(ValueError):
        safe_url(url)
    fixture, model = CriticFixture(), CriticModel()
    bad = fixture.review(99, 99, "EXCLUDED_LINK_PRIVATE_SENTINEL")
    bad["externalUrl"] = url
    fixture.high.insert(0, bad)
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    snapshot = result.snapshot
    assert snapshot.returned_review_count == 5
    assert snapshot.excluded_review_count == 1
    assert [row.outlet_id for row in snapshot.reviews] == [1, 2, 3, 4]
    assert snapshot.top_critic_average == 84.25
    assert snapshot.all_review_count == 25
    assert snapshot.top_critic_review_count == 12
    assert snapshot.coverage == "partial"
    assert snapshot.limitation == "opencritic_review_links_excluded"
    data, _ = opencritic_run_data(selected(fixture), result)
    assert "opencritic&#95;review&#95;links&#95;excluded" in data["rendered_markdown"]
    assert "EXCLUDED_LINK_PRIVATE_SENTINEL" not in json.dumps(data)
    assert "EXCLUDED_LINK_PRIVATE_SENTINEL" not in json.dumps(model.composite_requests)
    assert len(fixture.requests) == 3 and len(fixture.queries) == 1
    assert model.calls == ["extraction", "selection"]
    assert all(
        request.url.host == "opencritic-api.p.rapidapi.com"
        for request in fixture.requests
    )


def test_conflicting_game_is_not_hidden_by_an_invalid_link() -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.high[0]["game"] = {"id": 99}
    fixture.high[0]["externalUrl"] = "http://127.0.0.1/private"
    with pytest.raises(OpenCriticSourceError) as caught:
        asyncio.run(service(fixture, model).run(selected(fixture)))
    assert caught.value.category == "opencritic_identity_mismatch"
    assert caught.value.diagnostic == "review_game_id"
    assert len(fixture.requests) == 3
    assert not model.calls


def test_all_links_excluded_retains_metrics_without_quotes_or_opinion() -> None:
    fixture, model = CriticFixture(), CriticModel()
    for row in fixture.high + fixture.low:
        row["externalUrl"] = "http://127.0.0.1/private"
        row["snippet"] = "EXCLUDED_ALL_LINKS_SENTINEL"
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    assert result.snapshot.returned_review_count == 4
    assert result.snapshot.excluded_review_count == 4
    assert result.snapshot.reviews == ()
    assert result.snapshot.top_critic_average == 84.25
    assert result.snapshot.coverage == "partial"
    data, _ = opencritic_run_data(selected(fixture), result)
    selection = data["json_export"]["critic_evidence"]["selection"]
    assert selection == {"high": [], "low": [], "opinion": None, "opinion_fact_ids": []}
    assert "EXCLUDED_ALL_LINKS_SENTINEL" not in json.dumps(data)
    assert not model.composite_requests
    assert model.calls == ["extraction", "selection"]
    assert len(fixture.requests) == 3
