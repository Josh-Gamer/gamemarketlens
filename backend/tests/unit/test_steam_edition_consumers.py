"""Edition attribution survives report export and explicit browser supplementation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffError,
)

if TYPE_CHECKING:
    import test_joint_steam_supplement as supplement
    import test_private_source_failures as service
    import test_steam_edition as edition
    from test_joint_game_evidence import NOW, proof
else:
    from tests.unit import test_joint_steam_supplement as supplement
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_steam_edition as edition
    from tests.unit.test_joint_game_evidence import NOW, proof


def test_long_edition_title_is_disclosed_without_overflow() -> None:
    title = "Verified Edition " + "x" * 163
    assert len(title) == 180
    admission = edition.admission()
    raw = admission.scope.model_dump()
    raw["steam_edition"]["title"] = title
    admission.scope = JointScope.model_validate(raw)
    fixtures = edition.EditionFixtures(False)
    fixtures.store.html = fixtures.store.html.replace(edition.TITLE, title)
    fixtures.itad.info["title"] = title
    fixtures.itad.lookup["game"]["title"] = title
    result, _, _ = service.run(fixtures, admission)
    assert isinstance(result, JointReportExport)
    assert title in result.markdown
    assert all(len(s.limitation or "") <= 1000 for s in result.report.sections)


@pytest.mark.parametrize("title", [edition.TITLE, edition.TITLE.upper()])
def test_browser_capsule_uses_edition_title_but_retains_main_selection(
    title: str,
) -> None:
    scope = edition.admission().scope
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    action = supplement.begin()
    with authorization_scope(proof()):
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(scope, action)
        action = action.model_copy(
            update={
                "handoff": action.handoff.model_copy(
                    update={"steam_expected_title": edition.TITLE}
                )
            }
        )
        pair = registry.act(scope, action)
        assert isinstance(pair, JointSupplementPairing)
        assert isinstance(pair.research_object, SteamBrowserHandoffBeginRequest)
        assert pair.research_object.igdb_id == 1950
        assert pair.research_object.selected_title == "Clockwork Orchard"
        assert pair.research_object.steam_expected_title == edition.TITLE
        page = supplement.PAGE.replace("Clockwork Orchard", title)
        result = registry.act(scope, supplement.submit(pair, page))
        assert isinstance(result, PreparedSteamSupplement)
        assert result.projection.validated_title == title


def test_store_capitalization_keeps_verified_edition_streams_available() -> None:
    fixtures = edition.EditionFixtures(False)
    fixtures.store.html = fixtures.store.html.replace(
        edition.TITLE, edition.TITLE.upper()
    )
    result, _, _ = service.run(fixtures, edition.admission())
    assert isinstance(result, JointReportExport)
    assert all(o.disposition == "acquired" for o in result.outcomes)
    assert result.report.research_object.canonical_source_id == "1950"
    assert result.pricing is not None and result.pricing.binding.igdb_id == 1951
    assert result.critic_evidence is not None
    assert result.critic_evidence.projection.binding.opencritic_game_id == 42
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
