"""Real native source parsers feed joint reports without third-party hard gates."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointBinding,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.sources.joint_native_bindings import (
    NativeCriticBinding,
    NativePriceBinding,
)
from game_market_intel.sources.opencritic_critic import OpenCriticBinding
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import ITAD_ID

if TYPE_CHECKING:
    import test_joint_game_evidence as core
    import test_joint_neutral_identity as base
else:
    from tests.unit import test_joint_game_evidence as core
    from tests.unit import test_joint_neutral_identity as base


def selected(*, steam: bool = True) -> JointScope:
    current = base.neutral_scope("Steam" if steam else "Wikidata")
    bindings = list(current.bindings)
    if not steam:
        bindings[0] = JointBinding.model_validate(
            {
                **bindings[0].model_dump(),
                "evidence_references": ("wikidata:Q42/P31:Q7889",),
            }
        )
    for stream, identity in (("opencritic", "42"), ("itad", ITAD_ID)):
        reference = (
            f"steam:123456/{stream}:{identity}"
            if steam
            else "wikidata:Q42/opencritic:42"
            if stream == "opencritic"
            else f"confirmed:wikidata:Q42/itad:{identity}"
        )
        bindings.append(
            JointBinding.model_validate(
                {
                    "stream": stream,
                    "provider_id": identity,
                    "selected_title": "Clockwork Orchard",
                    "method": "author_confirmed_candidate"
                    if not steam and stream == "itad"
                    else "official_cross_id",
                    "evidence_references": (reference,),
                    "game_type": "base_game",
                    "platform": "provider_native",
                    "region": "US" if stream == "itad" else "provider_native",
                }
            )
        )
    return JointScope.model_validate(
        {
            **current.model_dump(),
            "bindings": tuple(bindings),
        }
    )


def run(current: JointScope, fixture: base.JointFixtures) -> JointReportExport:
    admission = base.NeutralAdmission(current)
    model = core.Model()
    resources = JointCollectorResources(
        configured_streams=STREAMS,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client", "synthetic-secret"
        ),
        critic_key=lambda: SecretStr("synthetic-critic-key"),
        itad_key=lambda: SecretStr("synthetic-itad-key-r4"),
        synthetic=True,
        transport_factory=fixture.transport,
    )
    service = JointGameEvidenceService(
        admission, resources, clock=lambda: core.NOW, auxiliary_conflicts=True
    )
    with authorization_scope(core.proof()):
        result = asyncio.run(
            service.generate(
                JointRun(core.OWNER, core.RUN, core.MANIFEST, current.sha256),
                core.manifest(current),
                {
                    name: core.GRANT
                    for name in ("igdb", "wikidata", "steam", "opencritic", "itad")
                },
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, JointReportExport)
    assert len(model.calls) == 2
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    return result


@pytest.mark.parametrize("steam", [True, False])
def test_native_critic_and_price_evidence_enter_report_without_igdb(
    steam: bool,
) -> None:
    fixture = base.JointFixtures()
    if not steam:
        fixture.itad.info["appid"] = None
        fixture.critic.detail.pop("steamId", None)
    result = run(selected(steam=steam), fixture)
    assert result.igdb_projection is None
    assert result.critic_evidence is not None and result.pricing is not None
    assert isinstance(result.critic_evidence.projection.binding, NativeCriticBinding)
    assert isinstance(result.pricing.binding, NativePriceBinding)
    assert result.pricing.binding.steam_app_id == (123456 if steam else None)
    assert result.pricing.offers and result.critic_evidence.projection.reviews
    assert {"opencritic", "itad"}.issubset(
        fact.stream for fact in result.report.structured_facts
    )
    assert not any(stream == "igdb" for stream, _, _ in fixture.requests)
    assert not any(path == "/games/lookup/v1" for _, _, path in fixture.requests)
    assert all("/game/search" != path for _, _, path in fixture.requests)
    if not steam:
        assert not any(stream.startswith("steam_") for stream, _, _ in fixture.requests)
    assert "igdb_id" not in result.pricing.binding.model_dump()
    assert "igdb_id" not in result.critic_evidence.projection.binding.model_dump()


class AgeGateFixture(base.JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await inner.handle_async_request(request)
            if stream == "steam_store" and response.status_code == 302:
                return httpx.Response(
                    302,
                    headers={
                        "location": "https://store.steampowered.com/agecheck/app/123456/",
                        "content-encoding": "gzip",
                    },
                )
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize("status", [302, 503])
def test_store_failure_does_not_block_verified_reviews_critic_or_prices(
    status: int,
) -> None:
    fixture = AgeGateFixture()
    fixture.failures["steam_store"] = status
    result = run(selected(), fixture)
    acquired = {row.stream for row in result.outcomes if row.disposition == "acquired"}
    assert {"steam_reviews", "opencritic", "itad"}.issubset(acquired)
    assert "steam_store" not in acquired
    assert result.outcomes[2].reason == (
        "age_gate" if status == 302 else "upstream_unavailable"
    )


@pytest.mark.parametrize(
    ("status", "payload", "expected_reason"),
    [
        (503, {}, "upstream_unavailable"),
        (200, {"error": {"code": "maxlag"}}, "upstream_unavailable"),
        (429, {}, "transient_rate_limit"),
    ],
)
def test_fresh_verified_wiki_identity_survives_wiki_outage(
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    payload: dict[str, Any],
    expected_reason: str,
) -> None:
    fixture = base.JointFixtures()
    native_transport = fixture.transport
    wiki_requests: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        wiki_requests.append(request)
        return httpx.Response(status, json=payload, headers={"Retry-After": "5"})

    def transport(stream: Stream) -> httpx.MockTransport:
        if stream == "wikidata":
            return httpx.MockTransport(reply)
        return native_transport(stream)

    monkeypatch.setattr(fixture, "transport", transport)
    fixture.itad.info.pop("appid")
    fixture.critic.detail.pop("steamId", None)
    result = run(selected(steam=False), fixture)
    assert result.critic_evidence is not None and result.pricing is not None
    assert result.outcomes[1].reason == expected_reason
    assert len(wiki_requests) == 1


@pytest.mark.parametrize("change", ["id", "name", "steamId"])
def test_conflicting_critic_is_excluded_without_losing_price(change: str) -> None:
    fixture = base.JointFixtures()
    fixture.critic.detail[change] = 99 if change == "id" else "Different identity"
    result = run(selected(), fixture)
    assert result.critic_evidence is None
    assert result.pricing is not None


def test_unproved_price_link_makes_no_price_request() -> None:
    current = selected(steam=False)
    forged = tuple(
        JointBinding.model_validate(
            {
                **binding.model_dump(),
                "evidence_references": ("similar-title:Clockwork-Orchard",),
            }
        )
        if binding.stream == "itad"
        else binding
        for binding in current.bindings
    )
    current = JointScope.model_validate({**current.model_dump(), "bindings": forged})
    fixture = base.JointFixtures()
    result = run(current, fixture)
    assert result.pricing is None
    assert not any(stream == "itad" for stream, _, _ in fixture.requests)


def test_legacy_binding_documents_keep_their_original_closed_shapes() -> None:
    price: dict[str, Any] = {
        "igdb_id": 1950,
        "steam_app_id": 123456,
        "itad_id": ITAD_ID,
        "selection_revision": 1,
    }
    critic: dict[str, Any] = {
        "igdb_id": 1950,
        "steam_app_id": 123456,
        "opencritic_game_id": 42,
        "selection_revision": 1,
    }
    for model, document in ((ItadBinding, price), (OpenCriticBinding, critic)):
        value = model.model_validate(document)
        assert "native_identity" not in value.model_dump()
        assert model.model_validate_json(value.model_dump_json()) == value


def test_explicit_native_critic_confirmation_needs_no_external_cross_id() -> None:
    current = selected(steam=False)
    bindings = tuple(
        JointBinding.model_validate(
            {
                **binding.model_dump(),
                "method": "author_confirmed_candidate",
                "evidence_references": ("confirmed:wikidata:Q42/opencritic:42",),
            }
        )
        if binding.stream == "opencritic"
        else binding
        for binding in current.bindings
    )
    current = JointScope.model_validate({**current.model_dump(), "bindings": bindings})
    fixture = base.JointFixtures()
    fixture.critic.detail.pop("steamId", None)
    fixture.failures["wikidata"] = 503
    fixture.itad.info["appid"] = None
    result = run(current, fixture)
    assert result.critic_evidence is not None
    binding = result.critic_evidence.projection.binding
    assert isinstance(binding, NativeCriticBinding)
    assert binding.native_identity == "provider" and binding.wikidata_id is None
    assert binding.steam_app_id is None


def test_confirmed_itad_record_without_appid_works_for_steam_selection() -> None:
    current = selected()
    bindings = tuple(
        JointBinding.model_validate(
            {
                **binding.model_dump(),
                "method": "author_confirmed_candidate",
                "evidence_references": (f"confirmed:steam:123456/itad:{ITAD_ID}",),
            }
        )
        if binding.stream == "itad"
        else binding
        for binding in current.bindings
    )
    current = JointScope.model_validate({**current.model_dump(), "bindings": bindings})
    fixture = base.JointFixtures()
    fixture.itad.info.pop("appid", None)
    fixture.failures["steam_store"] = 503
    result = run(current, fixture)
    assert result.pricing is not None
    assert isinstance(result.pricing.binding, NativePriceBinding)
    assert result.pricing.binding.steam_app_id is None
    assert result.pricing.binding.native_identity == "provider"
    assert not any(path == "/games/lookup/v1" for _, _, path in fixture.requests)


class MissingSteamCrossId(base.JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await inner.handle_async_request(request)
            if request.url.host == "api.igdb.com":
                document = response.json()
                document[0]["external_games"] = []
                return httpx.Response(200, json=document)
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize("provider", ["itad", "opencritic"])
def test_confirmed_source_survives_missing_igdb_steam_relationship(
    provider: str,
) -> None:
    current = core.scope(STREAMS)
    identity = ITAD_ID if provider == "itad" else "42"
    bindings = tuple(
        JointBinding.model_validate(
            {
                **binding.model_dump(),
                "method": "author_confirmed_candidate",
                "selected_title": "Clockwork Orchard",
                "evidence_references": (f"confirmed:igdb:1950/{provider}:{identity}",),
            }
        )
        if binding.stream == provider
        else binding
        for binding in current.bindings
    )
    current = JointScope.model_validate({**current.model_dump(), "bindings": bindings})
    fixture = MissingSteamCrossId()
    fixture.itad.info.pop("appid", None)
    fixture.critic.detail.pop("steamId", None)
    result = run(current, fixture)
    if provider == "itad":
        assert result.pricing is not None and result.pricing.offers
        assert isinstance(result.pricing.binding, NativePriceBinding)
        assert result.pricing.binding.native_identity == "provider"
    else:
        assert result.critic_evidence is not None
        assert result.critic_evidence.projection.reviews
    assert result.outcomes[2].reason == "binding_unverified"
    assert not any(stream.startswith("steam_") for stream, _, _ in fixture.requests)


def test_changed_native_original_id_is_rejected() -> None:
    result = run(selected(), base.JointFixtures())
    document = result.model_dump(mode="json")
    document["pricing"]["binding"]["itad_id"] = "11111111-1111-4111-8111-111111111111"
    with pytest.raises((ValueError, JointStop)):
        JointReportExport.model_validate(document)
