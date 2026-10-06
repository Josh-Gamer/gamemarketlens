"""Exact verified source titles survive preparation and bounded collection."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, cast

import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_bindings import discover_bindings
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.storage.postgresql.research_trial import (
    ResearchTrialAdmission,
    TrialPermissions,
)
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_private_research_identity as identity
    import test_private_source_failures as service
    import test_research_trial_policy as policy
    import test_source_binding_diagnostics as discovery
    import test_wikidata_critic_binding as critic
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_private_research_identity as identity
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_research_trial_policy as policy
    from tests.unit import test_source_binding_diagnostics as discovery
    from tests.unit import test_wikidata_critic_binding as critic
    from tests.unit.test_research_trial_transport import Admission

CANONICAL = "Clockwork Orchard"
ALTERNATE = "Clockwork Orchard III"


class Wiki(critic.Wiki):
    def __init__(self, english: str) -> None:
        super().__init__("igdb")
        self.english = english

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        response = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        raw = json.loads(response.body)
        raw["entities"]["Q42"]["labels"]["en"]["value"] = self.english
        body = json.dumps(raw).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


def bindings(english: str = ALTERNATE) -> tuple[JointBinding, ...]:
    admission, wiki = Admission(), Wiki(english)
    current = identity.scope((("Steam", "123456"),))

    async def run() -> tuple[JointBinding, ...]:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission), policy.OWNER, wiki
        )
        await transport.begin()
        try:
            return await selected_wikidata_binding(
                transport, wiki, current, "Q42", discover_critic=True
            )
        finally:
            await transport.close()

    result = asyncio.run(run())
    assert [action for action, _ in admission.calls] == [
        "begin",
        "permit",
        "observe",
        "close",
    ]
    return result


def prices(
    fixture: JointFixtures,
    verified: tuple[JointBinding, ...],
    *,
    current: JointScope | None = None,
) -> tuple[JointBinding, ...]:
    resources = JointCollectorResources(
        ("opencritic", "itad"),
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=fixture.transport,
    )
    permissions = TrialPermissions(
        outcome="available",
        retention_until=None,
        providers=("opencritic", "itad"),
        use_versions=tuple(
            TrialSourceUse(
                stream=cast(Stream, stream),
                version="synthetic-v1",
                storage=True,
                display=True,
                export=True,
                model_text=True,
                model_metrics=True,
            )
            for stream in ("opencritic", "itad")
        ),
    )
    result, count, _, _ = asyncio.run(
        discover_bindings(
            cast(ResearchTrialAdmission, Admission()),
            policy.OWNER,
            current or identity.scope((("Steam", "123456"),)),
            permissions,
            resources,
            auxiliary_conflicts=True,
            verified_bindings=verified,
        )
    )
    assert count == len(fixture.requests)
    return result


@pytest.mark.parametrize("english", [ALTERNATE, CANONICAL])
def test_fresh_cross_ids_retain_the_validated_source_label(english: str) -> None:
    wiki, bound = bindings(english)
    assert bound.selected_title == english
    assert bound.evidence_references == (
        "wikidata:Q42/igdb:1950",
        "wikidata:Q42/opencritic:42",
    )
    assert wiki.provider_id == "Q42"


@pytest.mark.parametrize("catalog", [ALTERNATE, CANONICAL, "CLOCKWORK ORCHARD Δ"])
@pytest.mark.parametrize("critic_title", [ALTERNATE, CANONICAL])
@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_prepare_collect_and_saved_roundtrip_preserve_both_exact_titles(
    catalog: str, critic_title: str, language: str
) -> None:
    verified = bindings()
    current = identity.scope((("Steam", "123456"),))
    current = JointScope.model_validate(
        {
            **current.model_dump(),
            "locale": language,
            "bindings": tuple(
                {
                    **b.model_dump(),
                    "verified_title_aliases": ("CLOCKWORK ORCHARD Δ",),
                }
                if b.stream == "steam_store"
                else b.model_dump()
                for b in current.bindings
            ),
        }
    )
    fixture = discovery.DiscoveryFixtures()
    fixture.itad.lookup["game"]["title"] = catalog
    fixture.itad.info["title"] = catalog
    price = prices(fixture, verified, current=current)
    assert len(price) == 1 and price[0].stream == "itad"
    assert (price[0].selected_title or CANONICAL) == catalog
    assert [stream for stream, _, _ in fixture.requests] == ["itad"] * 3

    collected, admission = JointFixtures(), service.Admission()
    collected.itad.lookup["game"]["title"] = catalog
    collected.itad.info["title"] = catalog
    collected.critic.detail["name"] = critic_title
    replacements = {b.stream: b for b in (*verified, *price)}
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": tuple(
                replacements.get(b.stream, b) for b in admission.scope.bindings
            )
        }
    )
    result, _, model = service.run(collected, admission)
    assert isinstance(result, JointReportExport)
    assert len(model.calls) == 2
    assert result.critic_evidence is not None
    assert result.critic_evidence.projection.title == critic_title
    outcomes = {o.stream: o for o in result.outcomes}
    for stream in ("opencritic", "itad"):
        assert outcomes[stream].disposition == "acquired"
        retained = outcomes[stream].retained_count
        assert retained is not None and retained > 0
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "mutation",
    [
        "lookup_title",
        "info_title",
        "appid",
        "uuid",
        "type",
        "unproven_title",
    ],
)
def test_alternate_title_cannot_override_price_identity(mutation: str) -> None:
    fixture = discovery.DiscoveryFixtures()
    fixture.itad.lookup["game"]["title"] = ALTERNATE
    fixture.itad.info["title"] = ALTERNATE
    verified = bindings()
    if mutation == "lookup_title":
        fixture.itad.lookup["game"]["title"] = CANONICAL
    elif mutation == "info_title":
        fixture.itad.info["title"] += " Deluxe Edition"
    elif mutation == "appid":
        fixture.itad.info["appid"] += 1
    elif mutation == "uuid":
        fixture.itad.info["id"] = "00000000-0000-4000-8000-000000000099"
    elif mutation == "type":
        fixture.itad.info["type"] = "package"
    else:
        verified = ()
    result = prices(fixture, verified)
    assert not any(b.stream == "itad" for b in result)
    assert not any(path == "/games/prices/v3" for _, _, path in fixture.requests)


@pytest.mark.parametrize("mutation", ["id", "steamId", "type", "name"])
def test_verified_critic_name_does_not_override_other_identity(mutation: str) -> None:
    fixture, admission = JointFixtures(), service.Admission()
    fixture.critic.detail["name"] = ALTERNATE
    changes: dict[str, object] = {
        "id": 99,
        "steamId": "999999",
        "type": "DLC",
        "name": ALTERNATE + " Deluxe Edition",
    }
    fixture.critic.detail[mutation] = changes[mutation]
    replacements = {b.stream: b for b in bindings()}
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": tuple(
                replacements.get(b.stream, b) for b in admission.scope.bindings
            )
        }
    )
    result, _, _ = service.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    assert result.critic_evidence is None
    assert next(o for o in result.outcomes if o.stream == "opencritic").reason == (
        "identity_conflict"
    )
    assert not any(path.startswith("/review/") for _, _, path in fixture.requests)
