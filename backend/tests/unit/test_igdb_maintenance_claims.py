"""A deployment hold cannot consume claims or remove independent evidence."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_configuration import VisualUse
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    import test_competition_collection as competition
    import test_joint_game_evidence as joint
    import test_preparation_artwork as artwork
    import test_private_source_failures as ordinary
    from test_durable_visual_cache import durable_config
    from test_saved_visual_cache import prepare
    from test_saved_visual_configuration import NOW
else:
    from tests.unit import test_competition_collection as competition
    from tests.unit import test_joint_game_evidence as joint
    from tests.unit import test_preparation_artwork as artwork
    from tests.unit import test_private_source_failures as ordinary
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_saved_visual_cache import prepare
    from tests.unit.test_saved_visual_configuration import NOW


@pytest.fixture(autouse=True)
def held(monkeypatch: pytest.MonkeyPatch) -> None:
    local = igdb_maintenance.IssuanceHold()
    local.bind("7" * 64)
    monkeypatch.setattr(igdb_maintenance, "issuance", local)


def test_preparation_does_not_spend_one_use() -> None:
    claims = artwork.Claims()
    scenario = VisualScenario(game_id=1950)
    delivery = artwork.delivery(claims, scenario, [joint.NOW])
    try:
        result = delivery.prepare(
            joint.OWNER, joint.manifest(joint.scope()), threading.Event()
        )
        assert result is None and not claims.rows and not scenario.calls
    finally:
        delivery.close()


@pytest.mark.parametrize("use", ["web", "pdf"])
def test_durable_cache_miss_never_consumes_or_records_failure(use: VisualUse) -> None:
    key, admission = Mock(), Mock()
    admission.cache.return_value = None
    delivery = SavedVisualDelivery(durable_config(), admission, key, lambda: NOW)
    try:
        bundle, reused = prepare(delivery, use)
        assert not reused and not bundle.requests
        assert not bundle.images and bundle.cleanup == "not_requested"
        admission.cache.assert_called_once()
        admission.check.assert_not_called()
        admission.record_outcome.assert_not_called()
        key.assert_not_called()
    finally:
        delivery.close()


def test_ordinary_report_keeps_independent_sources_without_igdb_permits() -> None:
    fixtures = JointFixtures()
    result, _, model = ordinary.run(fixtures)
    assert isinstance(result, JointReportExport)
    assert {s.stream for s in result.report.source_records} == set(STREAMS) - {"igdb"}
    (igdb,) = (row for row in result.outcomes if row.stream == "igdb")
    assert igdb.reason == "not_configured" and igdb.authorized_dispatch_count == 0
    assert not any(stream == "igdb" for stream, _, _ in fixtures.requests)
    assert model.calls and len(model.calls) == 2


def test_competition_skips_discovery_but_keeps_independent_history() -> None:
    result, run, profiles, history = competition.collect()
    assert profiles.called == [] and len(history) == 1
    assert len(result.histories) == 1 and not result.decisions
    assert any("maintenance" in item for item in result.limitations)
    assert run.rows["history-0"].state == "settled"
    assert all(
        row.state == "released"
        for key, row in run.rows.items()
        if key.startswith("igdb-")
    )
