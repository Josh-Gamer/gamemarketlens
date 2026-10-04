"""Provider-derived aliases and Chinese subtitles do not relax exact identities."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.identity.wikidata import WikidataIdentityServiceError
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
)
from game_market_intel.research_reports.joint_contract import JointBinding
from game_market_intel.research_reports.trial_policy import TrialSelection, trial_scope
from game_market_intel.sources.source_title_aliases import retained_title_aliases
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)

if TYPE_CHECKING:
    import test_edition_base as edition
    import test_edition_bindings as bindings
    import test_joint_steam_supplement as supplement
    import test_research_trial_policy as trial
    import test_wikidata_identity as wiki
else:
    from tests.unit import test_edition_base as edition
    from tests.unit import test_edition_bindings as bindings
    from tests.unit import test_joint_steam_supplement as supplement
    from tests.unit import test_research_trial_policy as trial
    from tests.unit import test_wikidata_identity as wiki


def test_aliases_require_the_exact_official_binding_and_roundtrip() -> None:
    selected = trial.candidate(external=(("Steam", "123456"),)).model_copy(
        update={"alternative_titles": ("CLOCKWORK ORCHARD Δ",)}
    )
    scope = trial_scope(
        TrialSelection(igdb_id=1950, selected_title="Clockwork Orchard", language="en"),
        selected,
        revision=1,
        window=trial.window(),
        now=trial.NOW,
        use_versions=(),
    )
    steam = next(row for row in scope.bindings if row.stream == "steam_store")
    assert steam.verified_title_aliases == ("CLOCKWORK ORCHARD Δ",)
    assert steam.provider_id == "123456"
    assert all(
        not row.verified_title_aliases
        for row in scope.bindings
        if row.stream != "steam_store"
    )
    assert (
        type(scope).model_validate_json(scope.model_dump_json()).sha256 == scope.sha256
    )
    empty = steam.model_copy(update={"verified_title_aliases": ()}).model_dump()
    assert "verified_title_aliases" not in empty
    assert JointBinding.model_validate(empty).model_dump() == empty
    for mutation in (
        {"method": "author_confirmed_candidate"},
        {"stream": "steam_reviews"},
        {"verified_title_aliases": ("",)},
        {"verified_title_aliases": ("One", "ONE")},
        {"verified_title_aliases": ("x" * 181,)},
        {"verified_title_aliases": tuple(str(i) for i in range(13))},
    ):
        with pytest.raises(ValidationError):
            JointBinding.model_validate({**steam.model_dump(), **mutation})


@pytest.mark.parametrize("own_app", [False, True])
def test_aliases_follow_the_actual_base_or_edition_subject(own_app: bool) -> None:
    row = edition.identity_row()
    row["alternative_names"] = [{"name": "Clockwork Deluxe"}]
    row["version_parent"]["alternative_names"] = [{"name": "Clockwork Base"}]
    if own_app:
        row["external_games"] = [
            {"uid": "654321", "external_game_source": {"name": "Steam"}}
        ]
    scope = bindings.scoped(row)
    steam = next(item for item in scope.bindings if item.stream == "steam_store")
    assert steam.verified_title_aliases == (
        ("Clockwork Deluxe",) if own_app else ("Clockwork Base",)
    )


@pytest.mark.parametrize("mutation", ["none", "wrong_app", "wrong_title", "no_alias"])
def test_delta_alias_still_requires_exact_app_and_record_title(mutation: str) -> None:
    page = supplement.PAGE.replace("Clockwork Orchard", "CLOCKWORK ORCHARD Δ")
    aliases: tuple[str, ...] = ("CLOCKWORK ORCHARD Δ",)
    if mutation == "wrong_app":
        page = page.replace("app/123456/", "app/654321/")
    elif mutation == "wrong_title":
        page = page.replace("CLOCKWORK ORCHARD Δ", "Clockwork Orchard Deluxe")
    elif mutation == "no_alias":
        aliases = ()

    def project() -> Any:
        return project_steam_store_html(
            page,
            steam_app_id=123456,
            expected_title="Clockwork Orchard",
            retrieved_at=trial.NOW,
            allow_title_case_variants=True,
            verified_title_aliases=aliases,
        )

    if mutation == "none":
        assert project().validated_title == "CLOCKWORK ORCHARD Δ"
    else:
        with pytest.raises(SteamStoreHtmlProjectionError):
            project()


def test_alias_projection_is_bounded_and_never_invents_spellings() -> None:
    assert retained_title_aliases((" Delta ", "DELTA", "Δ", "bad\nname", "")) == (
        "Delta",
        "Δ",
    )
    assert len(retained_title_aliases(tuple(str(i) for i in range(20)))) == 12
    assert retained_title_aliases(("x" * 181,)) == ()


class TitleSearchClient(HttpxWikidataIdentityClient):
    def __init__(self, enabled: bool = True) -> None:
        super().__init__(title_search=enabled)
        self.requests: list[dict[str, str]] = []

    async def _request(
        self,
        stage: Any,
        params: tuple[tuple[str, str], ...],
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        assert stage == "search" and timeout_seconds == 5
        self.requests.append(dict(params))
        return wiki._response({"query": {"search": []}})


@pytest.mark.parametrize(
    "query,enabled,action",
    [
        ("食蛇者", True, "query"),
        ("食蛇者", False, "wbsearchentities"),
        ("Metal Gear Solid Δ", True, "wbsearchentities"),
    ],
)
def test_chinese_recall_replaces_one_search_slot(
    query: str,
    enabled: bool,
    action: str,
) -> None:
    client = TitleSearchClient(enabled)
    asyncio.run(client.search_entities(query, "en", timeout_seconds=5))
    assert len(client.requests) == 1
    params = client.requests[0]
    assert params["action"] == action
    if action == "query":
        assert params == {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "list": "search",
            "srsearch": 'inlabel:"食蛇者"',
            "srnamespace": "0",
            "srlimit": "5",
            "srprop": "",
            "srinfo": "",
            "uselang": "en",
            "maxlag": "5",
        }


def test_query_operators_cannot_escape_the_literal_phrase() -> None:
    client = TitleSearchClient()
    asyncio.run(client.search_entities('食蛇者" OR * @en', "zh", timeout_seconds=5))
    phrase = client.requests[0]["srsearch"]
    assert phrase.count('"') == 2
    assert "*" not in phrase and "@" not in phrase


def test_subtitle_qids_are_enriched_without_combining_original_and_remake() -> None:
    original = wiki._match_entity("Q101", igdb_game_id="101")
    remake = wiki._match_entity("Q102", igdb_game_id="102")
    original["labels"]["en"]["value"] = "Synthetic Original: Snake Eater"
    remake["labels"]["en"]["value"] = "Synthetic Delta: Snake Eater"
    client = wiki.FakeClient(
        wiki._response(
            {
                "query": {
                    "search": [
                        {"ns": 0, "title": "Q101"},
                        {"ns": 0, "title": "Q102"},
                    ]
                }
            }
        ),
        wiki._response({"entities": {"Q101": original, "Q102": remake}}),
    )
    result = wiki._resolve_for_matching(client, game_name="食蛇者")
    assert [row.display_title for row in result.data.candidates] == [
        "Synthetic Original: Snake Eater",
        "Synthetic Delta: Snake Eater",
    ]
    assert [row.igdb_game_ids for row in result.match_enrichments] == [
        ("101",),
        ("102",),
    ]
    assert [(call[0], call[1]) for call in client.calls] == [
        ("search", "食蛇者"),
        ("match_enrichment", ("Q101", "Q102")),
    ]


@pytest.mark.parametrize(
    "payload",
    [
        {"query": {"search": [{"ns": 0, "title": f"Q{i}"} for i in range(1, 7)]}},
        {"query": {"search": {}}},
        {"query": None},
    ],
)
def test_subtitle_search_keeps_the_five_row_envelope(payload: Any) -> None:
    client = wiki.FakeClient(wiki._response(payload))
    with pytest.raises(WikidataIdentityServiceError):
        wiki._resolve_for_matching(client, game_name="食蛇者")
    assert len(client.calls) == 1


def test_invalid_search_rows_never_expand_exact_enrichment_ids() -> None:
    client = wiki.FakeClient(
        wiki._response(
            {
                "query": {
                    "search": [
                        {"ns": 0, "title": "Q101"},
                        {"ns": 0, "title": "Q101"},
                        {"ns": 120, "title": "Q102"},
                        {"ns": False, "title": "Q103"},
                        {"ns": 0, "title": "https://example.test/"},
                    ]
                }
            }
        ),
        wiki._response({"entities": {"Q101": wiki._match_entity("Q101")}}),
    )
    result = wiki._resolve_for_matching(client, game_name="食蛇者")
    assert len(result.data.candidates) == 1
    assert client.calls[1][1] == ("Q101",)
    assert any(row.category == "identity_partial" for row in result.warnings)


def test_missing_enrichment_never_exposes_qids_as_game_titles() -> None:
    client = wiki.FakeClient(
        wiki._response({"query": {"search": [{"ns": 0, "title": "Q101"}]}}),
        wiki._response({"entities": {}}),
    )
    result = wiki._resolve_for_matching(client, game_name="食蛇者")
    assert result.data.candidates == ()
    assert any(row.category == "identity_partial" for row in result.warnings)
