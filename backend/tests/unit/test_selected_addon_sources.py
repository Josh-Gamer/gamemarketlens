"""Selected add-ons keep their own exact source identities."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import JointBinding, JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSourceError,
    project_opencritic,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from tools.verification.itad_fixtures import KEY, NOW, ItadFixture
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_private_research_identity as identity
    import test_private_source_failures as service
    import test_research_trial_policy as policy
    from test_backend_selected_igdb_wikidata_report_api import _item_value, _statement
    from test_research_trial_transport import Admission
else:
    from tests.integration.test_backend_selected_igdb_wikidata_report_api import (
        _item_value,
        _statement,
    )
    from tests.unit import test_private_research_identity as identity
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_research_trial_policy as policy
    from tests.unit.test_research_trial_transport import Admission


class AddonWiki(identity.Wiki):
    def __init__(self, instance: str, conflict: bool) -> None:
        super().__init__("igdb_conflict" if conflict else "igdb")
        self.instance = instance

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        response = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        raw = json.loads(response.body)
        raw["entities"]["Q42"]["claims"]["P31"] = [
            _statement("P31", "wikibase-item", _item_value(self.instance))
        ]
        body = json.dumps(raw).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


@pytest.mark.parametrize("instance", ["Q209163", "Q1066707", "Q5"])
@pytest.mark.parametrize("selected", ["base_game", "dlc", "expansion", "episode"])
@pytest.mark.parametrize("conflict", [False, True])
def test_addon_entity_requires_selected_addon_and_own_cross_id(
    instance: str, selected: str, conflict: bool
) -> None:
    current = identity.scope()
    current = current.model_copy(
        update={
            "bindings": tuple(
                b.model_copy(update={"game_type": selected})
                if b.stream == "igdb"
                else b
                for b in current.bindings
            )
        }
    )
    wiki, admission = AddonWiki(instance, conflict), Admission()

    async def run() -> tuple[JointBinding, ...]:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission), policy.OWNER, wiki
        )
        await transport.begin()
        try:
            return await selected_wikidata_binding(transport, wiki, current, "Q42")
        finally:
            await transport.close()

    if instance == "Q5" or selected == "base_game" or conflict:
        with pytest.raises(JointStop, match="identity_conflict"):
            asyncio.run(run())
    else:
        result = asyncio.run(run())
        assert result[0].evidence_references == ("wikidata:Q42/igdb:1950",)


@pytest.mark.parametrize("allowed", [False, True])
@pytest.mark.parametrize("kind", ["dlc", "package"])
@pytest.mark.parametrize("conflict", [False, True])
def test_itad_addon_keeps_exact_product_and_excludes_packages(
    allowed: bool, kind: str, conflict: bool
) -> None:
    fixture = ItadFixture()
    fixture.info["type"] = kind
    if conflict:
        fixture.info["appid"] = fixture.app_id + 1
    source = ItadPriceSource(
        SecretStr(KEY),
        transport=httpx.MockTransport(fixture.handle),
        utc_clock=lambda: NOW,
    )
    task = source.acquire(
        igdb_id=1942,
        steam_app_id=fixture.app_id,
        title=fixture.title,
        revision=1,
        allow_addon=allowed,
    )
    if allowed and kind == "dlc" and not conflict:
        assert asyncio.run(task).binding.steam_app_id == fixture.app_id
        assert len(fixture.requests) == 3
    else:
        with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
            asyncio.run(task)
        assert len(fixture.requests) == 2


@pytest.mark.parametrize(
    "selected,critic_type",
    [
        ("dlc", "DLC"),
        ("expansion", "EXPANSION"),
        ("episode", "EPISODE"),
        ("remake", "REMAKE"),
        ("remaster", "REMASTER"),
    ],
)
def test_joint_collection_and_saved_roundtrip_keep_selected_type(
    monkeypatch: pytest.MonkeyPatch, selected: str, critic_type: str
) -> None:
    fixture, admission = JointFixtures(), service.Admission()
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": tuple(
                b.model_copy(update={"game_type": selected})
                if b.stream == "igdb"
                else b
                for b in admission.scope.bindings
            )
        }
    )
    original = fixture.itad.bound_payload

    def payload() -> list[dict[str, Any]]:
        result = original()
        result[0]["game_type"] = {
            "type": "DLC" if selected == "dlc" else selected.title()
        }
        return result

    monkeypatch.setattr(fixture.itad, "bound_payload", payload)
    fixture.critic.detail["type"] = critic_type
    fixture.itad.info["type"] = (
        "dlc" if selected in {"dlc", "expansion", "episode"} else "game"
    )
    result, _, _ = service.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    assert {o.stream for o in result.outcomes if o.disposition == "acquired"} == {
        "igdb",
        "wikidata",
        "steam_store",
        "steam_reviews",
        "opencritic",
        "itad",
    }
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    assert "selected Windows product" in result.markdown
    assert "Windows base game" not in result.markdown


@pytest.mark.parametrize(
    "selected,kind",
    [("base_game", "DLC"), ("dlc", "BASE"), ("expansion", "BASE"), ("episode", "BASE")],
)
def test_conflicting_critic_type_never_enters_selected_report(
    selected: str, kind: str
) -> None:
    fixture = JointFixtures()
    fixture.critic.detail["type"] = kind
    with pytest.raises(OpenCriticSourceError, match="critic_identity_mismatch"):
        project_opencritic(
            fixture.critic.detail,
            [],
            igdb_id=1950,
            steam_app_id=fixture.critic.app_id,
            title=fixture.critic.title,
            revision=1,
            expected_id=42,
            retrieved_at=NOW,
            selected_game_type=selected,
        )


@pytest.mark.parametrize(
    "selected,kind", [("expansion", "EXPANSION"), ("remake", "REMAKE")]
)
def test_discovery_uses_selected_type_before_acquisition(
    selected: str, kind: str
) -> None:
    fixture = JointFixtures()
    fixture.critic.detail["type"] = kind

    def response(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/game/search":
            return httpx.Response(200, json=[{"id": 42, "name": fixture.critic.title}])
        return fixture.critic.handle(request)

    result = asyncio.run(
        OpenCriticCriticSource(
            SecretStr(CRITIC_KEY),
            transport=httpx.MockTransport(response),
            utc_clock=lambda: NOW,
        ).discover_binding(
            igdb_id=1950,
            steam_app_id=fixture.critic.app_id,
            title=fixture.critic.title,
            revision=1,
            selected_game_type=selected,
        )
    )
    assert result.opencritic_game_id == 42
