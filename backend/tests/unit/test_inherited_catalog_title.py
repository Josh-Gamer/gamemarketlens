"""Fresh version-parent catalog aliases survive supplement and saved publication."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import pytest
from pydantic import SecretStr, ValidationError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import STREAMS, JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.steam_catalog_binding import (
    inherited_price_aliases,
    retain_steam_catalog_title,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementAction,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffBeginRequest,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_edition_base_preparation as preparation
    import test_edition_inherited_report as inherited
    import test_joint_game_evidence as base
    import test_joint_steam_supplement as handoff
    import test_private_source_failures as private
else:
    from tests.unit import test_edition_base_preparation as preparation
    from tests.unit import test_edition_inherited_report as inherited
    from tests.unit import test_joint_game_evidence as base
    from tests.unit import test_joint_steam_supplement as handoff
    from tests.unit import test_private_source_failures as private

TITLE = "Clockwork Orchard™ - GOTY Edition"


def begin(scope: JointScope) -> JointSupplementAction:
    return JointSupplementAction(
        handoff=SteamBrowserHandoffBeginRequest(
            handoff_stage="begin",
            igdb_id=200,
            selected_title=scope.research_object.title,
            steam_app_id=123456,
            steam_expected_title="Clockwork Orchard",
            research_object_revision=scope.research_object.revision,
        ),
        previous_report_id="report-000000000001",
    )


def prepared_scope() -> JointScope:
    scope = preparation.prepare_scope(wiki=True, bundle=False, catalog_title=TITLE)
    assert scope.edition_base and scope.edition_base.igdb_id == 1950
    assert scope.research_object.canonical_source_id == "200"
    assert inherited_price_aliases(scope) == (TITLE,)
    return JointScope.model_validate_json(scope.model_dump_json())


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_fresh_preparation_supplement_generation_and_saved_base_subject(
    language: str,
) -> None:
    scope = prepared_scope().model_copy(update={"locale": language})
    fixtures = inherited.Fixtures()
    fixtures.itad.lookup["game"]["title"] = fixtures.itad.info["title"] = TITLE
    admission = private.Admission()
    admission.scope = scope
    model = base.Model()
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            STREAMS,
            igdb_credentials=lambda: IdentityCredentials(
                "synthetic-client", "synthetic-secret"
            ),
            critic_key=lambda: SecretStr(CRITIC_KEY),
            itad_key=lambda: SecretStr(ITAD_KEY),
            synthetic=True,
            transport_factory=fixtures.transport,
        ),
        clock=lambda: base.NOW,
        auxiliary_conflicts=True,
    )
    registry = JointSteamSupplementRegistry(lambda: base.NOW, lambda: 0)
    with authorization_scope(base.proof()):
        pair = registry.act(scope, begin(scope))
        assert isinstance(pair, JointSupplementPairing)
        supplement = registry.act(
            scope,
            handoff.submit(pair, handoff.PAGE.replace("Clockwork Orchard", TITLE)),
        )
        assert isinstance(supplement, PreparedSteamSupplement)
        result = asyncio.run(
            service.generate(
                JointRun(base.OWNER, base.RUN, base.MANIFEST, scope.sha256),
                base.manifest(scope),
                dict.fromkeys(
                    ("igdb", "wikidata", "steam", "itad", "opencritic"), base.GRANT
                ),
                model,
                "synthetic-model",
                supplement=supplement,
            )
        )
    assert isinstance(result, JointReportExport)
    assert all(o.disposition == "acquired" for o in result.outcomes)
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert result.report.research_object == scope.research_object
    assert result.pricing and result.pricing.title == TITLE
    assert result.pricing.binding.igdb_id == 1950
    assert supplement.projection.validated_title == TITLE
    assert result.edition_base_projection
    assert result.edition_base_projection.source_game_id == 1950
    for source in result.report.source_records:
        if source.stream != "igdb":
            assert source.attribution.endswith("base game: Clockwork Orchard")
    encoded = result.model_dump_json()
    assert "pairing_token" not in encoded and "page_html" not in encoded
    assert JointReportExport.model_validate_json(encoded) == result
    orphaned = result.model_dump(mode="json")
    orphaned["descriptor"]["steam_supplement"] = None
    with pytest.raises(ValidationError, match="Browser input provenance is required"):
        JointReportExport.model_validate_json(json.dumps(orphaned))
    mislabelled = result.model_dump(mode="json")
    for source in mislabelled["report"]["source_records"]:
        if source["stream"] == "steam_store":
            source["attribution"] = "Steam Store — user-supplied public product page"
    with pytest.raises(ValidationError, match="Supplement provenance differs"):
        JointReportExport.model_validate_json(json.dumps(mislabelled))
    tampered = result.model_dump(mode="json")
    for binding in tampered["descriptor"]["scope"]["bindings"]:
        if binding["stream"] == "steam_store":
            binding["verified_title_aliases"] = ["Unrelated Game - GOTY Edition"]
    with pytest.raises((ValidationError, ValueError)):
        JointReportExport.model_validate_json(json.dumps(tampered))


@pytest.mark.parametrize("mutation", ["appid", "title"])
def test_inherited_alias_cannot_admit_another_supplement(mutation: str) -> None:
    scope = prepared_scope()
    page = handoff.PAGE.replace("Clockwork Orchard", TITLE)
    page = (
        page.replace("123456", "123457")
        if mutation == "appid"
        else page.replace(TITLE, "Clockwork Orchard - Deluxe Edition")
    )
    registry = JointSteamSupplementRegistry(lambda: base.NOW, lambda: 0)
    with authorization_scope(base.proof()):
        pair = registry.act(scope, begin(scope))
        assert isinstance(pair, JointSupplementPairing)
        with pytest.raises(SteamStoreHtmlProjectionError):
            registry.act(scope, handoff.submit(pair, page))


@pytest.mark.parametrize("mutation", ["appid", "uuid", "title", "proof"])
def test_retention_requires_the_same_base_price_edge(mutation: str) -> None:
    scope = preparation.prepare_scope(True, False)
    price = next(b for b in scope.bindings if b.stream == "itad")
    raw = price.model_dump()
    raw.update(
        selected_title=TITLE,
        evidence_references=(f"steam:123456/itad:{price.provider_id}",),
    )
    if mutation == "appid":
        raw["evidence_references"] = (f"steam:999999/itad:{price.provider_id}",)
    elif mutation == "uuid":
        raw["provider_id"] = "00000000-0000-4000-8000-000000000099"
    elif mutation == "title":
        raw["selected_title"] = "Clockwork Orchard II - GOTY Edition"
    else:
        raw["evidence_references"] = price.evidence_references
    catalog = type(price).model_validate(raw)
    assert retain_steam_catalog_title(scope, catalog) == scope
    assert inherited_price_aliases(scope) == ()
