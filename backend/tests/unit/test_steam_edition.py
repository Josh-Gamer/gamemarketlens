"""A later Steam edition remains explicit and never replaces the main game."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_selected_product_identity import (
    SelectedProductIdentityAdapter,
)
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.research_reports.joint_contract import JointScope, Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_bundle import SingleGameBundleProof
from game_market_intel.research_reports.steam_edition import SteamEdition
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_private_source_failures as service
    import test_wikidata_critic_binding as critic
else:
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_wikidata_critic_binding as critic

TITLE = "Clockwork Orchard Complete Edition"


def edition() -> SteamEdition:
    proof = SingleGameBundleProof(1951, 123456, 1950, (1952,))
    return SteamEdition(
        igdb_id="1951",
        title=TITLE,
        steam_app_id=123456,
        evidence_references=proof.references,
    )


def bundle(game_id: int = 1951, steam: str = "123456") -> dict[str, Any]:
    return {
        "id": game_id,
        "name": TITLE,
        "game_type": {"type": "Bundle"},
        "external_games": [{"uid": steam, "external_game_source": {"name": "Steam"}}],
    }


@pytest.mark.parametrize("ambiguous", [False, True])
def test_generic_reverse_relationship_preserves_main(ambiguous: bool) -> None:
    adapter = SelectedProductIdentityAdapter()
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1950)
    row = {
        "id": 1950,
        "name": "Clockwork Orchard",
        "game_type": {"type": "Remake"},
        "bundles": [bundle(), bundle(1953, "555")] if ambiguous else [bundle()],
    }
    result = adapter.project_candidates([row], request, evaluation_instant=0)
    assert result[0].canonical_title == "Clockwork Orchard"
    assert result[0].source_game_id == 1950
    assert result[0].external_ids == ()
    if ambiguous:
        assert adapter.steam_edition is None
    else:
        assert adapter.steam_edition is not None
        assert adapter.steam_edition.source_game_id == 1951
    query = adapter.build_query(request)
    assert "bundles.external_games.uid" in query and "where id = 1950;" in query


def admission() -> service.Admission:
    result = service.Admission()
    wiki, media = critic.bind()
    rows = tuple(
        b.model_copy(update={"evidence_references": edition().evidence_references})
        if b.stream in {"steam_store", "steam_reviews"}
        else wiki
        if b.stream == "wikidata"
        else media
        if b.stream == "opencritic"
        else b
        for b in result.scope.bindings
    )
    result.scope = JointScope.model_validate(
        result.scope.model_copy(
            update={"steam_edition": edition(), "bindings": rows}
        ).model_dump()
    )
    return result


class EditionFixtures(JointFixtures):
    def __init__(self, conflict: bool) -> None:
        super().__init__()
        self.store.html = self.store.html.replace(
            self.critic.title, "Unrelated Product" if conflict else TITLE
        )
        self.itad.info["title"] = TITLE
        self.itad.lookup["game"]["title"] = TITLE
        self.critic.detail.pop("steamId", None)

    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await inner.handle_async_request(request)
            if stream == "igdb" and request.url.host == "api.igdb.com":
                await response.aread()
                rows = response.json()
                rows[0]["external_games"] = []
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize("conflict", [False, True])
def test_edition_store_and_price_do_not_replace_main_critic(conflict: bool) -> None:
    fixture = EditionFixtures(conflict)
    result, _, _ = service.run(fixture, admission())
    assert isinstance(result, JointReportExport)
    assert result.report.research_object.title == "Clockwork Orchard"
    assert result.report.research_object.canonical_source_id == "1950"
    assert result.critic_evidence is not None
    assert result.critic_evidence.projection.binding.opencritic_game_id == 42
    assert result.critic_evidence.projection.binding.steam_app_id is None
    assert result.critic_evidence.projection.title == "Clockwork Orchard"
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    for section in result.report.sections:
        if section.section_id in {
            "executive_summary",
            "player_feedback_themes",
            "pricing_and_promotions",
        }:
            assert TITLE in (section.limitation or "")
    assert TITLE in result.markdown
    if conflict:
        assert result.pricing is None
        assert not fixture.store.review_arrivals
        for stream in ("steam_store", "steam_reviews", "itad"):
            assert next(o for o in result.outcomes if o.stream == stream).reason == (
                "identity_conflict"
            )
    else:
        assert result.pricing is not None
        assert result.pricing.title == TITLE
        assert result.pricing.binding.igdb_id == 1951
        assert result.pricing.binding.steam_app_id == 123456
        assert fixture.store.review_arrivals


def test_selected_single_game_bundle_collects_its_own_product() -> None:
    class BundleFixtures(JointFixtures):
        def transport(self, stream: Stream) -> httpx.MockTransport:
            inner = super().transport(stream)

            async def wire(request: httpx.Request) -> httpx.Response:
                response = await inner.handle_async_request(request)
                if stream == "igdb" and request.url.host == "api.igdb.com":
                    await response.aread()
                    rows = response.json()
                    rows[0]["game_type"] = {"type": "Bundle"}
                    return httpx.Response(200, json=rows)
                return response

            return httpx.MockTransport(wire)

    current = service.Admission()
    raw = current.scope.model_dump()
    raw["bindings"][0].update(
        game_type="single_game_bundle",
        edition="selected_edition",
        evidence_references=SingleGameBundleProof(
            1950, 123456, 1951, (1952,)
        ).references,
    )
    current.scope = JointScope.model_validate(raw)
    result, _, _ = service.run(BundleFixtures(), current)
    assert isinstance(result, JointReportExport)
    assert result.pricing is not None and result.pricing.binding.igdb_id == 1950
    assert "one game and its own add-ons" in result.markdown
    assert "Windows base game" not in result.markdown
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result


def test_edition_cannot_assert_a_different_base_or_steam() -> None:
    scope = admission().scope.model_dump()
    scope["steam_edition"]["evidence_references"] = SingleGameBundleProof(
        1951, 123456, 999, (1952,)
    ).references
    with pytest.raises(ValidationError):
        JointScope.model_validate(scope)
