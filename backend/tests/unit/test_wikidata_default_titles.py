"""Default-language names survive discovery, preparation and Steam validation."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_neutral_identity import prepare_neutral
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.wikidata import _match_enrichment_projections
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
    WikidataStage,
)
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.steam_cross_id import wikidata_steam_cross_id
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)

if TYPE_CHECKING:
    import test_joint_steam_supplement as supplement
    import test_neutral_trial_entry as entry
    import test_research_trial_policy as fixtures
    from test_private_research_identity import Wiki
else:
    from tests.unit import test_joint_steam_supplement as supplement
    from tests.unit import test_neutral_trial_entry as entry
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_private_research_identity import Wiki


class DefaultLanguageWiki(Wiki):
    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        result = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        payload = json.loads(result.body)
        entity = payload["entities"]["Q42"]
        entity["labels"] = {
            "en": {"language": "en", "value": "Clockwork Orchard"},
            "mul": {"language": "mul", "value": "Clockwork Orchard"},
        }
        entity["aliases"] = {
            "en": [{"language": "en", "value": "Clockwork Orchard"}],
            "mul": [{"language": "mul", "value": "CLOCKWORK ORCHARD Δ"}],
        }
        if language != "en":
            entity["labels"][language] = {"language": language, "value": "发条果园"}
            entity["aliases"][language] = [{"language": language, "value": "果园"}]
        body = json.dumps(payload).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_default_language_title_keeps_exact_steam_chain(
    monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    monkeypatch.setattr(entry, "Wiki", DefaultLanguageWiki)
    chosen = fixtures.candidate(external=(("Steam", "124"),)).model_copy(
        update={"entity_class": "remake"}
    )

    def candidate(*, external: tuple[tuple[str, str], ...] = ()) -> IdentityCandidate:
        return chosen

    monkeypatch.setattr(fixtures, "candidate", candidate)
    admission = entry.PreparedAdmission()
    selected = entry.selection().model_copy(update={"language": language})
    result = asyncio.run(
        prepare_neutral(
            entry.runtime(admission, "both_conflict"), fixtures.OWNER, selected
        )
    )
    steam = result.steam_candidate
    assert steam is not None
    assert steam.binding.provider_id == "124"
    assert steam.binding.evidence_references == ("wikidata:Q42/steam:124",)
    assert "CLOCKWORK ORCHARD Δ" in steam.binding.verified_title_aliases
    assert ("igdb", "identity_conflict") in {
        (row.stream, row.reason) for row in result.binding_exclusions
    }
    scope = admission.scopes[-1]
    assert wikidata_steam_cross_id(scope.bindings, None)
    saved = JointScope.model_validate_json(scope.model_dump_json())
    assert saved.sha256 == scope.sha256
    assert wikidata_steam_cross_id(saved.bindings, None)
    page = supplement.PAGE.replace("123456", "124").replace(
        "Clockwork Orchard", "CLOCKWORK ORCHARD Δ"
    )
    parsed = project_steam_store_html(
        page,
        steam_app_id=124,
        expected_title=steam.title,
        retrieved_at=fixtures.NOW,
        allow_title_case_variants=True,
        verified_title_aliases=steam.binding.verified_title_aliases,
    )
    assert parsed.validated_title == "CLOCKWORK ORCHARD Δ"
    for invalid in (
        page.replace("/app/124/", "/app/999/"),
        page.replace("CLOCKWORK ORCHARD Δ", "Other Game Δ"),
    ):
        with pytest.raises(SteamStoreHtmlProjectionError):
            project_steam_store_html(
                invalid,
                steam_app_id=124,
                expected_title=steam.title,
                retrieved_at=fixtures.NOW,
                allow_title_case_variants=True,
                verified_title_aliases=steam.binding.verified_title_aliases,
            )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_enrichment_requests_default_language_in_same_bounded_call(
    language: str,
) -> None:
    class Capture(HttpxWikidataIdentityClient):
        async def _request(
            self,
            stage: WikidataStage,
            params: tuple[tuple[str, str], ...],
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            assert stage == "match_enrichment"
            assert dict(params)["languages"] == (
                "en|mul" if language == "en" else f"{language}|en|mul"
            )
            assert dict(params)["ids"] == "Q42"
            assert timeout_seconds == 8
            return await DefaultLanguageWiki("both_conflict").get_match_entities(
                ("Q42",), language, timeout_seconds=timeout_seconds
            )

    response = asyncio.run(
        Capture().get_match_entities(("Q42",), language, timeout_seconds=8)
    )
    rows, omitted, failures = _match_enrichment_projections(
        json.loads(response.body), ("Q42",), language
    )
    assert omitted == 0 and failures == ()
    assert "CLOCKWORK ORCHARD Δ" in rows[0].titles


@pytest.mark.parametrize("field", ["labels", "aliases"])
@pytest.mark.parametrize("kind", ["four_languages", "third_without_mul"])
def test_default_language_does_not_allow_unbounded_language_maps(
    field: str, kind: str
) -> None:
    response = asyncio.run(
        DefaultLanguageWiki("steam").get_match_entities(
            ("Q42",), "zh-CN", timeout_seconds=8
        )
    )
    payload = json.loads(response.body)
    mapping = payload["entities"]["Q42"][field]
    value = {"language": "fr", "value": "Another name"}
    mapping["fr"] = value if field == "labels" else [value]
    if kind == "third_without_mul":
        del mapping["mul"]
    rows, omitted, failures = _match_enrichment_projections(payload, ("Q42",), "zh-CN")
    assert rows == () and omitted == 1
    assert len(failures) == 1 and failures[0].stage == field
