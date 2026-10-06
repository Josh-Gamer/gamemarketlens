"""Same-AppID catalog reconciliation with synthetic transports only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.steam_catalog_binding import (
    can_reconcile_catalog_title,
    retain_steam_catalog_title,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.steam_catalog_title import same_app_catalog_title
from game_market_intel.sources.steam_store_html import SteamStoreHtmlProjectionError
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY, ItadFixture
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_joint_game_evidence as base
    import test_joint_steam_supplement as handoff
    from test_source_binding_diagnostics import DiscoveryFixtures
    from test_verified_source_titles import prices
else:
    from tests.unit import test_joint_game_evidence as base
    from tests.unit import test_joint_steam_supplement as handoff
    from tests.unit.test_source_binding_diagnostics import DiscoveryFixtures
    from tests.unit.test_verified_source_titles import prices

TITLE = "Clockwork Orchard™ - GOTY Edition"


@pytest.mark.parametrize(
    "title",
    [
        TITLE,
        "Clockwork Orchard® - Game of the Year Edition",
        "CLOCKWORK ORCHARD™",
    ],
)
def test_catalog_title_requires_verified_reverse_appid(title: str) -> None:
    fixture = ItadFixture()
    fixture.title = "Clockwork Orchard"
    fixture.lookup["game"]["title"] = fixture.info["title"] = title
    source = ItadPriceSource(
        SecretStr(KEY), transport=httpx.MockTransport(fixture.handle)
    )
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        asyncio.run(
            source.acquire(
                igdb_id=1950,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
            )
        )
    fixture.requests.clear()
    result = asyncio.run(
        source.acquire(
            igdb_id=1950,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
            reconcile_steam_catalog_title=True,
        )
    )
    assert result.title == title
    assert result.binding.steam_app_id == fixture.app_id
    assert len(fixture.requests) == 3


@pytest.mark.parametrize(
    "mutation", ["appid", "missing_appid", "uuid", "type", "lookup", "sequel", "deluxe"]
)
def test_catalog_label_never_overrides_identity_or_product_words(mutation: str) -> None:
    fixture = ItadFixture()
    fixture.title = "Clockwork Orchard"
    fixture.lookup["game"]["title"] = fixture.info["title"] = TITLE
    if mutation == "appid":
        fixture.info["appid"] += 1
    elif mutation == "missing_appid":
        del fixture.info["appid"]
    elif mutation == "uuid":
        fixture.info["id"] = "00000000-0000-4000-8000-000000000099"
    elif mutation == "type":
        fixture.info["type"] = "dlc"
    elif mutation == "lookup":
        fixture.lookup["game"]["title"] = fixture.title
    else:
        fixture.lookup["game"]["title"] = fixture.info["title"] = (
            "Clockwork Orchard II - GOTY Edition"
            if mutation == "sequel"
            else "Clockwork Orchard - Deluxe Edition"
        )
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        asyncio.run(
            ItadPriceSource(
                SecretStr(KEY), transport=httpx.MockTransport(fixture.handle)
            ).acquire(
                igdb_id=1950,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
                reconcile_steam_catalog_title=True,
            )
        )
    assert len(fixture.requests) == 2


def prepared_scope() -> JointScope:
    fixture = DiscoveryFixtures()
    fixture.itad.lookup["game"]["title"] = fixture.itad.info["title"] = TITLE
    price = next(b for b in prices(fixture, ()) if b.stream == "itad")
    original = base.scope(("steam_store", "steam_reviews", "itad"))
    selected = JointScope.model_validate(
        {
            **original.model_dump(),
            "bindings": tuple(
                price.model_dump()
                if b.stream == "itad"
                else {
                    **b.model_dump(),
                    "evidence_references": ("igdb:1950/steam:123456",),
                }
                if b.stream in {"steam_store", "steam_reviews"}
                else b.model_dump()
                for b in original.bindings
            ),
        }
    )
    result = retain_steam_catalog_title(selected)
    assert result.sha256 != selected.sha256
    assert result.research_object == selected.research_object
    assert JointScope.model_validate_json(result.model_dump_json()) == result
    return result


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_catalog_binding_supplement_publication_and_saved_roundtrip(
    language: str,
) -> None:
    selected = prepared_scope().model_copy(update={"locale": language})
    registry = JointSteamSupplementRegistry(lambda: base.NOW, lambda: 0)
    fixture = JointFixtures()
    fixture.itad.lookup["game"]["title"] = fixture.itad.info["title"] = TITLE
    model = base.Model()
    service = JointGameEvidenceService(
        base.SyntheticAdmission(selected),
        JointCollectorResources(
            ("steam_store", "steam_reviews", "itad"),
            itad_key=lambda: SecretStr(KEY),
            synthetic=True,
            transport_factory=fixture.transport,
        ),
        clock=lambda: base.NOW,
    )
    with authorization_scope(base.proof()):
        pair = registry.act(selected, handoff.begin())
        assert isinstance(pair, JointSupplementPairing)
        prepared = registry.act(
            selected,
            handoff.submit(pair, handoff.PAGE.replace("Clockwork Orchard", TITLE)),
        )
        assert isinstance(prepared, PreparedSteamSupplement)
        result = asyncio.run(
            service.generate(
                JointRun(base.OWNER, base.RUN, base.MANIFEST, selected.sha256),
                base.manifest(selected),
                {"steam": base.GRANT, "itad": base.GRANT},
                model,
                "synthetic-model",
                supplement=prepared,
            )
        )
    assert isinstance(result, JointReportExport)
    assert result.descriptor.scope == selected
    assert prepared.projection.validated_title == TITLE
    assert len(model.calls) == 2
    assert all(
        row.disposition == "acquired"
        for row in result.outcomes
        if row.stream in selected.requested_streams
    )
    encoded = result.model_dump_json()
    assert "pairing_token" not in encoded and "page_html" not in encoded
    assert TITLE in encoded
    assert JointReportExport.model_validate_json(encoded) == result


@pytest.mark.parametrize("mutation", ["appid", "title"])
def test_supplement_rejects_wrong_page_after_catalog_binding(mutation: str) -> None:
    selected = prepared_scope()
    registry = JointSteamSupplementRegistry(lambda: base.NOW, lambda: 0)
    page = handoff.PAGE.replace("Clockwork Orchard", TITLE)
    page = (
        page.replace("123456", "123457")
        if mutation == "appid"
        else page.replace(TITLE, "Clockwork Orchard - Deluxe Edition")
    )
    with authorization_scope(base.proof()):
        pair = registry.act(selected, handoff.begin())
        assert isinstance(pair, JointSupplementPairing)
        with pytest.raises(SteamStoreHtmlProjectionError):
            registry.act(selected, handoff.submit(pair, page))


@pytest.mark.parametrize(
    ("kind", "eligible"),
    [
        ("dlc", False),
        ("version", False),
        ("single_game_bundle", False),
        ("unknown", True),
    ],
)
def test_catalog_scope_requires_base_or_unclassified_subject(
    kind: str, eligible: bool
) -> None:
    selected = prepared_scope()
    raw = selected.model_dump()
    raw["bindings"] = tuple(
        {**b.model_dump(), "game_type": kind} if b.stream == "igdb" else b.model_dump()
        for b in selected.bindings
    )
    if kind == "single_game_bundle":
        with pytest.raises(ValidationError, match="Invalid single-game bundle proof"):
            JointScope.model_validate(raw)
        return
    validated = JointScope.model_validate(raw)
    store = next(b for b in validated.bindings if b.stream == "steam_store")
    assert can_reconcile_catalog_title(validated, store) is eligible


def test_observed_title_pair_and_unrelated_names_are_distinct() -> None:
    assert same_app_catalog_title(
        "Sekiro™: Shadows Die Twice - GOTY Edition", "Sekiro: Shadows Die Twice"
    )
    assert not same_app_catalog_title("Unrelated Quest - GOTY Edition", "Sekiro")
    assert not same_app_catalog_title("Sekiro - GOTY Edition", "Sekiro II")
