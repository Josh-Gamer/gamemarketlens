"""Synthetic review diagnostics preserve rejection and the three-read ceiling."""

from __future__ import annotations

import asyncio
import copy
import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSourceError,
    project_opencritic,
)
from tools.verification.opencritic_fixtures import KEY, NOW, SENTINEL, CriticFixture


@pytest.mark.parametrize(
    ("path", "value", "code", "kind"),
    [
        ((), "PRIVATE_SENTINEL", "review_row", "string"),
        (("game",), [], "review_game", "array"),
        (("game", "id"), 99, "review_game_id", "integer"),
        (("Outlet",), [], "review_outlet", "array"),
        (("Outlet", "id"), "PRIVATE_SENTINEL", "review_outlet_id", "string"),
        (("Outlet", "name"), "<PRIVATE_SENTINEL>", "review_outlet_name", "string"),
        (("externalUrl",), "http://127.0.0.1/private", "review_external_url", "string"),
        (("score",), "PRIVATE_SENTINEL", "review_score", "string"),
        (("score",), 101, "review_score", "integer"),
        (("score",), True, "review_score", "boolean"),
        (("ScoreFormat",), [], "review_score_format", "array"),
        (("ScoreFormat", "name"), "<PRIVATE_SENTINEL>", "review_format_name", "string"),
        (
            ("ScoreFormat", "shortName"),
            "<PRIVATE_SENTINEL>",
            "review_format_short_name",
            "string",
        ),
        (("ScoreFormat", "isNumeric"), None, "review_format_numeric", "null"),
        (
            ("ScoreFormat", "isNumeric"),
            "PRIVATE_SENTINEL",
            "review_format_numeric",
            "string",
        ),
        (("ScoreFormat", "base"), "PRIVATE_SENTINEL", "review_format_base", "string"),
        (("ScoreFormat", "base"), 0, "review_format_base", "integer"),
        (("ScoreFormat", "base"), 1001, "review_format_base", "integer"),
        (
            ("ScoreFormat", "numDecimals"),
            "PRIVATE_SENTINEL",
            "review_format_decimals",
            "string",
        ),
        (("ScoreFormat", "numDecimals"), 7, "review_format_decimals", "integer"),
        (("npScore",), "PRIVATE_SENTINEL", "review_recommendation", "string"),
        (("npScore",), 1000001, "review_recommendation", "integer"),
        (("publishedDate",), "PRIVATE_SENTINEL", "review_published_date", "string"),
        (("Platforms",), "PRIVATE_SENTINEL", "review_platforms", "string"),
        (("snippet",), 42, "review_snippet", "integer"),
        (("language",), "<PRIVATE_SENTINEL>", "review_language", "string"),
    ],
)
def test_review_field_rejection_is_value_free_and_bounded(
    path: tuple[str, ...], value: Any, code: str, kind: str
) -> None:
    fixture = CriticFixture()
    row: Any = copy.deepcopy(fixture.high[0])
    target = row
    for key in path[:-1]:
        target = target[key]
    if path:
        target[path[-1]] = value
    else:
        row = value
    if code == "review_external_url":
        # The same unsafe-link negative now proves row exclusion, not widening.
        snapshot = project_opencritic(
            fixture.detail,
            [row],
            igdb_id=fixture.igdb_id,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
            expected_id=fixture.game_id,
            retrieved_at=NOW,
        )
        assert snapshot.reviews == ()
        assert snapshot.returned_review_count == snapshot.excluded_review_count == 1
        assert snapshot.coverage == "partial"
        assert snapshot.limitation == "opencritic_review_links_excluded"
        assert value not in snapshot.model_dump_json()
        assert not fixture.requests
    else:
        assert_rejection(fixture=fixture, high_page=[row], code=code, kind=kind)


@pytest.mark.parametrize(
    ("page", "code", "kind"),
    [
        ({"PRIVATE_SENTINEL": []}, "review_page_shape", "object"),
        ([None] * 129, "review_page_size", "array"),
    ],
)
def test_review_page_rejection_preserves_size_and_shape_limits(
    page: Any, code: str, kind: str
) -> None:
    fixture = CriticFixture()
    if code == "review_page_size":
        with pytest.raises(OpenCriticSourceError) as caught:
            project_opencritic(
                fixture.detail,
                page,
                igdb_id=fixture.igdb_id,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
                expected_id=fixture.game_id,
                retrieved_at=NOW,
            )
        assert caught.value.diagnostic == code
        assert caught.value.value_kind == kind
        assert not fixture.requests
    else:
        assert_rejection(fixture, page, code, kind)


def test_conflicting_duplicate_remains_rejected() -> None:
    fixture = CriticFixture()
    duplicate = copy.deepcopy(fixture.high[0])
    duplicate["snippet"] = "PRIVATE_SENTINEL"
    assert_rejection(
        fixture, [fixture.high[0], duplicate], "review_duplicate", "object"
    )


def assert_rejection(
    fixture: CriticFixture, high_page: Any, code: str, kind: str
) -> None:
    lines: list[str] = []
    admitted: list[bool] = []

    async def authorize() -> None:
        admitted.append(True)

    def handle(request: httpx.Request) -> httpx.Response:
        original = fixture.handle(request)
        if (
            request.url.path.startswith("/review/")
            and request.url.params["order"] == "desc"
        ):
            return httpx.Response(200, json=high_page)
        return original

    source = OpenCriticCriticSource(
        SecretStr(KEY),
        transport=httpx.MockTransport(handle),
        on_rejection=BffResearchObservation(lines.append).opencritic_rejected,
        utc_clock=lambda: NOW,
    ).for_execution(authorize)
    with pytest.raises(OpenCriticSourceError) as caught:
        asyncio.run(
            source.acquire(
                igdb_id=fixture.igdb_id,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
                expected_id=fixture.game_id,
                selection_method="resolve_from_detail",
            )
        )
    assert len(fixture.requests) == 3 and admitted == [True] * 3
    assert [request.url.path for request in fixture.requests] == [
        "/game/42",
        "/review/game/42",
        "/review/game/42",
    ]
    assert len(lines) == 1
    receipt = json.loads(lines[0])
    assert (
        receipt["event"],
        receipt["stage"],
        receipt["code"],
        receipt["value_kind"],
    ) == ("opencritic_rejected", "projection", code, kind)
    assert set(receipt) == {
        "receipt",
        "boot",
        "sequence",
        "utc",
        "event",
        "stage",
        "code",
        "value_kind",
    }
    assert caught.value.category == (
        "opencritic_identity_mismatch"
        if code == "review_game_id"
        else "opencritic_response_invalid"
    )
    combined = "".join(lines) + str(caught.value) + repr(caught.value) + repr(source)
    assert all(
        value not in combined for value in ("PRIVATE_", SENTINEL, KEY, fixture.title)
    )
